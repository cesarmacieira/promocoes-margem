"""Documentação técnica por seção, com o relatório completo para baixar."""
import re

import pandas as pd
import streamlit as st

from comum import RAIZ
from documentacao.conteudo import APENDICES, FIGURAS, NUMERO, PALAVRAS, REFERENCIAS, RESUMO, SECOES, texto
from estilo import topo

topo("Documentação técnica", "Todo o caminho do trabalho: problema, dados, preparação, método, validação, resultados, limitações, reprodução e referências.")

c1, c2 = st.columns(2)
for col, ext, nome, tipo in ((c1, "pdf", "Baixar relatório em PDF", "application/pdf"),
                             (c2, "docx", "Baixar relatório em Word", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")):
    arq = RAIZ / "documentacao" / f"relatorio_tecnico.{ext}"
    if arq.exists():
        col.download_button(nome, arq.read_bytes(), f"relatorio_tecnico_conta_promocao.{ext}", tipo, icon=":material/download:", width="stretch", key=ext)


def mostrar(blocos: list, num: str) -> None:
    sub, eq = 0, None
    for b in blocos:
        if b[0] == "sub":
            sub += 1
            st.markdown(f"#### {num}.{sub} {b[1]}")
        elif b[0] == "p":
            st.markdown(texto(b[1]).replace("$", "\\$"))
        elif b[0] == "lista":
            fim = len(b[1]) - 1
            st.markdown("\n".join(f"- {chr(97 + i)}) {texto(t)}{'.' if i == fim else ';'}" for i, t in enumerate(b[1])))
        elif b[0] in ("tabela", "quadro"):
            tipo = b[0].capitalize()
            st.markdown(f"**{tipo} {NUMERO[tipo[0] + ':' + b[1]]} – {b[2]}**")
            st.table(pd.DataFrame(b[4], columns=b[3]).set_index(b[3][0]))
            st.caption(f"Fonte: {b[5]}")
        elif b[0] == "figura":
            st.markdown(f"**Figura {NUMERO['F:' + b[1]]} – {b[2]}**")
            st.image(str(FIGURAS / b[3]), width=800)
            st.caption(f"Fonte: {b[4]}")
        elif b[0] == "eq":
            st.latex(b[2].replace("{,}", "{,}") + rf"\qquad ({NUMERO['E:' + b[1]]})")
        elif b[0] == "codigo":
            st.code(b[1], language="powershell")


nomes = ["Resumo", *(f"{i} {t}" for i, (t, _) in enumerate(SECOES, 1)), "Referências", *(f"Apêndice {chr(65 + i)}: {t}" for i, (t, _) in enumerate(APENDICES))]


def ir(para: int) -> None:
    st.session_state["secao"], st.session_state["subir"] = nomes[para], True


indice, leitura = st.columns([1, 3], gap="medium")
with indice.container(border=True, key="indice", height="stretch"):
    secao = st.radio("Seções", nomes, key="secao")
i = nomes.index(secao)
with leitura:
    with st.container(border=True, key="leitura", height="stretch"):
        st.subheader(secao)
        if i == 0:
            st.write(RESUMO)
            st.write(f"**Palavras-chave:** {PALAVRAS}")
        elif i <= len(SECOES):
            mostrar(SECOES[i - 1][1], str(i))
        elif secao == "Referências":
            for r in REFERENCIAS:
                st.markdown(re.sub(r"(?<!\()(https?://\S+?)(?=\.?(\s|$))", r"<\1>", r))
        else:
            k = i - len(SECOES) - 2
            mostrar(APENDICES[k][1], chr(65 + k))
a, b = st.columns(2)
if i > 0:
    a.button(f"Anterior: {nomes[i - 1]}", on_click=ir, args=(i - 1,), width="stretch", icon=":material/arrow_back:")
if i < len(nomes) - 1:
    b.button(f"Próxima: {nomes[i + 1]}", on_click=ir, args=(i + 1,), width="stretch", icon=":material/arrow_forward:")
if st.session_state.pop("subir", False):
    # os botões ficam no fim do texto: a nova seção precisa abrir pelo começo
    st.html(f'<script>/* {i} */ document.querySelector(".st-key-leitura")?.scrollIntoView({{block: "start"}})</script>', unsafe_allow_javascript=True)
