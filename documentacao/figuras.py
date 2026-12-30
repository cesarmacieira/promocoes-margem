"""Figuras do relatório técnico, salvas em documentacao/figuras. A página do aplicativo usa os mesmos arquivos."""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

from documentacao.conteudo import FIGURAS, SECOES, av

ROXO, OCRE, CINZA, TINTA = "#5a3fa0", "#c77700", "#7b8292", "#22252e"
plt.rcParams.update({"font.family": "Arial", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#999999", "axes.grid": True, "axes.grid.axis": "y", "grid.color": "#e6e6e6",
                     "axes.axisbelow": True, "text.color": TINTA, "axes.labelcolor": TINTA, "xtick.color": TINTA, "ytick.color": TINTA, "legend.frameon": False})


def salvar(fig, nome: str) -> None:
    fig.savefig(FIGURAS / nome, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def caixa(ax, x, y, titulo, linhas, cor=CINZA) -> None:
    l, a = 2.7, 1.2
    ax.add_patch(FancyBboxPatch((x, y), l, a, boxstyle="square,pad=0", fc="white", ec=cor, lw=1.4))
    ax.text(x + l / 2, y + a - 0.16, titulo, ha="center", va="top", weight="bold", fontsize=8.5)
    ax.text(x + l / 2, y + a - 0.45, linhas, ha="center", va="top", fontsize=7.8, linespacing=1.3)


def fluxo() -> None:
    fig, ax = plt.subplots(figsize=(6.3, 3.9))
    ax.set(xlim=(0, 9), ylim=(0, 5.6)); ax.axis("off")
    caixa(ax, 0, 4.3, "Duas bases públicas", "vendas com desconto na\nChina e nos EUA")
    caixa(ax, 3.15, 4.3, "Painel semanal", "semanas normais e\npromoções de cada série")
    caixa(ax, 6.3, 4.3, "Treino", "rede neural e árvores,\ncinco grupos de produtos")
    caixa(ax, 6.3, 2.2, "Medição do erro", "semanas escondidas, outras\ncidades, resposta conhecida")
    caixa(ax, 3.15, 2.2, "Histórico do usuário", "arquivo de vendas,\npreço e custo", ROXO)
    caixa(ax, 0, 2.2, "Erro no arquivo", "largura da faixa ajustada\nao varejista", ROXO)
    caixa(ax, 0, 0.1, "Conta da promoção", "venda sem desconto e\ndiferença de margem", ROXO)
    caixa(ax, 3.15, 0.1, "Simulação", "margem para cada\ndesconto", ROXO)
    for a, b in [((2.7, 4.9), (3.15, 4.9)), ((5.85, 4.9), (6.3, 4.9)), ((7.65, 4.3), (7.65, 3.4)), ((6.3, 2.8), (5.85, 2.8)), ((3.15, 2.8), (2.7, 2.8)), ((1.35, 2.2), (1.35, 1.3)), ((2.7, 0.7), (3.15, 0.7))]:
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=10, color="#555555", lw=1.1, shrinkA=1, shrinkB=1))
    salvar(fig, "fluxo.png")


def barras(ax, rotulos, series) -> None:
    for i, (nome, v, cor) in enumerate(series):
        b = ax.bar(np.arange(len(v)) + (i - .5) * .38, v, .36, color=cor, label=nome)
        ax.bar_label(b, [f"{x:.0f}" for x in v], fontsize=8, padding=2)
    ax.set_xticks(range(len(rotulos)), rotulos)
    ax.tick_params(length=0)
    ax.legend(ncols=2, loc="lower center", bbox_to_anchor=(.5, 1.0))


def erros() -> None:
    t, e = av["teste"], av["eua"]
    x = [("Sem desc.,\npor loja", t["sem_desconto"], "janela"), ("Sem desc.,\npor produto", t["sem_desconto"], "produto"), ("Campanha,\npor loja", t["campanha"], "janela"), ("Campanha,\npor produto", t["campanha"], "produto"),
         ("EUA, sem\ndesconto", e["sem_desconto"], "janela"), ("EUA,\ncampanha", e["campanha"], "janela")]
    fig, ax = plt.subplots(figsize=(6.3, 3.2))
    barras(ax, [r for r, _, _ in x], [("Modelo", [100 * z["modelo"][k] for _, z, k in x], ROXO), ("Média de 8 semanas", [100 * z["media8"][k] for _, z, k in x], OCRE)])
    ax.set_ylabel("erro (%)")
    salvar(fig, "erros.png")


def efeito() -> None:
    x = av["efeito"]
    m = [(z["de"] + z["ate"]) / 2 for z in x]
    fig, ax = plt.subplots(figsize=(6.3, 3.2))
    d = np.linspace(0, .24, 100)
    ax.plot(100 * d, 100 * (.3 / (.3 - d) - 1), color=OCRE, lw=2, label="Necessário para empatar (margem de 30%)")
    ax.plot([100 * v for v in m], [100 * z["aumento"] for z in x], "o-", color=ROXO, lw=2, ms=7, mec="white", label="Observado nas promoções do teste")
    for v, z in zip(m, x):
        ax.annotate(f"{100 * z['aumento']:.0f}%", (100 * v, 100 * z["aumento"]), (0, 8), textcoords="offset points", ha="center", fontsize=8)
    ax.set(xlabel="desconto (%)", ylabel="aumento da venda (%)", xlim=(0, 45), ylim=(0, 160))
    ax.legend(ncols=1, loc="lower center", bbox_to_anchor=(.5, 1.0))
    salvar(fig, "efeito.png")


def gerar() -> None:
    FIGURAS.mkdir(exist_ok=True)
    fluxo()
    erros()
    efeito()
    usadas = {b[3] for _, blocos in SECOES for b in blocos if b[0] == "figura"}
    assert usadas == {f.name for f in FIGURAS.glob("*.png")}, "figuras do texto e da pasta não batem"
