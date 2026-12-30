"""Explicação sem termos técnicos."""
import streamlit as st

from comum import n, pc, relatorio
from estilo import cupom, etapas, nota, topo

d, av = relatorio("dados"), relatorio("avaliacao")
topo("Como funciona", "Do arquivo de vendas ao veredito de cada promoção, em seis passos.")
a, b = st.columns([7, 5])
with a.container(border=True, key="papel1", height="stretch"):
    etapas([("Junta as vendas por semana", "O arquivo pode vir por dia, por semana ou por cupom. Tudo vira uma linha de vendas por produto e semana."),
            ("Encontra as promoções", "Semanas seguidas com preço pelo menos 3% abaixo do normal formam uma promoção. Sem a coluna de preço cheio, o aplicativo usa o preço usual das semanas vizinhas."),
            ("Estima a venda sem o desconto", "O modelo olha as semanas sem promoção de antes e de depois, o mesmo período do ano anterior e o movimento dos outros produtos. A venda da promoção fica escondida."),
            ("Faz a conta da margem", "Compara o que sobrou com a promoção e o que sobraria sem ela. A verba do fornecedor entra a favor."),
            ("Mostra a incerteza", "Toda estimativa vem com uma faixa de 80%. Se ela passa pelo zero, o veredito é que não dá para afirmar. Para dizer que ganhou, a exigência é maior."),
            ("Simula a próxima campanha", "Só com o passado, o modelo prevê a venda para cada desconto, calcula a margem e mostra até onde o desconto se paga.")])
with b.container(key="cupom", height="stretch"):
    cupom("EXEMPLO DE CONTA", "preço de R$ 10, custo de R$ 7, 20% de desconto", ("", "Sem desconto", "Com desconto"),
          [("Unidades", "100", "180"), ("Venda", "R$ 1.000", "R$ 1.440"), ("Custo", "−R$ 700", "−R$ 1.260"), ("Margem", "R$ 300", "R$ 180")], ("Diferença", "−R$ 120"),
          "vendeu 80% a mais e ganhou menos", "Perdeu margem", "p")
    cupom("A MESMA PROMOÇÃO, COM VERBA", "o fornecedor paga metade do desconto", ("", "Sem desconto", "Com desconto"),
          [("Unidades", "100", "180"), ("Venda", "R$ 1.000", "R$ 1.440"), ("Custo", "−R$ 700", "−R$ 1.260"), ("Fornecedor", "", "R$ 180"), ("Margem", "R$ 300", "R$ 360")], ("Diferença", "R$ 60"),
          "R$ 1 de verba por unidade vendida", "Ganhou margem", "g")
st.subheader("Perguntas comuns", anchor=False)
for q, r in (("De onde o modelo aprendeu?", f"De {n(d['linhas_diarias'] / 1e6, 1)} milhões de registros diários de um varejista de alimentos frescos, com {n(d['produtos'])} produtos, {n(d['lojas'])} lojas e {n(d['promocoes'])} promoções, de junho de 2023 a julho de 2025, e de um ano de compras em um supermercado dos Estados Unidos. "
              "O modelo trabalha com proporções em relação ao histórico de cada produto, e não com os nomes, para poder ser usado em outro varejista. O erro no seu arquivo é medido e mostrado antes da conta."),
             ("Preciso informar o custo?", "É o ideal. Sem o custo, a conta usa a margem usual que você digitar, igual para todos os produtos. O veredito muda com esse valor: com margem baixa, quase todo desconto dá prejuízo."),
             ("Por que algumas promoções ficam de fora?", "São precisas pelo menos 3 semanas sem desconto por perto para saber a venda normal. E um desconto com mais de 12 semanas já é o preço praticado, não uma promoção."),
             ("A conta inclui a venda de outros produtos?", "Não. Uma promoção pode tirar venda de um produto parecido ou trazer clientes que compram outras coisas. O aplicativo avalia a margem do próprio produto."),
             ("Meu arquivo fica guardado?", "Não. Ele é lido na memória durante a visita e descartado quando ela termina.")):
    with st.expander(q):
        st.write(r)
nota("Quanto erra:", f"a venda sem desconto é estimada com erro de {pc(av['teste']['sem_desconto']['modelo']['janela'], 1)} por loja e período, e de {pc(av['teste']['sem_desconto']['modelo']['produto'], 1)} somando cada produto. A página Precisão mostra como isso foi medido.")
