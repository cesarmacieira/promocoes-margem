"""Árvores de decisão com reforço de gradiente: segunda estimativa, combinada com a da rede."""
from __future__ import annotations

import numpy as np

from promo.atributos import Resposta, com_desconto, sem_desconto

BASE = dict(learning_rate=.05, num_leaves=63, min_data_in_leaf=300, feature_fraction=.6, bagging_fraction=.7, bagging_freq=1, verbose=-1)


def por_semana(i, a, b):
    """Uma linha por semana de cada janela."""
    i, a, b = map(np.asarray, (i, a, b))
    e = np.repeat(np.arange(len(i)), b - a)
    return e, i[e], a[e] + (np.arange(len(e)) - np.r_[0, np.cumsum(b - a)][e]), a[e], b[e]


def matriz(f: dict) -> np.ndarray:
    return np.stack([np.asarray(v, np.float32) for v in f.values()], 1)


def linhas(p, i, a, b, frente: bool, resposta=None, desconto=None):
    e, i, t, a, b = por_semana(i, a, b)
    if not frente:
        f, base = sem_desconto(p, i, t, a, b)
        return e, t, matriz(f), base, list(f)
    if desconto is None:
        d = np.where(p.d[i, t] < .02, 0, p.d[i, t])
    else:
        d = np.asarray(desconto, float)[e] if np.ndim(desconto) else np.full(len(e), float(desconto))
    f, base = com_desconto(p, i, t, a, b, d, resposta)
    return e, t, matriz(f), base, list(f)


def ajustar(fontes, frente: bool, semente=0, fios=8):
    """fontes: [(painel, (i, a, b))]; a segunda base pesa um quarto da primeira."""
    import lightgbm as lgb
    Xs, ys, ws = [], [], []
    for n, (p, (i, a, b)) in enumerate(fontes):
        e, t, X, base, nomes = linhas(p, i, a, b, frente, Resposta(p) if frente else None)
        q = p.q[np.asarray(i)[e], t]
        k = ~np.isnan(base) & ~np.isnan(q)
        w = np.minimum(base[k], 2000)
        if n:
            w = np.sqrt(w) * .25 * ws[0].sum() / np.sqrt(w).sum()
        Xs.append(X[k]), ys.append(np.minimum(q[k] / base[k], 15 if frente else 8)), ws.append(w)
    par = dict(BASE, objective="tweedie", seed=semente, num_threads=fios)
    if frente:
        par["monotone_constraints"] = [1 if c in ("desconto", "previsto_elast") else 0 for c in nomes]
    return lgb.train(par, lgb.Dataset(np.concatenate(Xs), np.concatenate(ys), weight=np.concatenate(ws), feature_name=nomes), 400)


def prever(m, p, i, a, b, frente: bool, resposta=None, desconto=None) -> np.ndarray:
    """Venda somada em cada janela."""
    e, _, X, base, _ = linhas(p, i, a, b, frente, resposta, desconto)
    return np.bincount(e, m.predict(X, num_threads=2) * base, minlength=len(np.asarray(i)))
