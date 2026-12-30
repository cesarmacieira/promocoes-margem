"""ETAPA 4 - Mede o erro em produtos fora do treino, ajusta as faixas e confere a estimativa de três formas."""
import json

import numpy as np

import config as C
from promo import treino as T
from promo.analise import faixa_soma, largura


def grupo(*c):
    return np.unique(np.stack(c, 1), axis=0, return_inverse=True)[1].ravel()


def erro(q, f, k=None) -> float:
    if k is not None:
        q, f = np.bincount(k, q), np.bincount(k, f)
    return float(np.abs(q - f).sum() / q.sum())


def ler(fase: str, pesos: dict | None = None) -> dict:
    z = np.load(C.PROC / f"casos_{fase}.npz")
    M = {n: {c: z[f"{n}_{c}"] for c in ("i", "a", "b", "q", "base", "media8", "cv", "d")} for n in ("esc", "rea", "eesc", "erea")}
    for n in M:
        for c in ("f", "q0") if n.endswith("rea") else ("f",):
            for origem in ("prev", "arv"):
                v = np.full(len(M[n]["q"]), np.nan)
                for g in range(C.GRUPOS):
                    p = np.load(C.PROC / f"{origem}_{fase}_{g}.npz")
                    v[p[n + "_k"]] = p[f"{n}_{c}"]
                assert not np.isnan(v).any()
                M[n][f"{origem}_{c}"] = v
            if pesos:
                w = pesos["campanha" if n.endswith("rea") and c != "q0" else "sem_desconto"]
                M[n][c] = w * M[n]["prev_" + c] + (1 - w) * M[n]["arv_" + c]
    return M


def parte(x, k) -> dict:
    return {c: v[k] for c, v in x.items()}


def dividir(M, B) -> tuple[dict, dict]:
    """A segunda base tem um ano só. Dois grupos de produtos servem para escolher pesos e faixas; os outros três, para medir."""
    escolha = {n: np.isin(B.grupo_eua[M[n]["i"]], (0, 1)) for n in ("eesc", "erea")}
    return {n: parte(M[n], k) for n, k in escolha.items()}, {n: parte(M[n], ~k) for n, k in escolha.items()}


def escolher_pesos(M, E) -> tuple[dict, dict]:
    """Peso da rede em cada tarefa: o de menor erro médio entre as duas bases, em passos de 0,1."""
    pesos, curva = {}, {}
    for n, rot in (("esc", "sem_desconto"), ("rea", "campanha")):
        c = {f"{w:.1f}": float(np.mean([erro(x["q"], w * x["prev_f"] + (1 - w) * x["arv_f"]) for x in (M[n], E["e" + n])])) for w in np.linspace(0, 1, 11)}
        curva[rot], pesos[rot] = c, float(min(c, key=c.get))
    return pesos, curva


def quadro(x, B, col) -> dict:
    prod, cid = B.z["prod"][x["i"]], B.z["city"][x["i"]]
    f = x[col]
    return dict(janela=erro(x["q"], f), cidade=erro(x["q"], f, grupo(prod, cid, x["a"], x["b"])), produto_cidade=erro(x["q"], f, grupo(prod, cid)), produto=erro(x["q"], f, grupo(prod)),
                mediana=float(np.median(np.abs(f / np.maximum(x["q"], 1) - 1))), total=float(f.sum() / x["q"].sum() - 1))


def ic(x, B, col, rng, vezes=400) -> list:
    """Intervalo de 95% do erro por janela, sorteando produtos inteiros."""
    k = np.unique(B.z["prod"][x["i"]], return_inverse=True)[1]
    e, q = np.bincount(k, np.abs(x["q"] - x[col])), np.bincount(k, x["q"])
    s = rng.integers(0, len(e), (vezes, len(e)))
    return np.quantile(e[s].sum(1) / q[s].sum(1), [.025, .975]).tolist()


def ajustar_faixa(x, e, B) -> dict:
    """Desvio do logaritmo em função do volume e da oscilação, com as duas bases; fator que contém 80% dos casos da base principal."""
    from scipy.optimize import nnls
    A, y = [], []
    for z in (x, e):
        f, cv = np.maximum(z["f"], 1), np.clip(np.nan_to_num(z["cv"], nan=.5), 0, 2)
        r = np.abs(np.log((z["q"] + .5) / (f + .5)))
        w = 1 / np.sqrt(len(f))
        A.append(w * np.stack([np.ones(len(f)), 1 / f, cv ** 2], 1))
        y.append(w * np.minimum(r, np.quantile(r, .98)) ** 2)
    c, _ = nnls(np.concatenate(A), np.concatenate(y))
    cal = dict(fixo=float(c[0]), unidade=float(c[1]), oscila=float(c[2]), fator=1.0)
    l = largura(cal, x["f"], x["cv"])
    cal["fator"] = float(np.quantile(np.abs(np.log((x["q"] + .5) / (x["f"] + .5))) / l, .8))
    # correlação entre os erros do mesmo produto: a menor que faz a faixa da soma conter 80% dos produtos
    k = grupo(B.z["prod"][x["i"]])
    meia, dif = x["f"] * np.sinh(largura(cal, x["f"], x["cv"])), np.abs(np.bincount(k, x["q"] - x["f"]))
    s2, s1 = np.bincount(k, meia ** 2), np.bincount(k, meia)
    grade = np.linspace(0, 1, 101)
    cob = np.array([np.mean(dif <= np.sqrt((1 - h) * s2 + h * s1 ** 2)) for h in grade])
    cal["rho"] = float(grade[np.argmax(cob >= .8)] if cob.max() >= .8 else 1.0)
    return cal


def cobertura(x, B, cal) -> dict:
    l = largura(cal, x["f"], x["cv"])
    k = grupo(B.z["prod"][x["i"]])
    meia = x["f"] * np.sinh(l)
    s = np.sqrt((1 - cal["rho"]) * np.bincount(k, meia ** 2) + cal["rho"] * np.bincount(k, meia) ** 2)
    return dict(janela=float(np.mean(np.abs(np.log((x["q"] + .5) / (x["f"] + .5))) <= l)), produto=float(np.mean(np.abs(np.bincount(k, x["q"] - x["f"])) <= s)), meia_faixa_mediana=float(np.median(np.sinh(l))))


def por_faixa(x) -> list:
    v = x["f"] / (x["b"] - x["a"])
    lim = [0, 50, 100, 200, 500, np.inf]
    return [dict(de=lo, ate=None if np.isinf(hi) else hi, casos=int(k.sum()), modelo=erro(x["q"][k], x["f"][k]), media8=erro(x["q"][k], x["media8"][k]))
            for lo, hi in zip(lim, lim[1:]) if (k := (v >= lo) & (v < hi)).sum() > 100]


def por_duracao(x) -> list:
    n = x["b"] - x["a"]
    return [dict(de=lo, ate=hi, casos=int(k.sum()), modelo=erro(x["q"][k], x["f"][k]), media8=erro(x["q"][k], x["media8"][k])) for lo, hi in ((1, 1), (2, 3), (4, 6), (7, 12)) if (k := (n >= lo) & (n <= hi)).sum() > 100]


def veredito(esc, rea, cal, rng, rigor=1.0) -> dict:
    """Resposta conhecida: a venda sem desconto é a observada na janela escondida; o desconto e o efeito vêm de promoções reais de 2024."""
    n = len(esc["q"])
    s = rng.integers(0, len(rea["q"]), n)
    d, efeito = rea["d"][s], np.clip(rea["q"][s] / np.maximum(rea["q0"][s], 1), .3, 8)
    saida = {}
    for mg in (.2, .3, .4):
        m0, m1 = mg, 1 - d - (1 - mg)
        q1 = esc["q"] * efeito
        certo = q1 * m1 - esc["q"] * m0
        est, l = q1 * m1 - esc["f"] * m0, largura(cal, esc["f"], esc["cv"])
        lo, hi = q1 * m1 - esc["f"] * np.exp(rigor * l) * m0, q1 * m1 - esc["f"] * np.exp(-l) * m0
        c = (hi < 0) | (lo > 0)
        saida[f"{mg:.2f}"] = dict(conclusivas=float(c.mean()), acerto=float((np.sign(est) == np.sign(certo))[c].mean()), acerto_todas=float((np.sign(est) == np.sign(certo)).mean()),
                                  perde_de_fato=float((certo < 0).mean()),
                                  # leitura por lado: do que foi chamado de ganho, quanto era ganho; dos ganhos reais, quantos foram chamados de prejuízo
                                  ganho_certo=float((certo > 0)[lo > 0].mean()), ganho_chamado_de_perda=float((hi < 0)[certo > 0].mean()), perda_certa=float((certo < 0)[hi < 0].mean()), ganho_sem_conclusao=float((~c)[certo > 0].mean()), erro_total=float(est.sum() / certo.sum() - 1))
    return saida


def lojas_sem_desconto(B, p, x) -> dict:
    """Mesmo produto e mesmas semanas em cidades sem desconto: segunda estimativa, que não usa o modelo."""
    z = B.z
    onde = {k: np.nonzero(z["prod"] == k)[0] for k in np.unique(z["prod"])}

    def comparar(i, a, b):
        r = np.full(len(i), np.nan)
        for n, (s, u, v) in enumerate(zip(i, a, b)):
            o = onde[z["prod"][s]]
            o = o[z["city"][o] != z["city"][s]]
            o = o[p.limpa[o, u:v].all(1) & (p.limpa[o, max(u - 8, 0):u].sum(1) >= 4)]
            ls = p.limpa[s, max(u - 8, 0):u]
            if len(o) < 5 or ls.sum() < 4:
                continue
            L = p.limpa[o, u - 8:u]
            pre = (np.where(L, p.q[o, u - 8:u], 0).sum(1) / L.sum(1)).sum()
            if pre > 0:
                r[n] = p.q[s, u - 8:u][ls].mean() * p.q[o, u:v].sum() / pre
        return r
    saida = {}
    for n, est in (("esc", "f"), ("rea", "q0")):
        c = comparar(x[n]["i"], x[n]["a"], x[n]["b"])
        k = ~np.isnan(c)
        prod = grupo(B.z["prod"][x[n]["i"][k]])
        saida[n] = dict(casos=int(k.sum()), produtos=int(prod.max() + 1), total=float(x[n][est][k].sum() / c[k].sum() - 1), diferenca=erro(c[k], x[n][est][k]), por_produto=erro(c[k], x[n][est][k], prod))
        if n == "rea":
            q, f, d = x[n]["q"][k], x[n][est][k], x[n]["d"][k]
            sm, sc = np.bincount(prod, f), np.bincount(prod, c[k])
            maior = np.argmax(np.abs(sm - sc))
            saida[n].update(mediana_por_produto=float(np.median(sm / sc) - 1), sem_o_maior=float(np.delete(sm, maior).sum() / np.delete(sc, maior).sum() - 1),
                            por_desconto=[dict(de=lo, ate=hi, casos=int(j.sum()), total=float(f[j].sum() / c[k][j].sum() - 1), aumento_modelo=float(q[j].sum() / f[j].sum() - 1), aumento_comparacao=float(q[j].sum() / c[k][j].sum() - 1))
                                          for lo, hi in ((.03, .05), (.05, .1), (.1, .2), (.2, .9)) if (j := (d >= lo) & (d < hi)).sum() > 50])
            saida[n].update(aumento_modelo=float(q.sum() / x[n][est][k].sum() - 1), aumento_comparacao=float(q.sum() / c[k].sum() - 1))
        else:
            saida[n].update(erro_comparacao=erro(x[n]["q"][k], c[k]), erro_modelo=erro(x[n]["q"][k], x[n]["f"][k]))
    return saida


def segunda(x, prod, cal, rng) -> dict:
    """Medidas na segunda base: por produto e período e somando cada produto."""
    k, l = np.unique(prod[x["i"]], return_inverse=True)[1], largura(cal, x["f"], x["cv"])
    e, q = np.bincount(k, np.abs(x["q"] - x["f"])), np.bincount(k, x["q"])
    s = rng.integers(0, len(e), (400, len(e)))
    # largura refeita como no aplicativo: 300 casos do próprio varejista, mais 50 com o valor do estudo
    r = np.abs(np.log((x["q"] + .5) / (x["f"] + .5))) / l
    c = rng.choice(len(r), min(300, len(r) // 2), replace=False)
    novo, fora = (len(c) * np.quantile(r[c], .8) + 50) / (len(c) + 50), np.setdiff1d(np.arange(len(r)), c)
    r1 = dict(casos=len(x["q"]), produtos=int(k.max() + 1), total=float(x["f"].sum() / x["q"].sum() - 1), cobertura_estudo=float((r <= 1).mean()), cobertura_ajustada=float((r[fora] <= novo).mean()),
              ic95=np.quantile(e[s].sum(1) / q[s].sum(1), [.025, .975]).tolist())
    for nome, col in (("modelo", "f"), ("rede", "prev_f"), ("arvores", "arv_f"), ("media8", "media8")):
        r1[nome] = dict(janela=erro(x["q"], x[col]), produto=erro(x["q"], x[col], k))
    return r1


def main() -> None:
    B, rng = T.Base(), np.random.default_rng(5)
    bruto = ler("val")
    pesos, curva = escolher_pesos(bruto, dividir(bruto, B)[0])
    va, te = ler("val", pesos), ler("teste", pesos)
    ev, et = dividir(va, B)[0], dividir(te, B)[1]
    ROT = (("esc", "sem_desconto"), ("rea", "campanha"))
    cal = {"pesos": pesos} | {rot: ajustar_faixa(va[n], ev["e" + n], B) for n, rot in ROT}
    # rigor para afirmar ganho: o menor que acerta 85% dos ganhos afirmados na validação, na média das três margens
    for rigor in np.arange(1, 4.05, .1):
        v = veredito(va["esc"], va["rea"], cal["sem_desconto"], np.random.default_rng(6), rigor)
        if np.mean([z["ganho_certo"] for z in v.values()]) >= .85:
            break
    cal["rigor_ganho"] = round(float(rigor), 1)
    r = {"teste": {}, "validacao": {}, "curva_pesos": curva, "eua": {}}
    prod_eua = np.load(C.PROC / "painel_eua.npz")["prod"]
    for n, rot in ROT:
        r["eua"][rot] = segunda(et["e" + n], prod_eua, cal[rot], rng)
        for nome, M in (("validacao", va), ("teste", te)):
            x = M[n]
            r[nome][rot] = dict(casos=len(x["q"]), produtos=len(np.unique(B.z["prod"][x["i"]])), modelo=quadro(x, B, "f"), rede=quadro(x, B, "prev_f"), arvores=quadro(x, B, "arv_f"), media8=quadro(x, B, "media8"),
                                ic95=ic(x, B, "f", rng), ic95_media8=ic(x, B, "media8", rng), volume=por_faixa(x), duracao=por_duracao(x), cobertura=cobertura(x, B, cal[rot]))
    r["veredito"] = veredito(te["esc"], va["rea"], cal["sem_desconto"], np.random.default_rng(8), cal["rigor_ganho"])
    r["veredito_sem_rigor"] = veredito(te["esc"], va["rea"], cal["sem_desconto"], np.random.default_rng(8))
    r["cidades"] = lojas_sem_desconto(B, B.painel(B.T), te)
    x = te["rea"]
    r["perda_reais"] = {f"{m:.2f}": float(np.mean(x["q"] * (m - x["d"]) < x["q0"] * m)) for m in (.2, .3, .4)}
    # efeito médio do desconto, por tamanho do desconto, nas promoções do período de teste
    lim = [.03, .1, .2, .3, .5]
    r["efeito"] = [dict(de=lo, ate=hi, casos=int(k.sum()), aumento=float(x["q"][k].sum() / x["q0"][k].sum() - 1)) for lo, hi in zip(lim, lim[1:]) if (k := (x["d"] >= lo) & (x["d"] < hi)).sum() > 100]
    for nome, v in (("avaliacao", r), ("calibracao", cal)):
        (C.RELATORIOS / f"{nome}.json").write_text(json.dumps(v, indent=1), encoding="utf-8")
    amostra = rng.choice(len(te["esc"]["q"]), 3000, replace=False)
    np.savez_compressed(C.APP / "amostra_teste.npz", q=te["esc"]["q"][amostra].astype(np.float32), f=te["esc"]["f"][amostra].astype(np.float32))
    print(json.dumps(r, indent=1), cal)


if __name__ == "__main__":
    main()
