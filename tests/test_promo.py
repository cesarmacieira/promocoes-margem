import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from promo import analise as A
from promo.atributos import Resposta, com_desconto
from promo.entrada import ErroArquivo, Historico, _regular, data, ler, numero, sugerir
from promo.modelo import Estimador
from promo.painel import Painel, episodios
from promo.rede import entrada, nivel_base, tabelas

RAIZ = Path(__file__).parents[1]
CAL = json.loads((RAIZ / "relatorios" / "calibracao.json").read_text())


@pytest.fixture(scope="module")
def modelo():
    return Estimador(RAIZ / "modelos", CAL["pesos"])


def loja(semanas=60, produtos=6, promo=(30, 33), desconto=.2, efeito=1.5, semente=0):
    rng = np.random.default_rng(semente)
    q = rng.poisson(np.linspace(80, 400, produtos)[:, None], (produtos, semanas)).astype(float)
    d = np.zeros_like(q)
    d[0, slice(*promo)] = desconto
    q[0, slice(*promo)] = np.round(q[0, slice(*promo)] * efeito)
    return q, d


def planilha(q, d, preco=10.0, custo=7.0):
    x = [(pd.Timestamp("2025-01-06") + pd.Timedelta(weeks=t), f"P{i}", q[i, t], q[i, t] * preco * (1 - d[i, t]), preco, custo) for i in range(len(q)) for t in range(q.shape[1])]
    return pd.DataFrame(x, columns=["Data", "Produto", "Quantidade", "Valor vendido", "Preço sem desconto", "Custo por unidade"])


def test_numeros_e_datas():
    assert numero(pd.Series(["R$ 1.234,56", "10,5", "1.500"])).tolist() == [1234.56, 10.5, 1500]
    assert numero(pd.Series(["1234.56", "7"])).tolist() == [1234.56, 7]
    assert data(pd.Series(["03/02/2025", "2025-02-03"])).tolist() == [pd.Timestamp("2025-02-03")] * 2


def test_reajuste_nao_vira_promocao():
    p = np.r_[np.full(20, 10.0), np.full(20, 12.0)][None]
    assert np.allclose(_regular(p), p)
    p[0, 10:12] = 8
    r = _regular(p)
    assert np.allclose(r[0, 10:12], 10) and np.allclose(r[0, 25:], 12)


def test_conta_da_margem_bate_com_a_mao(modelo):
    q, d = loja()
    h = Historico(planilha(q, d), sugerir(planilha(q, d).columns))
    r, _ = A.promocoes(h, modelo, CAL)
    assert len(r) == 1
    e = A.resultado(r).iloc[0]
    v = q[0, 30:33].sum()
    assert e.q == v and e.semanas == 3 and abs(e.desconto - .2) < 1e-9
    assert np.isclose(e.margem, v * (8 - 7)) and np.isclose(e.margem0, e.q0 * 3) and np.isclose(e.dif, e.margem - e.margem0)
    assert .8 < e.q0 / (3 * 80) < 1.25 and e.veredito == A.PERDEU
    com = A.resultado(r, .5).iloc[0]
    assert np.isclose(com.margem - e.margem, .5 * v * 2)


def test_venda_da_promocao_nao_muda_a_estimativa(modelo):
    """O que foi vendido na promoção não pode entrar na estimativa do que se venderia sem ela."""
    q, d = loja()
    p1 = Painel(q, d, np.arange(6), np.zeros(6, int), np.zeros(6, int))
    q2 = q.copy()
    q2[0, 30:33] *= 10
    p2 = Painel(q2, d, np.arange(6), np.zeros(6, int), np.zeros(6, int))
    a, _ = modelo.normal(p1, [0], [30], [33])
    b, _ = modelo.normal(p2, [0], [30], [33])
    assert np.allclose(a, b)


def test_previsao_de_campanha_nao_olha_o_futuro(modelo):
    q, d = loja()
    q2, d2 = q.copy(), d.copy()
    q2[:, 30:] = 999
    d2[1:, 30:] = .4
    f = []
    for x, y in ((q, d), (q2, d2)):
        p = Painel(x, y, np.arange(6), np.zeros(6, int), np.zeros(6, int))
        f.append(modelo.campanha_passada(p, np.array([0]), np.array([30]), np.array([33])))
    assert np.allclose(f[0], f[1])


def test_painel_cortado_da_a_mesma_previsao(modelo):
    q, d = loja()
    pr = lambda n: Painel(q[:, :n], d[:, :n], np.arange(6), np.zeros(6, int), np.zeros(6, int))
    a = modelo.campanha(pr(30), np.array([0]), 3, [.2])[0]
    b = modelo.campanha_passada(pr(60), np.array([0]), np.array([30]), np.array([33]))
    assert np.allclose(a, b, rtol=1e-4)


def test_simulacao_nao_cai_com_desconto_maior(modelo):
    q, d = loja()
    h = Historico(planilha(q, d), sugerir(planilha(q, d).columns))
    s = A.resultado_campanha(A.simular(h, modelo, CAL, [0], 2, [0, .1, .2, .3]), 0, 100)
    assert (np.diff(s.q) >= 0).all() and s.dif.iloc[0] == 0
    assert np.isclose(s.margem.iloc[2], s.q.iloc[2] * (8 - 7) - 100)


def test_entrada_igual_no_treino_e_no_aplicativo():
    torch = pytest.importorskip("torch")
    from promo.treino import NaPlaca, em_tensores
    q, d = loja()
    p = Painel(q, d, np.arange(6), np.zeros(6, int), np.zeros(6, int))
    i, a, b, fr = np.array([0, 2, 3]), np.array([30, 5, 58]), np.array([33, 9, 60]), np.array([False, True, True])
    base, _ = nivel_base(p, i, a, b, fr)
    X, _, _ = NaPlaca(p, "cpu").lote(*em_tensores((i, a, b, base, fr), "cpu"))
    assert np.allclose(X.numpy(), entrada(tabelas(p), i, a, b, base, fr), atol=1e-5)


@pytest.mark.parametrize("texto,parte", [("a;b\n1;2\n", "Indique a coluna"), ("", "vazio|colunas"), ("Data;Produto;Quantidade;Valor\nx;p;1;2\ny;p;1;2\n", "Mais da metade"),
                                         ("Data;Produto;Quantidade;Valor\n01/01/2025;p;1;2\n08/01/2025;p;1;2\n", "semanas")])
def test_arquivo_ruim_explica_o_problema(texto, parte):
    with pytest.raises(ErroArquivo, match=parte):
        df = ler("x.csv", texto.encode())
        Historico(df, sugerir(df.columns))


def test_sem_custo_nem_preco_cheio(modelo):
    q, d = loja()
    df = planilha(q, d).drop(columns=["Preço sem desconto", "Custo por unidade"])
    h = Historico(df, sugerir(df.columns), .3)
    r, _ = A.promocoes(h, modelo, CAL)
    assert len(r) == 1 and np.isclose(r.receita0[0] - r.custo0[0], .3 * r.receita0[0])


def test_faixa_da_soma():
    assert np.isclose(A.faixa_soma(None, [3, 4], 0), 5) and np.isclose(A.faixa_soma(None, [3, 4], 1), 7)
