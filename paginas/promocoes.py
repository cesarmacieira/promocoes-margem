"""Envio do histórico e conta de cada promoção."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from comum import A, CAMPOS, EXEMPLO, ErroArquivo, carregar, historico, n, pc, modelo, relatorio, rs, sugerir
from estilo import GANHO, NEUTRO, PERDA, SEM, CARIMBO, cupom, grafico, nota, numeros, passo, topo

topo("Sua promoção deu lucro?", "Envie o histórico de vendas. Para cada promoção, a conta mostra quanto você venderia sem o desconto e quanto de margem ganhou ou perdeu.")

c1, c2 = st.columns(2)
with c1.container(border=True, key="papel1", height="stretch"):
    passo(1, "Pegue um arquivo", "Use o seu ou baixe o exemplo, com vendas reais de 24 produtos em dois anos. No exemplo, os preços e os custos em reais são simulados.")
    st.download_button("Baixar o arquivo de exemplo", EXEMPLO.read_bytes(), EXEMPLO.name, "text/csv", icon=":material/download:", width="stretch")
    st.caption("Colunas necessárias: data, produto, quantidade e valor vendido. Preço sem desconto, custo, categoria e loja são opcionais e melhoram a conta.")
with c2.container(border=True, key="papel2", height="stretch"):
    passo(2, "Envie aqui", "CSV ou Excel, por dia, por semana ou por cupom. O ideal é ter um ano ou mais; o mínimo é de 12 semanas.")
    env = st.file_uploader("Histórico de vendas", ["csv", "xlsx", "txt"], label_visibility="collapsed")
    if env is not None and st.session_state.get("enviado") != env.file_id:
        st.session_state["enviado"] = env.file_id
        try:
            with st.spinner("Lendo o arquivo"):
                carregar(env.name, env.getvalue())
        except ErroArquivo as e:
            st.session_state.pop("arquivo", None)
            st.session_state.pop("conta", None)
            st.error(str(e))

arq = st.session_state.get("arquivo")
if arq is None:
    if env is None:
        nota("O que você recebe:", "o total ganho ou perdido com promoções, a lista das que deram prejuízo e a conta aberta de cada uma. O resultado pode ser baixado em planilha.")
    st.stop()

sug = sugerir(arq["df"].columns)
with st.container(border=True, key="papel3"):
    passo(3, f"Confira as colunas de {arq['nome']}", "As colunas foram reconhecidas pelo nome. Ajuste o que estiver errado.")
    cols, mapa = [None, *arq["df"].columns], {}
    campos = list(CAMPOS)
    for bloco in (campos[:4], campos[4:]):
        for col, campo in zip(st.columns(4), bloco):
            rot, obr, _ = CAMPOS[campo]
            mapa[campo] = col.selectbox(rot + ("" if obr else ", opcional"), cols, index=cols.index(sug.get(campo)) if sug.get(campo) in cols else 0,
                                        format_func=lambda c: "Não tenho" if c is None else str(c), key=f"m_{campo}_{arq['nome']}")
    d1, d2 = st.columns(2)
    margem = d1.number_input("Margem usual sem desconto (%), usada quando falta o custo", 1.0, 95.0, 30.0, 1.0, disabled=mapa["custo"] is not None,
                             help="Parte do preço cheio que sobra depois do custo do produto. Com a coluna de custo, este valor não é usado.")
    verba = d2.number_input("Parte do desconto paga pelo fornecedor (%)", 0.0, 100.0, 0.0, 5.0, help="Verba de sell-out. Com 50%, metade do desconto volta para a sua margem.")
    calcular = st.button("Fazer a conta", type="primary", icon=":material/receipt_long:", width="stretch")

if calcular:
    try:
        with st.spinner("Estimando a venda sem desconto de cada promoção"):
            h = historico(mapa, margem / 100)
            cal, medido = A.conferir(h, modelo(), relatorio("calibracao"))
            r, avisos = A.promocoes(h, modelo(), cal)
        st.session_state["conta"] = {"h": h, "r": r, "avisos": avisos, "nome": arq["nome"], "margem": margem, "cal": cal, "medido": medido}
    except ErroArquivo as e:
        st.session_state.pop("conta", None)
        st.error(str(e))
conta = st.session_state.get("conta")
if conta is None:
    st.stop()

h, avisos = conta["h"], conta["avisos"]
if conta["r"].empty:
    st.warning("Não encontrei promoções que dê para avaliar. É preciso ter semanas com preço menor que o normal e pelo menos 3 semanas sem desconto por perto.")
    st.stop()
rigor = conta["cal"]["rigor_ganho"]
r = A.resultado(conta["r"], verba / 100, rigor)
cal, med = conta["cal"]["sem_desconto"], conta["medido"].get("sem_desconto")
p = A.por_produto(r, cal["rho"], rigor)
tot, meia = r.dif.sum(), A.faixa_soma(r.dif, r.meia, cal["rho"])
perd, ganh = r[r.veredito == A.PERDEU], r[r.veredito == A.GANHOU]

st.subheader("O resultado das promoções", anchor=False)
numeros([("Diferença de margem com as promoções", rs(tot), f"entre {rs(tot - meia)} e {rs(tot + meia)}", True),
         ("Promoções que perderam margem", f"{len(perd)} de {len(r)}", f"{rs(perd.dif.sum())} no total"),
         ("Promoções que ganharam margem", f"{len(ganh)} de {len(r)}", f"{rs(ganh.dif.sum())} no total"),
         ("Sem conclusão segura", f"{len(r) - len(perd) - len(ganh)} de {len(r)}", "a incerteza não permite afirmar")])
obs = [f"Faixas de 80%; para dizer que ganhou, a exigência é maior. {'Custo informado no arquivo.' if h.tem_custo else 'Custo calculado pela margem usual de ' + n(conta['margem']) + '%.'}",
       "Preço sem desconto informado no arquivo." if h.tem_cheio else "Preço sem desconto estimado pelo preço usual das semanas vizinhas."]
if avisos["longas"]:
    obs.append(f"{avisos['longas']} promoções com mais de 12 semanas ficaram de fora: viraram o preço normal.")
if avisos["sem_historico"]:
    obs.append(f"{avisos['sem_historico']} ficaram de fora por falta de semanas sem desconto por perto.")
if h.descartadas:
    obs.append(f"{n(h.descartadas)} linhas inválidas foram ignoradas.")
st.caption(" ".join(obs))

if med:
    txt = f"foram escondidos {n(med['casos'])} períodos sem promoção do seu arquivo para testar a estimativa. O erro foi de {pc(med['modelo'], 1)}; repetir a média das 8 semanas anteriores erraria {pc(med['media8'], 1)}. As faixas já usam esse erro."
    if med["modelo"] > .4:
        txt += " É um erro alto: use os resultados somados por produto, e não promoção por promoção."
    nota("Conferência com os seus dados:", txt)
else:
    nota("Sem conferência própria:", "o arquivo tem poucas semanas sem promoção para medir o erro nele. As faixas usam o erro medido no estudo.")

st.subheader("Produtos que mais perderam e mais ganharam", anchor=False)
v = p if len(p) <= 24 else pd.concat([p.head(12), p.tail(12)])
v = v.iloc[::-1]
cor = v.veredito.map({A.PERDEU: PERDA, A.GANHOU: GANHO, A.INCERTO: NEUTRO})
fig = go.Figure()
for nome, c in ((A.PERDEU, PERDA), (A.GANHOU, GANHO), (A.INCERTO, NEUTRO)):
    s = v[v.veredito == nome]
    if len(s):
        fig.add_bar(y=s["produto"], x=s.dif, orientation="h", name=nome, marker_color=c, width=.62, error_x=dict(type="data", array=s.dif_max - s.dif, color="#22252e", thickness=1.2, width=3),
                    customdata=np.stack([s.dif_min.map(rs), s.dif_max.map(rs), s.dif.map(rs), s.promocoes], 1),
                    hovertemplate="%{y}<br>%{customdata[2]} (de %{customdata[0]} a %{customdata[1]})<br>%{customdata[3]} promoções<extra></extra>")
fig.update_yaxes(categoryorder="array", categoryarray=list(v["produto"]), showgrid=False, type="category")
fig.update_xaxes(title="diferença de margem (R$)", zeroline=True, zerolinecolor="#22252e")
with st.container(border=True, key="papel4"):
    grafico(fig, 90 + 27 * len(v), "g_produtos")
st.caption("Cada barra soma as promoções do produto. O traço fino é a faixa de 80%." + (f" São mostrados 24 de {len(p)} produtos; a planilha traz todos." if len(p) > 24 else ""))

st.subheader("A conta de cada promoção", anchor=False)
f1, f2 = st.columns(2)
filtro = f1.selectbox("Mostrar", ["Todas", A.PERDEU, A.GANHOU, A.INCERTO])
prod = f2.selectbox("Produto", ["Todos", *sorted(r["produto"].unique())])
x = r[(filtro == "Todas") | (r.veredito == filtro)]
x = x[(prod == "Todos") | (x["produto"] == prod)].sort_values("dif").reset_index(drop=True)
if x.empty:
    st.info("Nenhuma promoção com esse filtro.")
    st.stop()
varias = h.series.loja.nunique() > 1
tab = pd.DataFrame({"Produto": x["produto"], **({"Loja": x["loja"]} if varias else {}), "Início": x.inicio.dt.date, "Semanas": x.semanas, "Desconto (%)": (100 * x.desconto).round(), "Vendeu": x.q, "Venderia sem desconto": x.q0.round(),
                    "Diferença de margem (R$)": x.dif.round(), "Resultado": x.veredito})
sel = st.dataframe(tab, hide_index=True, width="stretch", height=300, on_select="rerun", selection_mode="single-row", key="tabela",
                   column_config={"Início": st.column_config.DateColumn(format="DD/MM/YYYY"), "Desconto (%)": st.column_config.NumberColumn(format="localized", step=1), "Vendeu": st.column_config.NumberColumn(format="localized", step=1),
                                  "Venderia sem desconto": st.column_config.NumberColumn(format="localized", step=1), "Diferença de margem (R$)": st.column_config.NumberColumn(format="localized", step=1)})
st.caption("Marque uma linha para abrir a conta dela. Sem marcação, aparece a primeira da lista.")
k = sel.selection.rows[0] if sel.selection.rows and sel.selection.rows[0] < len(x) else 0
e = x.iloc[k]
a, b = st.columns([5, 7])
with a.container(key="cupom", height="stretch"):
    linhas = [("Unidades", n(e.q0), n(e.q)), ("Venda", rs(e.receita0), rs(e.receita)), ("Custo", rs(-e.custo0), rs(-e.custo))]
    if verba:
        linhas.append(("Fornecedor", "", rs(e.verba)))
    linhas.append(("Margem", rs(e.margem0), rs(e.margem)))
    cupom(str(e["produto"]), f"{e.inicio:%d/%m/%Y}, {e.semanas} semana{'s' if e.semanas > 1 else ''}, desconto de {pc(e.desconto)}" + (f", loja {e.loja}" if varias else ""), ("", "Sem desconto", "Com desconto"), linhas,
          ("Diferença", rs(e.dif)), f"faixa de {rs(e.dif_min)} a {rs(e.dif_max)}", e.veredito, {A.PERDEU: "p", A.GANHOU: "g"}.get(e.veredito, "i"))
with b.container(border=True, key="papel_g", height="stretch"):
    s, ini, fim = int(e.i), max(int(e.a) - 13, 0), min(int(e.b) + 13, len(h.semanas))
    sem = h.semanas[ini:fim]
    m0, _ = modelo().normal(h.painel, [s], [int(e.a)], [int(e.b)])
    g = go.Figure()
    g.add_vrect(x0=h.semanas[int(e.a)] - pd.Timedelta(days=3.5), x1=h.semanas[int(e.b) - 1] + pd.Timedelta(days=3.5), fillcolor="#eae5f5", line_width=0, layer="below")
    g.add_scatter(x=sem, y=h.q[s, ini:fim], mode="lines+markers", name="Vendeu", line=dict(color=CARIMBO, width=2), marker=dict(size=6), hovertemplate="%{x|%d/%m/%Y}: %{y:,.0f}<extra>Vendeu</extra>")
    g.add_scatter(x=h.semanas[int(e.a):int(e.b)], y=m0[0, :int(e.b - e.a)], mode="lines+markers", name="Venderia sem o desconto", line=dict(color=SEM, width=2, dash="dot"), marker=dict(size=9, symbol="diamond", line=dict(color="#fff", width=1)),
                  hovertemplate="%{x|%d/%m/%Y}: %{y:,.0f}<extra>Sem o desconto</extra>")
    g.update_yaxes(title="unidades por semana", rangemode="tozero")
    g.update_xaxes(tickformat="%m/%Y", showgrid=False)
    g.update_layout(hovermode="x unified")
    grafico(g, 370, "g_semana")
    st.caption("Área roxa: semanas da promoção. As outras semanas com desconto do período também aparecem na linha de vendas.")

saida = r.sort_values("dif")[["produto", "loja", "categoria", "inicio", "semanas", "desconto", "q", "q0", "receita", "custo", "verba", "margem", "margem0", "dif", "dif_min", "dif_max", "veredito"]].copy()
saida["inicio"] = saida.inicio.dt.strftime("%d/%m/%Y")
saida["desconto"] *= 100
saida.columns = ["Produto", "Loja", "Categoria", "Início", "Semanas", "Desconto (%)", "Vendeu", "Venderia sem desconto", "Venda (R$)", "Custo (R$)", "Verba do fornecedor (R$)", "Margem com desconto (R$)", "Margem sem desconto (R$)",
                 "Diferença (R$)", "Diferença mínima (R$)", "Diferença máxima (R$)", "Resultado"]
st.download_button("Baixar a conta de todas as promoções", saida.round(2).to_csv(sep=";", decimal=",", index=False).encode("utf-8-sig"), "conta_das_promocoes.csv", "text/csv", icon=":material/download:", width="stretch")
