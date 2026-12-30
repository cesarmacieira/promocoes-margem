"""Estimativa do aplicativo: média ponderada da rede neural e das árvores de decisão."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from promo import arvores as Ar
from promo.atributos import Resposta
from promo.rede import ANTES, JANELA_MAX, Rede, entrada, nivel_base, posicoes, tabelas


class Estimador:
    def __init__(self, pasta: Path, pesos: dict):
        import lightgbm as lgb
        pasta = Path(pasta)
        self.rede, self.pesos = Rede(sorted(pasta.glob("rede_*.onnx"))), pesos
        # o texto é lido pelo Python porque o caminho pode ter acentos
        abrir = lambda n: lgb.Booster(model_str=(pasta / n).read_text(encoding="utf-8"))
        self.normal_, self.campanha_ = abrir("arvores_sem_desconto.txt"), abrir("arvores_campanha.txt")

    def normal(self, p, i, a, b):
        """Unidades por semana com desconto zero, vendo antes e depois. Devolve (n, 12) e as semanas vizinhas disponíveis."""
        i, a, b = map(np.asarray, (i, a, b))
        base, n = nivel_base(p, i, a, b, np.zeros(len(i), bool))
        m, ok = np.full((len(i), JANELA_MAX), np.nan), np.nonzero(~np.isnan(base))[0]
        if len(ok):
            i, a, b, base = i[ok], a[ok], b[ok], base[ok]
            tab, r = tabelas(p), []
            for c in range(0, len(ok), 2048):
                f = slice(c, c + 2048)
                X = entrada(tab, i[f], a[f], b[f], base[f], np.zeros(len(i[f]), bool), desconto=0.0)
                r.append(self.rede.razao(X)[:, ANTES:ANTES + JANELA_MAX] * base[f, None])
            r = np.where(posicoes(a, b)[:, ANTES:ANTES + JANELA_MAX], np.concatenate(r), 0)
            e, t, X, bt, _ = Ar.linhas(p, i, a, b, False)
            v = np.zeros_like(r)
            v[e, t - a[e]] = self.normal_.predict(X, num_threads=2) * bt
            w = self.pesos["sem_desconto"]
            m[ok] = w * r + (1 - w) * v
        return m, n

    def campanha(self, p, series, semanas: int, descontos) -> np.ndarray:
        """Unidades somadas da campanha que começa depois da última semana: (descontos, séries)."""
        T, n, D = p.q.shape[1], len(series), len(descontos)
        a, b = np.full(n, T), np.full(n, T + semanas)
        base, _ = nivel_base(p, series, a, b, np.ones(n, bool))
        tab = tabelas(p)
        X = np.concatenate([entrada(tab, series, a, b, base, np.ones(n, bool), desconto=float(d)) for d in descontos])
        r = self.rede.razao(X)[:, ANTES:ANTES + semanas].sum(1).reshape(D, n) * base[None]
        rep = lambda x: np.tile(x, D)
        v = Ar.prever(self.campanha_, p, rep(series), rep(a), rep(b), True, Resposta(p), np.repeat(np.asarray(descontos, float), n)).reshape(D, n)
        w = self.pesos["campanha"]
        return np.maximum.accumulate(w * r + (1 - w) * v, 0)      # desconto maior nunca reduz a venda prevista

    def campanha_passada(self, p, i, a, b) -> np.ndarray:
        """Previsão das promoções que já ocorreram, só com o que se sabia antes de cada uma."""
        fr = np.ones(len(i), bool)
        base, _ = nivel_base(p, i, a, b, fr)
        r = (self.rede.razao(entrada(tabelas(p), i, a, b, base, fr)) * posicoes(a, b)).sum(1) * base
        w = self.pesos["campanha"]
        return w * r + (1 - w) * Ar.prever(self.campanha_, p, i, a, b, True, Resposta(p))
