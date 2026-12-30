"""Atributos relativos ao histórico da própria série, para valer em qualquer varejista."""
import numpy as np

K = (1, 2, 4, 8, 13, 26)


def _r(x, base):
    return np.clip(x / base, 0, 20)


def referencia(p, i, t, a, b, depois=True):
    """Venda normal esperada pela média das semanas vizinhas sem promoção, ajustada pelo mercado."""
    aj = p.ajust if depois else p.ajust_f
    an = aj.antes(i, a, 8)
    if depois:
        de = p.ajust.depois(i, b, 8)
        na = np.minimum(p.ajust.pos[i, a], 8)
        nd = np.minimum(p.ajust.n[i] - p.ajust.pos[i, b], 8)
        m = (np.nan_to_num(an) * na + np.nan_to_num(de) * nd) / np.maximum(na + nd, 1)
        n = na + nd
    else:
        m, n = an, np.minimum(aj.pos[i, a], 8)
    return np.where(n >= 3, np.maximum(m, 0.25), np.nan), n


def sem_desconto(p, i, t, a, b):
    """Semana t da janela [a, b) de cada série i, usando só o que está fora da janela."""
    base, n = referencia(p, i, t, a, b)
    f = {}
    for k in K:
        f[f"antes{k}"] = _r(p.ajust.antes(i, a, k), base)
        f[f"depois{k}"] = _r(p.ajust.depois(i, b, k), base)
    for k in (4, 13):
        f[f"antes_b{k}"] = _r(p.bruto.antes(i, a, k), base)
        f[f"depois_b{k}"] = _r(p.bruto.depois(i, b, k), base)
    f["icat"], f["itot"] = p.icat[i, t], p.itot[i, t]
    f["icat_viz"] = p.icat[i, t] / np.maximum(p.icat[i, np.maximum(a - 1, 0)], 0.1)
    f["cv"], f["volume"] = p.ajust.cv(i, a, 13), np.log1p(base)
    f["cv26"] = p.ajust.cv(i, a, 26)
    f["n_viz"], f["n_antes"] = n, np.minimum(p.ajust.pos[i, a], 52)
    f["n_depois"] = np.minimum(p.ajust.n[i] - p.ajust.pos[i, b], 52)
    u, x = p.ajust.ultima(i, a), p.ajust.proxima(i, b)
    f["dist_antes"] = np.where(u >= 0, t - u, np.nan)
    f["dist_depois"] = np.where(x >= 0, x - t, np.nan)
    f["duracao"], f["posicao"] = b - a, t - a
    f.update(_ano_anterior(p, i, t, base))
    f.update(_promo_recente(p, i, a))
    return f, base * p.icat[i, t]


def com_desconto(p, i, t, a, b, desc, resposta):
    """Previsão antes da campanha: só semanas anteriores a a e o desconto planejado."""
    base, n = referencia(p, i, t, a, b, depois=False)
    f = {"desconto": desc}
    for k in K:
        f[f"antes{k}"] = _r(p.ajust_f.antes(i, a, k), base)
    for k in (4, 13):
        f[f"antes_b{k}"] = _r(p.bruto.antes(i, a, k), base)
    f["mercado4_13"] = p.passado[i, a]
    f["icat_ant"], f["itot_ant"] = p.icat_f[i, a - 1], p.itot_f[i, a - 1]
    f["cv"], f["cv26"], f["volume"] = p.ajust_f.cv(i, a, 13), p.ajust_f.cv(i, a, 26), np.log1p(base)
    f["n_antes"] = np.minimum(p.ajust_f.pos[i, a], 52)
    f["dist_antes"] = t - p.ajust_f.ultima(i, a)
    f["duracao"], f["posicao"] = b - a, t - a
    f.update(_ano_anterior(p, i, t, base))
    # mercado um ano antes: semana t contra o início da janela
    T = p.q.shape[1]
    ta, aa = t - 52, a - 53
    ok = aa >= 0
    f["sazonal_cat"] = np.where(ok, p.icat[i, np.maximum(ta, 0)] / np.maximum(p.icat[i, np.maximum(aa, 0)], 0.1), np.nan)
    f["sazonal_tot"] = np.where(ok, p.itot[i, np.maximum(ta, 0)] / np.maximum(p.itot[i, np.maximum(aa, 0)], 0.1), np.nan)
    f.update(_promo_recente(p, i, a))
    f.update(resposta.consulta(i, a, desc))
    return f, base


def _ano_anterior(p, i, t, base):
    ta = t - 52
    ok = (ta >= 0) & p.limpa[i, np.maximum(ta, 0)] & (p.nivel[i, np.maximum(ta, 0)] > 0)
    ta = np.maximum(ta, 0)
    v = p.q[i, ta] / np.maximum(p.nivel[i, ta], 1e-6)
    return {"ano_ant": np.where(ok, np.clip(v, 0, 10), np.nan)}


def _promo_recente(p, i, a):
    ac = p.__dict__.get("_acd")
    if ac is None:
        z = np.zeros((len(p.d), 1))
        ac = p._acd = np.concatenate([z, np.cumsum(p.d, 1)], 1)
        p._acp = np.concatenate([z, np.cumsum(p.promo, 1)], 1)
    lo = np.maximum(a - 8, 0)
    n = np.maximum(a - lo, 1)
    return {"promo8": (p._acp[i, a] - p._acp[i, lo]) / n, "desc8": (ac[i, a] - ac[i, lo]) / n,
            "desc1": np.where(a > 0, p.d[i, np.maximum(a - 1, 0)], np.nan)}


class Resposta:
    """Quanto a venda subiu nas promoções passadas do produto, da categoria e do mercado."""

    def __init__(self, p):
        T = p.q.shape[1]
        i, t = np.nonzero(p.promo)
        # nível só com semanas anteriores, para não olhar o futuro
        niv = p.ajust_f.antes(i, t, 8)
        ok = (p.ajust_f.pos[i, t] >= 3) & (niv > 0.25)
        i, t, niv = i[ok], t[ok], niv[ok]
        self.T = T
        cod = lambda k: np.unique(k, axis=0, return_inverse=True)[1].ravel()
        self.gr = {"ser": np.arange(len(p.q)), "prod": cod(np.stack([p.mercado, p.produto], 1)), "cat": cod(p.categoria), "mer": cod(p.mercado)}
        y = np.log(np.clip((p.q[i, t] + 0.5) / (niv + 0.5), 0.05, 50))
        x, w = -np.log(1 - p.d[i, t]), np.sqrt(niv)
        self.tab = {}
        for nome, gr in self.gr.items():
            k = gr[i]
            G = gr.max() + 1
            r = {}
            for m, v in (("xx", w * x * x), ("xy", w * x * y), ("w", w), ("y", w * y), ("x", w * x)):
                z = np.zeros((G, T + 1))
                np.add.at(z, (k, t + 1), v)
                r[m] = np.cumsum(z, 1)
            r["n"] = np.zeros((G, T + 1))
            np.add.at(r["n"], (k, t + 1), 1)
            r["n"] = np.cumsum(r["n"], 1)
            self.tab[nome] = r

    def consulta(self, i, a, desc):
        x = -np.log(1 - np.minimum(desc, 0.9))
        f, ant = {}, np.full(len(i), 1.5)
        for nome in ("mer", "cat", "prod", "ser"):
            r, g = self.tab[nome], self.gr[nome][i]
            xx, xy = r["xx"][g, a], r["xy"][g, a]
            lam = 2.0                                    # encolhe para o nível de cima quando há poucas promoções
            e = np.clip((xy + lam * ant) / (xx + lam), -2, 12)
            f[f"elast_{nome}"], ant = e, e
            if nome in ("prod", "ser"):
                f[f"n_promo_{nome}"] = np.minimum(r["n"][g, a], 30)
                f[f"efeito_{nome}"] = np.where(r["w"][g, a] > 0, r["y"][g, a] / np.maximum(r["w"][g, a], 1e-9), np.nan)
                f[f"desc_{nome}"] = np.where(r["w"][g, a] > 0, 1 - np.exp(-r["x"][g, a] / np.maximum(r["w"][g, a], 1e-9)), np.nan)
        f["previsto_elast"] = np.exp(ant * x)
        return f
