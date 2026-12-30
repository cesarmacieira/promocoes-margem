"""Funções usadas por mais de uma página."""
import json
from pathlib import Path

import numpy as np
import streamlit as st

from promo import analise as A
from promo.entrada import CAMPOS, ErroArquivo, Historico, ler, sugerir
from promo.modelo import Estimador

RAIZ = Path(__file__).parent
EXEMPLO = RAIZ / "dados_app" / "exemplo_vendas.csv"


def n(v, casas=0) -> str:
    return "–" if v is None or not np.isfinite(v) else f"{v:,.{casas}f}".replace(",", " ").replace(".", ",").replace(" ", ".").replace("-", "−")


def rs(v, casas=0) -> str:
    return "–" if v is None or not np.isfinite(v) else ("−" if round(v, casas) < 0 else "") + "R$ " + n(abs(v), casas)


def pc(v, casas=0) -> str:
    return "–" if v is None or not np.isfinite(v) else n(100 * v, casas) + "%"


@st.cache_data
def relatorio(nome: str) -> dict:
    return json.loads((RAIZ / "relatorios" / f"{nome}.json").read_text(encoding="utf-8"))


@st.cache_resource(show_spinner=False)
def modelo() -> Estimador:
    return Estimador(RAIZ / "modelos", relatorio("calibracao")["pesos"])


def carregar(nome: str, dados: bytes) -> None:
    """Guarda na visita o arquivo lido; o conteúdo não vai para o disco nem é compartilhado entre visitas."""
    st.session_state["arquivo"] = {"nome": nome, "df": ler(nome, dados)}
    st.session_state.pop("conta", None)


def historico(mapa: dict, margem: float) -> Historico:
    return Historico(st.session_state["arquivo"]["df"], mapa, margem)


def historico_atual():
    """Histórico já analisado na visita ou, sem arquivo, o de exemplo."""
    c = st.session_state.get("conta")
    if c:
        return c["h"], c["nome"], False, c["cal"], c["medido"]
    h, cal, medido = _exemplo()
    return h, "arquivo de exemplo", True, cal, medido


@st.cache_resource(show_spinner="Abrindo o exemplo")
def _exemplo():
    df = ler(EXEMPLO.name, EXEMPLO.read_bytes())
    h = Historico(df, sugerir(df.columns))
    return h, *A.conferir(h, modelo(), relatorio("calibracao"))
