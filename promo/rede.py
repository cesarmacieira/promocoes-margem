"""Entrada da rede neural e previsão em CPU (ONNX). A mesma montagem é usada no treino e no aplicativo."""
from __future__ import annotations

import numpy as np

from promo.atributos import referencia
from promo.painel import JANELA_MAX

ANTES, TAM = 32, 64      # 32 semanas antes do início, promoção de até 12 semanas, resto depois
CANAIS = 15


def tabelas(p) -> dict:
    """Matrizes que a rede consulta, uma linha por série e uma coluna por semana."""
    f = lambda x: np.nan_to_num(x).astype(np.float32)
    sazonal = np.where(p.limpa & (p.nivel > 0), np.clip(np.nan_to_num(p.q) / np.maximum(p.nivel, .25), 0, 8), 1)
    return {"q": f(p.q), "ok": ~np.isnan(p.q), "d": f(p.d), "icat": f(np.log(p.icat)), "itot": f(np.log(p.itot)),
            "icat_f": f(np.log(p.icat_f)), "itot_f": f(np.log(p.itot_f)), "saz": f(sazonal)}


def nivel_base(p, i, a, b, frente):
    """Nível da série: média das 8 semanas sem promoção de cada lado, ou só das anteriores quando se prevê à frente."""
    r1, n1 = referencia(p, i, a, a, np.minimum(b, p.q.shape[1]))
    r0, n0 = referencia(p, i, a, a, b, depois=False)
    return np.where(frente, r0, r1), np.where(frente, n0, n1)


def entrada(tab: dict, i, a, b, base, frente, desconto=None) -> np.ndarray:
    """Blocos (n, 64, 15). A venda da janela [a, b) nunca entra; com frente=True, nada depois de a entra."""
    T = tab["q"].shape[1]
    j = a[:, None] - ANTES + np.arange(TAM)[None]
    dentro = (j >= 0) & (j < T)
    jc, I = np.clip(j, 0, T - 1), i[:, None]
    fr = np.asarray(frente, bool)[:, None]
    jan, fut = (j >= a[:, None]) & (j < b[:, None]), j >= a[:, None]
    vis = dentro & ~(fr & fut)
    ve = tab["ok"][I, jc] & vis & ~jan
    bs = base[:, None]
    q = np.where(ve, np.clip(np.log((tab["q"][I, jc] + .5) / (bs + .5)), -4, 4), 0)
    d = np.where(dentro & ~(fr & (j >= b[:, None])), tab["d"][I, jc], 0)
    if desconto is not None:
        d = np.where(jan, np.asarray(desconto)[:, None] if np.ndim(desconto) == 1 else desconto, d)
    ja = j - 52
    oa, jac = ja >= 0, np.clip(ja, 0, T - 1)
    g = lambda m, k, c: np.where(c, m[I, k], 0)
    u = np.ones_like(q)
    return np.stack([q, ve, d, -np.log(1 - d), d >= .03, np.where(fr, g(tab["icat_f"], jc, vis), g(tab["icat"], jc, vis)),
                     np.where(fr, g(tab["itot_f"], jc, vis), g(tab["itot"], jc, vis)), vis,
                     np.where(oa, np.log(tab["saz"][I, jac] + .1), 0), g(tab["icat"], jac, oa), g(tab["itot"], jac, oa), oa, jan, u * fr, u * np.log1p(bs) / 5], -1).astype(np.float32)


class Rede:
    def __init__(self, caminhos):
        import onnxruntime as ort
        op = ort.SessionOptions()
        op.intra_op_num_threads = 2
        self.s = [ort.InferenceSession(str(c), op, providers=["CPUExecutionProvider"]) for c in caminhos]

    def razao(self, X: np.ndarray, lote: int = 512) -> np.ndarray:
        """Venda prevista de cada semana sobre o nível da série."""
        r = [np.mean([s.run(None, {"x": X[c:c + lote]})[0] for s in self.s], 0) for c in range(0, len(X), lote)]
        return np.concatenate(r) if r else np.zeros((0, TAM), np.float32)


def posicoes(a, b):
    """Máscara (n, 64) das semanas da janela."""
    k = np.arange(TAM)[None]
    return (k >= ANTES) & (k < ANTES + (b - a)[:, None])
