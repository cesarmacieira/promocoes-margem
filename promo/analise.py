"""Da venda ao resultado: o que cada promoção rendeu contra a semana normal e a simulação de uma campanha."""
from __future__ import annotations

import numpy as np
import pandas as pd

from promo.painel import JANELA_MAX, episodios, escondidas, reais, venda
from promo.rede import nivel_base

PERDEU, GANHOU, INCERTO = "Perdeu margem", "Ganhou margem", "Não dá para afirmar"
MIN_VIZ = 3


def largura(cal: dict, unidades, cv) -> np.ndarray:
    """Meia faixa de 80%, em logaritmo: maior para quem vende pouco e para quem oscila muito."""
    u, c = np.maximum(np.asarray(unidades, float), 1), np.clip(np.nan_to_num(np.asarray(cv, float), nan=.5), 0, 2)
    return cal["fator"] * np.sqrt(cal["fixo"] + cal["unidade"] / u + cal["oscila"] * c ** 2)


def faixa_soma(valor, desvio, rho: float):
    """Meia faixa da soma de estimativas cujos erros têm correlação rho."""
    s = np.asarray(desvio, float)
    return float(np.sqrt((1 - rho) * (s ** 2).sum() + rho * s.sum() ** 2)) if len(s) else 0.0


def conferir(h, modelo, cal: dict, maximo: int = 300) -> tuple[dict, dict]:
    """Mede o erro no próprio arquivo e ajusta a largura das faixas a ele.

    A venda sem desconto é conferida em semanas sem promoção escondidas; a campanha, nas promoções passadas, vistas só com
    o que se sabia antes. Com poucos casos, a faixa fica perto da medida no estudo (peso equivalente a 50 casos)."""
    p, rng = h.painel, np.random.default_rng(0)
    todos, T = np.ones(len(p.q), bool), p.q.shape[1]
    novo, medido = {k: dict(v) if isinstance(v, dict) else v for k, v in cal.items()}, {}
    vezes = int(np.ceil(6 * maximo / len(p.q)))
    for rot, casos in (("sem_desconto", escondidas(p, todos, 4, T, vezes, rng)), ("campanha", reais(p, todos, 12, T, cortar=False))):
        i, a, b = casos
        if len(i) == 0:
            continue
        frente = np.full(len(i), rot == "campanha")
        base, n = nivel_base(p, i, a, b, frente)
        q = venda(p, i, a, b)
        k = np.nonzero(~np.isnan(base) & (n >= MIN_VIZ) & (q > 0))[0]
        if len(k) > maximo:
            k = np.sort(rng.choice(k, maximo, replace=False))
        if len(k) < 10:
            continue
        i, a, b, q = i[k], a[k], b[k], q[k]
        f = modelo.campanha_passada(p, i, a, b) if frente[0] else modelo.normal(p, i, a, b)[0].sum(1)
        m8 = p.bruto.antes(i, a, 8)
        m8 = np.where(np.isnan(m8), base[k], m8) * (b - a)
        um = dict(cal[rot], fator=1.0)
        r = np.abs(np.log((q + .5) / (f + .5))) / largura(um, f, (p.ajust_f if frente[0] else p.ajust).cv(i, a, 26))
        novo[rot]["fator"] = float((len(k) * np.quantile(r, .8) + 50 * cal[rot]["fator"]) / (len(k) + 50))
        medido[rot] = dict(casos=len(k), modelo=float(np.abs(q - f).sum() / q.sum()), media8=float(np.abs(q - m8).sum() / q.sum()), total=float(f.sum() / q.sum() - 1))
    return novo, medido


def promocoes(h, modelo, cal: dict) -> tuple[pd.DataFrame, dict]:
    """Uma linha por promoção (produto, loja e semanas seguidas com desconto)."""
    p = h.painel
    i, a, b = episodios(p.promo, p.limpa)
    longa = b - a > JANELA_MAX
    avisos = {"achadas": len(i), "longas": int(longa.sum())}
    i, a, b = i[~longa], a[~longa], b[~longa]
    m, n = modelo.normal(p, i, a, b)
    ok = ~np.isnan(m[:, 0]) & (n >= MIN_VIZ)
    avisos["sem_historico"] = int((~ok).sum())
    i, a, b, m = i[ok], a[ok], b[ok], m[ok]
    linhas = []
    cv = np.nan_to_num(p.ajust.cv(i, a, 26), nan=.3)
    for k in range(len(i)):
        s, t = i[k], slice(a[k], b[k])
        q0 = m[k, :b[k] - a[k]]
        q, v, ch, c = np.nan_to_num(h.q[s, t]), np.nan_to_num(h.v[s, t]), h.cheio[s, t], h.custo[s, t]
        linhas.append((s, a[k], b[k], p.d[s, t].mean(), q.sum(), q0.sum(), v.sum(), (c * q).sum(), (ch * q).sum(), (ch * q0).sum(), (c * q0).sum()))
    r = pd.DataFrame(linhas, columns=["i", "a", "b", "desconto", "q", "q0", "receita", "custo", "cheio_q", "receita0", "custo0"])
    r["larg"] = largura(cal["sem_desconto"], r.q0, cv) if len(r) else []
    for c in ("produto", "loja", "categoria"):
        r[c] = h.series[c].to_numpy()[r.i] if len(r) else []
    r["inicio"] = h.semanas[r.a] if len(r) else pd.to_datetime([])
    r["semanas"] = r.b - r.a
    return r, avisos


def resultado(r: pd.DataFrame, verba: float = 0.0, rigor: float = 1.0) -> pd.DataFrame:
    """Margem com a promoção, margem sem ela e diferença. verba: parte do desconto paga pelo fornecedor.

    Poucas promoções ganham margem, e por isso um ganho aparente é mais vezes um engano da estimativa. Para afirmar que ganhou,
    a faixa é alargada pelo rigor, calibrado no estudo."""
    r = r.copy()
    r["verba"] = verba * (r.cheio_q - r.receita).clip(lower=0)
    r["margem"] = r.receita - r.custo + r.verba
    r["margem0"] = r.receita0 - r.custo0
    r["dif"] = r.margem - r.margem0
    alto, baixo = r.margem0 * np.exp(r.larg), r.margem0 * np.exp(-r.larg)
    r["dif_min"], r["dif_max"] = r.margem - np.maximum(alto, baixo), r.margem - np.minimum(alto, baixo)
    r["meia"] = (r.dif_max - r.dif_min) / 2
    ganho = r.margem - r.margem0 * np.where(r.margem0 > 0, np.exp(rigor * r.larg), np.exp(-rigor * r.larg))
    r["veredito"] = np.select([r.dif_max < 0, ganho > 0], [PERDEU, GANHOU], INCERTO)
    r["aumento"] = np.where(r.q0 > 0, r.q / r.q0 - 1, np.nan)
    return r


def por_produto(r: pd.DataFrame, rho: float, rigor: float = 1.0, chave: str = "produto") -> pd.DataFrame:
    linhas = []
    for nome, g in r.groupby(chave, sort=False):
        m = faixa_soma(g.dif, g.meia, rho)
        d = g.dif.sum()
        linhas.append((nome, g.categoria.iloc[0], len(g), g.q.sum(), g.q0.sum(), g.margem.sum(), g.margem0.sum(), d, d - m, d + m, np.average(g.desconto, weights=np.maximum(g.q, 1e-6))))
    x = pd.DataFrame(linhas, columns=[chave, "categoria", "promocoes", "q", "q0", "margem", "margem0", "dif", "dif_min", "dif_max", "desconto"])
    x["veredito"] = np.select([x.dif_max < 0, x.dif - rigor * (x.dif - x.dif_min) > 0], [PERDEU, GANHOU], INCERTO)
    return x.sort_values("dif")


def simular(h, modelo, cal: dict, series, semanas: int, descontos) -> pd.DataFrame:
    """Venda prevista para uma campanha que começa na semana seguinte ao fim do histórico."""
    p, T = h.painel, h.painel.q.shape[1]
    series, descontos = np.asarray(series), np.asarray(descontos, float)
    a, b = np.full(len(series), T), np.full(len(series), T + semanas)
    base, n = nivel_base(p, series, a, b, np.ones(len(series), bool))
    ok = ~np.isnan(base) & (n >= MIN_VIZ) & (T - 1 - p.ajust_f.ultima(series, a) <= 13)
    series, a = series[ok], a[ok]
    if not len(series):
        return pd.DataFrame()
    r = modelo.campanha(p, series, semanas, descontos)
    cv = np.nan_to_num(p.ajust_f.cv(series, a, 26), nan=.3)
    larg = largura(cal["campanha"], r, cv[None])
    ch, c = h.cheio[series, -1], h.custo[series, -1]
    meia = [faixa_soma(l, l * np.sinh(g), cal["campanha"]["rho"]) for l, g in zip(r, larg)]
    return pd.DataFrame({"desconto": descontos, "q": r.sum(1), "meia": meia, "receita_cheia": (r * ch).sum(1), "custo": (r * c).sum(1)})


def resultado_campanha(s: pd.DataFrame, verba: float = 0.0, custo_fixo: float = 0.0) -> pd.DataFrame:
    """A primeira linha precisa ser a de desconto zero."""
    s = s.copy()
    s["receita"] = s.receita_cheia * (1 - s.desconto)
    s["margem"] = s.receita - s.custo + verba * s.receita_cheia * s.desconto - np.where(s.desconto > 0, custo_fixo, 0)
    s["dif"] = s.margem - s.margem.iloc[0]
    # o erro do nível de venda multiplica a diferença toda; o erro do efeito do desconto, a margem da campanha
    efeito = np.minimum(s.desconto / .1, 1)
    s["meia_dif"] = np.hypot(s.dif, s.margem * efeito) * s.meia / s.q
    s["unidades_empate"] = np.where(s.margem > 0, s.q * s.margem.iloc[0] / s.margem, np.nan)
    return s
