"""App do piloto: quanto cada promoção rendeu e simulação de campanha.

Rodar:  streamlit run app.py
"""
import streamlit as st

from estilo import CSS, MARCA, SIMBOLO, rodape

st.set_page_config(page_title="Conta da promoção", page_icon=SIMBOLO, layout="wide")
st.html(CSS)
st.logo(MARCA, size="large")
paginas = [
    st.Page("paginas/promocoes.py", title="Minhas promoções", default=True),
    st.Page("paginas/simular.py", title="Simular campanha"),
    st.Page("paginas/resultados.py", title="Precisão"),
    st.Page("paginas/como_funciona.py", title="Como funciona"),
    st.Page("paginas/documentacao.py", title="Documentação"),
]
st.navigation(paginas, position="top").run()
rodape()
