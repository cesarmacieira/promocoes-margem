"""Quanto a estimativa erra, medido em produtos que o modelo não viu."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from comum import RAIZ, n, pc, relatorio
from estilo import CARIMBO, NEUTRO, SEM, grafico, nota, numeros, topo

av, cal = relatorio("avaliacao"), relatorio("calibracao")
sd, ca, v, c, eua = av["teste"]["sem_desconto"], av["teste"]["campanha"], av["veredito"], av["cidades"], av["eua"]
topo("Quanto dá para confiar", "O erro foi medido em produtos que ficaram fora do treino. Na base principal, as vendas são de janeiro a julho de 2025, depois do período de treino.")
numeros([("Erro da venda sem desconto, por loja e período", pc(sd["modelo"]["janela"], 1), f"a média das 8 semanas anteriores erra {pc(sd['media8']['janela'], 1)}", True),
         ("O mesmo erro, somando cada produto", pc(sd["modelo"]["produto"], 1), "erros para cima e para baixo se compensam"),
         ("Erro da previsão de campanha, por loja", pc(ca["modelo"]["janela"], 1), f"a média das 8 semanas anteriores erra {pc(ca['media8']['janela'], 1)}"),
         ("Vereditos de prejuízo que estavam certos", pc(v["0.30"]["perda_certa"], 0), f"com margem de 30%; nos vereditos de ganho, {pc(v['0.30']['ganho_certo'], 0)}")])

st.subheader("Como conferir algo que não aconteceu", anchor=False)
st.markdown(f"""Ninguém observa quanto uma loja venderia sem a promoção que ela fez. Por isso, a estimativa foi conferida de três formas:

1. **Semanas escondidas.** Em {n(sd['casos'])} períodos sem desconto, a venda foi escondida do modelo e depois comparada com a estimativa. É daí que vem o erro de {pc(sd['modelo']['janela'], 1)}.
2. **Cidades sem desconto.** Em {n(c['rea']['casos'])} promoções, o mesmo produto estava sem desconto em lojas de outras cidades nas mesmas semanas. A evolução dessas lojas dá uma segunda estimativa, que não usa o modelo. Com desconto de 5% ou mais, as duas diferem em até {pc(max(abs(z['total']) for z in c['rea']['por_desconto'] if z['de'] >= .05))} no total. Com desconto de 3% a 5%, o modelo ficou {pc(-c['rea']['por_desconto'][0]['total'])} abaixo, uma diferença puxada por poucos produtos.
3. **Resposta conhecida.** Promoções com efeito sabido foram aplicadas às semanas escondidas, para contar quantas vezes o veredito acerta.""")

st.subheader("O erro muda com o volume de vendas", anchor=False)
qual = st.segmented_control("Medida", ["Venda sem desconto", "Previsão de campanha"], default="Venda sem desconto", label_visibility="collapsed") or "Venda sem desconto"
x = (sd if qual == "Venda sem desconto" else ca)["volume"]
rot = [f"até {n(k['ate'])}" if k["de"] == 0 else f"{n(k['de'])} a {n(k['ate'])}" if k["ate"] else f"mais de {n(k['de'])}" for k in x]
f = go.Figure()
for nome, k, cor in (("Modelo", "modelo", CARIMBO), ("Média das 8 semanas anteriores", "media8", SEM)):
    f.add_bar(x=rot, y=[100 * z[k] for z in x], name=nome, marker_color=cor, text=[pc(z[k]) for z in x], textposition="outside", customdata=[n(z["casos"]) for z in x], hovertemplate="%{x} unidades<br>erro de %{y:.1f}%<br>%{customdata} casos<extra>" + nome + "</extra>")
f.update_layout(bargap=.35, bargroupgap=.06)
f.update_xaxes(title="unidades previstas por semana, em cada loja", type="category", showgrid=False)
f.update_yaxes(title="erro (%)")
with st.container(border=True, key="papel1"):
    grafico(f, 360, "g_vol")

st.subheader("Estimado e observado", anchor=False)
z = np.load(RAIZ / "dados_app" / "amostra_teste.npz")
g = go.Figure()
lim = float(np.quantile(z["q"], .99))
g.add_scattergl(x=z["q"], y=z["f"], mode="markers", marker=dict(size=5, color=CARIMBO, opacity=.35), name="Período escondido", hovertemplate="observado %{x:,.0f}<br>estimado %{y:,.0f}<extra></extra>")
g.add_scatter(x=[0, lim], y=[0, lim], mode="lines", line=dict(color="#22252e", width=1.500), name="Acerto exato", hoverinfo="skip")
g.update_xaxes(title="unidades vendidas de fato", range=[0, lim])
g.update_yaxes(title="unidades estimadas", range=[0, lim])
with st.container(border=True, key="papel2"):
    grafico(g, 420, "g_disp")
st.caption(f"Amostra de {n(len(z['q']))} períodos sem desconto. A faixa mostrada no aplicativo promete conter 80% dos casos; no teste, conteve {pc(sd['cobertura']['janela'], 0)} por loja e período.")

st.subheader("Acerto do veredito", anchor=False)
st.table(pd.DataFrame([{"Margem sem desconto": pc(float(k)), "Perdiam margem de fato": pc(z["perde_de_fato"]), "Com conclusão": pc(z["conclusivas"]), "“Perdeu” estava certo": pc(z["perda_certa"]), "“Ganhou” estava certo": pc(z["ganho_certo"]), "Ganhos reais sem conclusão": pc(z["ganho_sem_conclusao"])} for k, z in v.items()]).set_index("Margem sem desconto"))
st.caption("A maioria dos descontos perde margem. Por isso, dizer que uma promoção ganhou exige mais certeza, e muitos ganhos reais, em geral pequenos, ficam como “não dá para afirmar”.")

st.subheader("E em outro varejista?", anchor=False)
st.markdown(f"""A segunda base é de um supermercado dos Estados Unidos, com centenas de categorias e cerca de {n(relatorio('dados')['eua']['venda_media_semana'])} unidades por semana em cada produto. Com tão poucas unidades, o acaso pesa mais e o erro cresce.""")
st.table(pd.DataFrame([{"Estimativa": r, "Erro do modelo": pc(eua[k]["modelo"]["janela"], 1), "Média das 8 semanas anteriores": pc(eua[k]["media8"]["janela"], 1), "Casos dentro da faixa": pc(eua[k]["cobertura_ajustada"])}
                       for r, k in (("Venda sem desconto", "sem_desconto"), ("Previsão de campanha", "campanha"))]).set_index("Estimativa"))
st.caption("Os casos dentro da faixa já consideram o ajuste feito com o histórico do próprio varejista. Dois quintos dos produtos serviram para escolhas do estudo e não entram nesta medição.")
nota("O que isso significa para o seu arquivo:", "o erro muda de um varejista para outro. Por isso, o aplicativo esconde períodos do seu próprio histórico, mede o erro neles, mostra o número antes da conta e ajusta as faixas. A venda tirada de outros produtos e a compra adiantada não são medidas.")
