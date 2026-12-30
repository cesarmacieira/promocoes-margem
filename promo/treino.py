"""Conjuntos de treino e de medição, e a rede neural (só para o treino; o aplicativo usa promo/rede.py)."""
from __future__ import annotations

import datetime as dt

import numpy as np

import config as C
from promo.painel import Painel, escondidas, reais, venda
from promo.rede import ANTES, CANAIS, JANELA_MAX, TAM, nivel_base, tabelas


def semana(s: str) -> int:
    return (dt.date.fromisoformat(s) - dt.date.fromisoformat(C.INICIO)).days // 7


class Base:
    def __init__(self):
        z = np.load(C.PROC / "painel.npz")
        self.z, self.T = {k: z[k] for k in z.files}, z["Q"].shape[1]
        rng = np.random.default_rng(C.SEMENTE)
        u = rng.permutation(np.unique(self.z["prod"]))
        grupo = dict(zip(u, np.arange(len(u)) % C.GRUPOS))
        self.grupo = np.array([grupo[x] for x in self.z["prod"]])       # produtos inteiros em cada grupo
        v, t = semana(C.INICIO_VALIDACAO), semana(C.INICIO_TESTE)
        self.fases = {"val": (v, t), "teste": (t, self.T), "final": (self.T, self.T)}

        e = np.load(C.PROC / "painel_eua.npz")
        self.eua = Painel(e["Q"], e["D"], e["prod"], e["cat"], e["city"])
        self.grupo_eua = rng.permutation(np.arange(len(e["Q"])) % C.GRUPOS)

    def painel(self, ate: int) -> Painel:
        """Painel cortado: quem treina até uma data não enxerga nada depois dela."""
        z = self.z
        return Painel(z["Q"][:, :ate].copy(), z["D"][:, :ate].copy(), z["prod"], z["cat"], z["city"])


def amostra(p: Painel, usa, rng, sorteios: int = 55):
    """Promoções reais e janelas sem desconto, cada uma vista de dois modos: com e sem as semanas seguintes."""
    fim = p.q.shape[1]
    r, e = reais(p, usa, 0, fim), escondidas(p, usa, 0, fim, sorteios, rng)
    i, a, b = (np.concatenate([x, x, y, y]) for x, y in zip(r, e))
    nr, ne = len(r[0]), len(e[0])
    frente = np.r_[np.ones(nr), np.zeros(nr + ne), np.ones(ne)].astype(bool)
    k = np.r_[np.ones(2 * nr + ne, bool), rng.random(ne) < .3]
    i, a, b, frente = i[k], a[k], b[k], frente[k]
    base, _ = nivel_base(p, i, a, b, frente)
    k = ~np.isnan(base)
    return i[k], a[k], b[k], base[k], frente[k]


def criar_rede(largura=160, camadas=5, cabecas=8):
    import torch
    from torch import nn

    class Rede(nn.Module):
        """Camadas de atenção sobre 64 semanas; a saída é a venda de cada semana sobre o nível da série."""

        def __init__(self):
            super().__init__()
            self.e = nn.Linear(CANAIS, largura)
            self.p = nn.Parameter(torch.randn(TAM, largura) * .02)
            self.b = nn.TransformerEncoder(nn.TransformerEncoderLayer(largura, cabecas, largura * 3, .1, "gelu", batch_first=True, norm_first=True), camadas, enable_nested_tensor=False)
            self.o = nn.Sequential(nn.LayerNorm(largura), nn.Linear(largura, 1))

        def forward(self, x):
            return torch.exp(self.o(self.b(self.e(x) + self.p)).squeeze(-1).clamp(-5, 4))
    return Rede()


class NaPlaca:
    """As mesmas tabelas e a mesma montagem de promo/rede.py, em tensores, para montar os lotes na placa de vídeo."""

    def __init__(self, p: Painel, disp="cuda"):
        import torch
        self.t, self.disp = {k: torch.tensor(v, device=disp) for k, v in tabelas(p).items()}, disp
        self.T = p.q.shape[1]

    def lote(self, i, a, b, base, frente):
        import torch
        t, T = self.t, self.T
        j = a[:, None] - ANTES + torch.arange(TAM, device=self.disp)[None]
        dentro = (j >= 0) & (j < T)
        jc, I, fr, bs = j.clamp(0, T - 1), i[:, None], frente[:, None], base[:, None]
        jan, fut = (j >= a[:, None]) & (j < b[:, None]), j >= a[:, None]
        vis = dentro & ~(fr & fut)
        ve = t["ok"][I, jc] & vis & ~jan
        q = torch.where(ve, torch.log((t["q"][I, jc] + .5) / (bs + .5)).clamp(-4, 4), 0.)
        d = torch.where(dentro & ~(fr & (j >= b[:, None])), t["d"][I, jc], 0.)
        ja = j - 52
        oa, jac = ja >= 0, ja.clamp(0, T - 1)
        g = lambda m, k, c: torch.where(c, m[I, k], 0.)
        u = torch.ones_like(q)
        X = torch.stack([q, ve.float(), d, -torch.log(1 - d), (d >= .03).float(), torch.where(fr, g(t["icat_f"], jc, vis), g(t["icat"], jc, vis)),
                         torch.where(fr, g(t["itot_f"], jc, vis), g(t["itot"], jc, vis)), vis.float(),
                         torch.where(oa, torch.log(t["saz"][I, jac] + .1), 0.), g(t["icat"], jac, oa), g(t["itot"], jac, oa), oa.float(), jan.float(), u * fr, u * torch.log1p(bs) / 5], -1)
        return X, jan & dentro & t["ok"][I, jc], t["q"][I, jc] / bs


def em_tensores(x, disp="cuda"):
    import torch
    tipo = {"f": torch.float32, "b": torch.bool}
    return [torch.tensor(np.asarray(v), device=disp, dtype=tipo.get(np.asarray(v).dtype.kind, torch.long)) for v in x]


def treinar(fontes, epocas: int, semente: int, disp="cuda", **forma):
    """fontes: [(painel, séries usadas)]; a primeira é a principal e a segunda entra em um de cada cinco lotes."""
    import torch
    from torch import nn
    torch.manual_seed(semente)
    torch.backends.cuda.matmul.allow_tf32 = True
    rng, m = np.random.default_rng(semente), criar_rede(**forma).to(disp)
    placas = [NaPlaca(p, disp) for p, _ in fontes]
    op, plano, LOTE, r = torch.optim.AdamW(m.parameters(), 1e-3, weight_decay=.02), None, 1024, 1.3
    m.train()
    for ep in range(epocas):
        xs = [em_tensores(amostra(p, usa, rng), disp) for p, usa in fontes]
        n = len(xs[0][0]) // LOTE
        ordem = [torch.randperm(n * LOTE, device=disp)] + [torch.randint(len(x[0]), (n // 4 * LOTE,), device=disp) for x in xs[1:]]
        lotes = [(0, c) for c in range(n)] + [(k, c) for k in range(1, len(xs)) for c in range(n // 4)]
        if plano is None:
            passos = int(len(lotes) * epocas * 1.02) + 1
            plano = torch.optim.lr_scheduler.OneCycleLR(op, 1.5e-3, passos, pct_start=.1)
        rng.shuffle(lotes)
        for k, c in lotes:
            x, g = xs[k], ordem[k][c * LOTE:(c + 1) * LOTE]
            X, vale, y = placas[k].lote(*[v[g] for v in x])
            with torch.autocast(disp, torch.bfloat16):
                f = m(X)
            f, y = f.float(), y.clamp(max=15)
            peso = vale * x[3][g].clamp(max=2000)[:, None] ** (.75 if k == 0 else .5)
            perda = -y * f ** (1 - r) / (1 - r) + f ** (2 - r) / (2 - r) + .5 * (f - y).abs()      # Tweedie mais erro absoluto
            perda = (perda * peso).sum() / peso.sum()
            op.zero_grad()
            perda.backward()
            nn.utils.clip_grad_norm_(m.parameters(), 1.)
            op.step()
            if plano.last_epoch < passos - 1:
                plano.step()
    return m.eval()


def prever(m, p: Painel, i, a, b, frente: bool, disp="cuda", zerar=False, placa=None):
    """Venda prevista na soma da janela e por semana. zerar=True retira o desconto da janela."""
    import torch
    fr = np.full(len(i), frente)
    base, _ = nivel_base(p, i, a, b, fr)
    placa = placa or NaPlaca(p, disp)
    saida = np.full((len(i), JANELA_MAX), np.nan, np.float32)
    ok = np.nonzero(~np.isnan(base))[0]
    with torch.no_grad(), torch.autocast(disp, torch.bfloat16):
        for c in range(0, len(ok), 4096):
            k = ok[c:c + 4096]
            X, _, _ = placa.lote(*em_tensores((i[k], a[k], b[k], base[k], fr[k]), disp))
            if zerar:
                jan = X[..., 12] > 0
                for canal in (2, 3, 4):
                    X[..., canal] = X[..., canal].masked_fill(jan, 0.)
            saida[k] = m(X).float().cpu().numpy()[:, ANTES:ANTES + JANELA_MAX] * base[k, None]
    dentro = np.arange(JANELA_MAX)[None] < (b - a)[:, None]
    return np.where(dentro, saida, 0).sum(1), saida
