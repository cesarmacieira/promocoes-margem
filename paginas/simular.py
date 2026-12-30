"""Simulação de uma campanha antes de ela começar."""
import numpy as np
import plotly.graph_objects as go
import streamlit as st

from comum import A, historico_atual, n, pc, modelo, rs
from estilo import CARIMBO, cupom, grafico, nota, topo

topo("Simule o desconto antes da campanha", "Escolha o produto e o desconto. A simulação prevê a venda com e sem a promoção, a margem de cada caso e o maior desconto que ainda se paga.")
h, nome, ex, cal, med = historico_atual()
if ex:
    nota("Mostrando o arquivo de exemplo.", "Os preços e os custos em reais são simulados. Para usar os seus dados, envie o histórico na página Minhas promoções.")
else:
    st.caption(f"Dados de {nome}. A campanha começa na semana seguinte ao fim do histórico, {h.semanas[-1]:%d/%m/%Y}.")

if med.get("campanha"):
    m = med["campanha"]
    st.caption(f"Conferência neste arquivo: em {n(m['casos'])} promoções passadas, previstas só com o que se sabia antes, o erro foi de {pc(m['modelo'], 1)}. Repetir a média das 8 semanas anteriores erraria {pc(m['media8'], 1)}.")
T = h.painel.q.shape[1]
ok = (h.painel.ajust.pos[:, T] >= A.MIN_VIZ) & (T - 1 - h.painel.ajust.ultima(np.arange(len(h.series)), np.full(len(h.series), T)) <= 13)
disp = sorted(h.series["produto"][ok].unique())
if not disp:
    st.warning("Nenhum produto tem semanas sem desconto nos últimos três meses do arquivo. Sem elas, não há como estimar a venda normal.")
    st.stop()
with st.container(border=True, key="papel1"):
    c = st.columns(4)
    prod = c[0].selectbox("Produto", disp)
    ser = np.nonzero((h.series["produto"] == prod).to_numpy() & ok)[0]
    cheio0, custo0 = float(np.mean(h.cheio[ser, -1])), float(np.mean(h.custo[ser, -1]))
    desc = c[1].number_input("Desconto (%)", 1, 60, 20, 1)
    sems = c[2].number_input("Duração (semanas)", 1, 8, 2, 1)
    verba = c[3].number_input("Parte paga pelo fornecedor (%)", 0, 100, 0, 5)
    c = st.columns(4)
    cheio = c[0].number_input("Preço sem desconto (R$)", .01, 1e6, round(cheio0, 2), .1, key=f"pc_{prod}")
    custo = c[1].number_input("Custo por unidade (R$)", .0, 1e6, round(custo0, 2), .1, key=f"cu_{prod}")
    fixo = c[2].number_input("Gasto com a campanha (R$)", 0.0, 1e7, 0.0, 50.0, help="Encarte, mídia, ponta de gôndola e outros gastos que só existem com a promoção.")
    c[3].text_input("Margem por unidade com o desconto", rs(cheio * (1 - desc / 100) - custo + verba / 100 * cheio * desc / 100, 2), disabled=True)

grade = np.unique(np.r_[0, np.arange(2, 62, 2), desc]) / 100
s = A.simular(h, modelo(), cal, ser, int(sems), grade)
if s.empty:
    st.warning("Este produto não tem semanas sem desconto suficientes para a simulação.")
    st.stop()
s["receita_cheia"], s["custo"] = s.q * cheio, s.q * custo
s = A.resultado_campanha(s, verba / 100, fixo)
e, z = s[np.isclose(s.desconto, desc / 100)].iloc[0], s.iloc[0]
d0, d1 = e.dif - e.meia_dif, e.dif + e.meia_dif
ver, tipo = (A.PERDEU, "p") if d1 < 0 else (A.GANHOU, "g") if e.dif > cal["rigor_ganho"] * e.meia_dif else (A.INCERTO, "i")
rot = {A.PERDEU: "Deve perder margem", A.GANHOU: "Deve ganhar margem", A.INCERTO: "Pode ganhar ou perder"}[ver]

a, b = st.columns([5, 7])
with a.container(key="cupom", height="stretch"):
    linhas = [("Unidades", n(z.q), n(e.q)), ("Venda", rs(z.receita), rs(e.receita)), ("Custo", rs(-z.custo), rs(-e.custo))]
    if verba:
        linhas.append(("Fornecedor", "", rs(verba / 100 * e.receita_cheia * e.desconto)))
    if fixo:
        linhas.append(("Campanha", "", rs(-fixo)))
    linhas.append(("Margem", rs(z.margem), rs(e.margem)))
    cupom(str(prod), f"{sems} semana{'s' if sems > 1 else ''}, desconto de {desc}%", ("", "Sem desconto", "Com desconto"), linhas, ("Diferença", rs(e.dif)), f"faixa de {rs(d0)} a {rs(d1)}", rot, tipo)
with b.container(border=True, key="papel2", height="stretch"):
    g = go.Figure()
    x = 100 * s.desconto
    g.add_scatter(x=np.r_[x, x[::-1]], y=np.r_[s.dif + s.meia_dif, (s.dif - s.meia_dif)[::-1]], fill="toself", fillcolor="rgba(90,63,160,.14)", line_width=0, name="Faixa de 80%", hoverinfo="skip")
    g.add_scatter(x=x, y=s.dif, mode="lines", line=dict(color=CARIMBO, width=2), name="Diferença de margem", customdata=np.stack([s.dif.map(rs), s.q.map(n)], 1), hovertemplate="Desconto de %{x:.0f}%<br>%{customdata[0]}<br>%{customdata[1]} unidades<extra></extra>")
    g.add_scatter(x=[desc], y=[e.dif], mode="markers", marker=dict(size=13, color=CARIMBO, line=dict(color="#fff", width=2)), name="Desconto escolhido", hoverinfo="skip")
    g.add_hline(y=0, line_color="#22252e", line_width=1)
    g.update_xaxes(title="desconto (%)")
    g.update_yaxes(title="diferença de margem (R$)")
    grafico(g, 370, "g_sim")

pos = s[(s.desconto > 0) & (s.dif > 0)]
melhor = s.iloc[s.dif.iloc[1:].argmax() + 1]
if len(pos):
    seg = s[(s.desconto > 0) & (s.dif > cal["rigor_ganho"] * s.meia_dif)]
    txt = f"a maior margem aparece com {pc(melhor.desconto)} de desconto ({rs(melhor.dif)} a mais). O maior desconto que ainda se paga na estimativa central é de {pc(pos.desconto.max())}. "
    txt += f"Até {pc(seg.desconto.max())}, o ganho se mantém mesmo com folga para o erro." if len(seg) else "Mas nenhum desconto ganha margem com segurança, porque o ganho é menor que o erro da previsão."
else:
    txt = "nenhum desconto de 2% a 60% aumenta a margem deste produto nesta simulação. A promoção só se justifica por outro motivo, como atrair clientes ou baixar estoque."
nota("Leitura:", txt)
if np.isfinite(e.unidades_empate):
    st.caption(f"Para empatar com a margem sem promoção, a campanha precisa vender {n(e.unidades_empate)} unidades; a previsão é de {n(e.q)}. A simulação considera só este produto: vendas a mais ou a menos de outros itens não entram.")
else:
    st.caption("Com esse desconto, cada unidade sai abaixo do custo: nenhuma quantidade vendida cobre a diferença. A simulação considera só este produto.")
