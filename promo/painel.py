"""Painel semanal: uma linha por série (produto ou produto e loja) e uma coluna por semana."""
from dataclasses import dataclass, field

import numpy as np

LIMPA = 0.02      # desconto médio da semana abaixo disto: semana sem promoção
PROMO = 0.03      # desconto médio da semana a partir disto: semana de promoção
JANELA_MAX = 12   # promoção mais longa que isto já é o preço normal
KAPPA = 50.0      # peso, em unidades, que puxa o índice de categorias pequenas para 1


@dataclass
class Painel:
    q: np.ndarray            # unidades vendidas, NaN quando não há registro
    d: np.ndarray            # desconto médio da semana, de 0 a 0,9
    produto: np.ndarray      # código inteiro do produto de cada série
    categoria: np.ndarray    # código inteiro da categoria (dentro do mercado)
    mercado: np.ndarray      # código inteiro do mercado: cidade, rede ou arquivo
    limpa: np.ndarray = field(init=False)
    promo: np.ndarray = field(init=False)

    def __post_init__(self):
        ok = ~np.isnan(self.q)
        d = np.nan_to_num(self.d)
        self.d = d
        self.limpa = ok & (d < LIMPA)
        self.promo = ok & (d >= PROMO)
        venda = np.where(self.limpa, self.q, 0.0)
        self.nivel = _nivel(venda, self.limpa, 8, 8)
        self.icat, self.itot = self._indice(self.categoria, self.nivel), self._indice(self.mercado, self.nivel)
        self.bruto = Compacta(self.q, self.limpa)
        self.ajust = Compacta(self.q / self.icat, self.limpa)
        # versão para prever à frente: cada semana só é comparada com as anteriores
        atras = _nivel(venda, self.limpa, 8, 0)
        self.icat_f, self.itot_f = self._indice(self.categoria, atras), self._indice(self.mercado, atras)
        self.ajust_f = Compacta(self.q / self.icat_f, self.limpa)
        self.passado = _aceleracao(self.itot_f)

    def _indice(self, grupo, nivel):
        """Venda sem promoção do grupo na semana sobre o nível normal, sem contar o próprio produto."""
        usa = self.limpa & (nivel > 0)
        num, den = np.where(usa, self.q, 0.0), np.where(usa, nivel, 0.0)
        g = np.unique(grupo, return_inverse=True)[1]
        gp = np.unique(np.stack([g, self.produto], 1), axis=0, return_inverse=True)[1].ravel()
        def soma(m, k):
            r = np.zeros((k.max() + 1, m.shape[1]))
            np.add.at(r, k, m)
            return r[k]
        n = soma(num, g) - soma(num, gp)
        v = soma(den, g) - soma(den, gp)
        return np.clip((n + KAPPA) / (v + KAPPA), 0.2, 5.0)


class Compacta:
    """Semanas sem promoção encostadas à esquerda, para médias das k anteriores e das k seguintes."""

    def __init__(self, q, limpa):
        S, T = q.shape
        self.pos = np.zeros((S, T + 1), np.int32)
        self.pos[:, 1:] = np.cumsum(limpa, 1)
        i, t = np.nonzero(limpa)
        p = self.pos[i, t]
        v, v2, self.sem = np.zeros((S, T)), np.zeros((S, T)), np.full((S, T), -1, np.int32)
        v[i, p], v2[i, p], self.sem[i, p] = q[i, t], q[i, t] ** 2, t
        self.ac = np.concatenate([np.zeros((S, 1)), np.cumsum(v, 1)], 1)
        self.ac2 = np.concatenate([np.zeros((S, 1)), np.cumsum(v2, 1)], 1)
        self.n = self.pos[:, -1]

    def _faixa(self, i, lo, hi, ac):
        k = hi - lo
        return np.where(k > 0, (ac[i, hi] - ac[i, lo]) / np.maximum(k, 1), np.nan)

    def antes(self, i, a, k):
        hi = self.pos[i, a]
        return self._faixa(i, np.maximum(hi - k, 0), hi, self.ac)

    def depois(self, i, b, k):
        lo = self.pos[i, b]
        return self._faixa(i, lo, np.minimum(lo + k, self.n[i]), self.ac)

    def cv(self, i, a, k):
        hi = self.pos[i, a]
        lo = np.maximum(hi - k, 0)
        m, m2 = self._faixa(i, lo, hi, self.ac), self._faixa(i, lo, hi, self.ac2)
        return np.sqrt(np.maximum(m2 - m * m, 0)) / np.maximum(m, 1e-6)

    def ultima(self, i, a):
        hi = self.pos[i, a]
        return np.where(hi > 0, self.sem[i, np.maximum(hi - 1, 0)], -1)

    def proxima(self, i, b):
        lo = self.pos[i, b]
        T = self.sem.shape[1]
        return np.where(lo < self.n[i], self.sem[i, np.minimum(lo, T - 1)], -1)


def _nivel(v, m, atras, adiante):
    """Média das semanas sem promoção em volta de cada semana."""
    T = v.shape[1]
    z = lambda x: np.concatenate([np.zeros((len(x), 1)), np.cumsum(x, 1)], 1)
    av, am = z(v), z(m.astype(float))
    lo, hi = np.maximum(np.arange(T) - atras, 0), np.minimum(np.arange(T) + adiante + 1, T)
    n = am[:, hi] - am[:, lo]
    return np.where(n > 0, (av[:, hi] - av[:, lo]) / np.maximum(n, 1), 0.0)


def _aceleracao(idx):
    """Índice das últimas 4 semanas sobre as 13 anteriores: tendência recente do mercado."""
    T = idx.shape[1]
    ac = np.concatenate([np.zeros((len(idx), 1)), np.cumsum(idx, 1)], 1)
    a = np.arange(T + 1)
    m = lambda k: (ac[:, a] - ac[:, np.maximum(a - k, 0)]) / np.maximum(np.minimum(k, a), 1)
    return np.where(a > 0, m(4) / np.maximum(m(13), 1e-6), 1.0)


def episodios(promo, limpa):
    """Promoções: semanas seguidas com desconto. Devolve série, início e fim (exclusivo)."""
    z = np.zeros((len(promo), 1), bool)
    p = np.concatenate([z, promo, z], 1).astype(np.int8)
    dif = np.diff(p, axis=1)
    i, a = np.nonzero(dif == 1)
    _, b = np.nonzero(dif == -1)
    return i, a, b


def escondidas(p: Painel, usa, ini: int, fim: int, vezes: int, rng):
    """Janelas sem desconto, com a duração das promoções reais, que serão escondidas do modelo."""
    _, a, b = episodios(p.promo, p.limpa)
    dur = np.minimum(b - a, JANELA_MAX)
    s = np.nonzero(usa)[0]
    n = len(s) * vezes
    i, a = rng.choice(s, n), rng.integers(max(ini, 4), fim, n)
    b = a + rng.choice(dur, n)
    k = b <= fim
    i, a, b = i[k], a[k], b[k]
    ac = np.concatenate([np.zeros((len(p.q), 1), int), np.cumsum(p.limpa, 1)], 1)
    k = ac[i, b] - ac[i, a] == b - a
    return i[k], a[k], b[k]


def reais(p: Painel, usa, ini: int, fim: int, cortar: bool = True):
    i, a, b = episodios(p.promo, p.limpa)
    k = usa[i] & (a >= max(ini, 4)) & (a < fim) & (cortar | (b - a <= JANELA_MAX))
    return i[k], a[k], np.minimum(b[k], a[k] + JANELA_MAX)


def venda(p: Painel, i, a, b):
    """Venda da janela; semana sem registro conta zero nas duas pontas da comparação."""
    ac = np.concatenate([np.zeros((len(p.q), 1)), np.cumsum(np.nan_to_num(p.q), 1)], 1)
    return ac[i, b] - ac[i, a]
