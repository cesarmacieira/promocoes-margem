"""Texto único do estudo: alimenta a página do aplicativo, o relatório em Word e PDF e o README."""
from __future__ import annotations

import json
import re
from pathlib import Path

RAIZ = Path(__file__).parents[1]
FIGURAS = Path(__file__).parent / "figuras"
TITULO = "Resultado de promoções no varejo: estimativa da venda sem desconto, conta da margem e simulação de campanhas"
AUTOR, ANO = "César Macieira", "2026"
APP = "https://promocoes-margem.streamlit.app"
REPO = "https://github.com/cesarmacieira/promocoes-margem"
OBJETIVO = "Relatório técnico do piloto que estima quanto cada promoção rendeu e simula descontos, com o método, os dados, a validação e os resultados."


def _ler(nome: str) -> dict:
    return json.loads((RAIZ / "relatorios" / f"{nome}.json").read_text(encoding="utf-8"))


def n(v: float, casas: int = 0) -> str:
    return f"{v:,.{casas}f}".replace(",", " ").replace(".", ",").replace(" ", ".").replace("-", "−")


def pc(v: float, casas: int = 1) -> str:
    return n(100 * v, casas)


av, cal, dados, antes = _ler("avaliacao"), _ler("calibracao"), _ler("dados"), _ler("outro_varejista")
sd, ca, eua, cid, ver = av["teste"]["sem_desconto"], av["teste"]["campanha"], av["eua"], av["cidades"], av["veredito"]
usd, uca, deua = eua["sem_desconto"], eua["campanha"], dados["eua"]
faixa = lambda x, casas=1: f"{pc(x[0], casas)}% a {pc(x[1], casas)}%"
PROPRIA = "elaboração própria."
FRN = "elaboração própria, com dados de Dingdong (2026)."
DUAS = "elaboração própria, com dados de Dingdong (2026) e de Boehmke e Mortimer (2025)."

RESUMO = (
    "Uma promoção pode vender mais e, ainda assim, reduzir o lucro. Para saber, é preciso comparar o que foi vendido com o que seria vendido sem o desconto, um valor que ninguém observa. Este trabalho apresenta um piloto que estima esse valor, faz a conta da margem de cada promoção e simula descontos antes da campanha. "
    f"Foram usados {n(dados['linhas_diarias'] / 1e6, 1)} milhões de registros diários de um varejista de alimentos frescos, com {n(dados['promocoes'])} promoções de 2023 a 2025, e um ano de compras de um supermercado dos Estados Unidos. A estimativa combina uma rede neural e árvores de decisão. "
    f"Em {n(sd['casos'])} períodos sem desconto, escondidos do modelo e de produtos fora do treino, o erro foi de {pc(sd['modelo']['janela'])}% por loja e período, contra {pc(sd['media8']['janela'])}% da média das oito semanas anteriores, e de {pc(sd['modelo']['produto'])}% na soma de cada produto. "
    f"Na previsão de campanhas, feita só com o passado, o erro foi de {pc(ca['modelo']['janela'])}%, contra {pc(ca['media8']['janela'])}%. Em varejistas com vendas pequenas por produto o erro é maior, e o aplicativo mede o erro no próprio arquivo do usuário para ajustar a faixa de incerteza. "
    "Nenhuma das bases traz o custo dos produtos: a margem é calculada com o custo que o usuário informa. O resultado está em um aplicativo aberto, em que se envia o histórico de vendas e se recebe a conta de cada promoção.")
PALAVRAS = "promoções; varejo; margem de contribuição; previsão de demanda; redes neurais."


def linha_erro(nome: str, z: dict, k: str = "janela") -> list[str]:
    return [nome, *(pc(z[m][k]) for m in ("modelo", "rede", "arvores", "media8"))]


def por_volume(x: list) -> list:
    return [[f"Até {n(k['ate'])}" if k["de"] == 0 else f"De {n(k['de'])} a {n(k['ate'])}" if k["ate"] else f"Mais de {n(k['de'])}", n(k["casos"]), pc(k["modelo"]), pc(k["media8"])] for k in x]


SECOES = [
("Introdução", [
    ("p", "Dar desconto é uma das decisões mais frequentes do varejo e uma das menos conferidas. A venda sobe, e a promoção parece ter dado certo. Mas cada unidade vendida com desconto deixa menos margem, inclusive as que seriam vendidas pelo preço cheio. Se o aumento da venda não compensa essa perda, a promoção dá prejuízo."),
    ("p", "O problema é conhecido. Ailawadi *et al*. (2006) analisaram todas as promoções de um ano de uma grande rede de farmácias dos Estados Unidos e concluíram que, na média, elas reduziam o lucro do varejista, porque a margem com desconto era bem menor que a normal. Van Heerde, Leeflang e Wittink (2004) mostraram que boa parte do aumento de venda vem de outros produtos ou de compras adiantadas."),
    ("p", "A dificuldade está em saber quanto seria vendido sem o desconto. Esse valor nunca é observado. O costume é usar a média das semanas anteriores, que ignora a época do ano, a tendência e o movimento da loja. Este trabalho estima esse valor com um modelo, mede o erro da estimativa e mostra a incerteza de cada resultado."),
    ("sub", "Objetivos"),
    ("p", "O objetivo geral é ajudar o varejista a decidir quais promoções repetir, mudar ou abandonar. Os objetivos específicos são:"),
    ("lista", ["estimar quanto cada promoção venderia sem o desconto, com uma faixa de incerteza", "calcular a diferença de margem de cada promoção", "prever a venda e a margem de uma campanha antes de ela começar, para cada desconto",
               "medir o erro das estimativas em produtos que o modelo não viu e compará-lo com uma regra simples", "reunir tudo em um aplicativo que aceite o histórico de vendas de qualquer varejista"]),
]),
("Dados", [
    ("p", f"A base principal é a FreshRetailNet-LT (Dingdong, 2026), publicada sob a licença CC BY 4.0. Ela traz a venda diária e o desconto de {n(dados['produtos'])} produtos frescos em {n(dados['lojas'])} lojas de {n(dados['cidades'])} cidades da China, de junho de 2023 a julho de 2025. Os produtos, as lojas e as cidades aparecem só como códigos."),
    ("p", f"A segunda base é a Complete Journey (Boehmke; Mortimer, 2025), publicada sob a licença CC0. São {n(deua['transacoes'] / 1e6, 1)} milhão de itens comprados por 2.469 famílias em um supermercado dos Estados Unidos durante um ano. Foram usados os {n(deua['produtos'])} produtos com venda regular, somando as lojas. "
          f"Ela representa uma situação diferente e mais difícil: muitas categorias e poucas unidades por produto, cerca de {n(deua['venda_media_semana'])} por semana."),
    ("p", "As vendas foram somadas por semana. Uma semana com desconto médio de 3% ou mais é de promoção; com menos de 2%, é uma semana normal. Semanas de promoção seguidas formam uma promoção. A {T:base} resume as duas bases."),
    ("tabela", "base", "Conteúdo das duas bases", ["Item", "FreshRetailNet-LT", "Complete Journey"], [["Período", "jun. 2023 a jul. 2025", "2017"], ["Produtos", n(dados["produtos"]), n(deua["produtos"])], ["Séries (produto e loja, ou produto)", n(dados["series"]), n(deua["produtos"])],
        ["Promoções", n(dados["promocoes"]), n(deua["promocoes"])], ["Promoções com até 12 semanas", n(dados["promocoes_ate_12"]), n(deua["promocoes_ate_12"])]], DUAS),
    ("p", f"Na base principal, metade das promoções dura até {n(dados['duracao_mediana'])} semanas, e o desconto médio é de {pc(dados['desconto_medio'])}%. Descontos seguidos por mais de 12 semanas não foram avaliados, porque já são o preço praticado."),
    ("p", "Nenhuma das bases traz o custo dos produtos. Outras bases públicas têm custo, mas a licença delas não permite uso comercial. Por isso, o modelo estima unidades, e a margem depende do custo ou da margem que o usuário informa."),
]),
("Método", [
    ("p", "A {F:fluxo} resume o caminho, do histórico de vendas à conta de cada promoção."),
    ("figura", "fluxo", "Etapas do estudo e do aplicativo", "fluxo.png", PROPRIA),
    ("sub", "Duas perguntas, duas estimativas"),
    ("p", "A primeira pergunta olha para trás: quanto a promoção venderia sem o desconto? Para respondê-la, o modelo vê as semanas de antes e de depois, e a venda da promoção fica escondida. A segunda olha para a frente: quanto uma campanha venderá? Nesse caso, o modelo só vê o passado e o desconto planejado."),
    ("p", "Nos dois casos, tudo é expresso como proporção do nível de venda da própria série, e não por nome de produto ou de loja. É isso que permite usar o modelo em outro varejista. As entradas incluem a venda das semanas vizinhas, o mesmo período do ano anterior, o movimento da categoria e da loja sem contar o próprio produto e a resposta a promoções passadas. O Apêndice A lista as entradas."),
    ("sub", "Rede neural"),
    ("p", "A rede usa camadas de atenção (Vaswani *et al*., 2017) sobre uma janela de 64 semanas, com 15 valores por semana. São cinco camadas, com largura de 160 e oito cabeças de atenção. A mesma rede responde às duas perguntas: o que muda é quais semanas ela pode ver. O treino foi feito em placa de vídeo, com janelas reais de promoção e janelas sem desconto escondidas de propósito."),
    ("p", "O ajuste soma a perda da distribuição de Tweedie (Jørgensen, 1987), adequada a vendas com muitos valores pequenos, e o erro absoluto. Quem vende mais pesa mais. Três redes, treinadas com sorteios diferentes, formam a versão do aplicativo, que roda sem placa de vídeo."),
    ("sub", "Árvores de decisão"),
    ("p", "O segundo modelo é o LightGBM (Ke *et al*., 2017), que soma centenas de árvores pequenas, cada uma corrigindo o erro das anteriores. Na previsão de campanha, ele foi impedido de prever menos venda com mais desconto."),
    ("p", f"A estimativa final é a média ponderada dos dois. O peso foi escolhido na validação, em passos de 0,1, pelo menor erro médio entre as duas bases: a rede pesa {pc(cal['pesos']['sem_desconto'], 0)}% na venda sem desconto e {pc(cal['pesos']['campanha'], 0)}% na campanha."),
    ("sub", "Separação dos dados"),
    ("p", "Os produtos foram divididos em cinco grupos. Cada produto foi medido por um modelo treinado sem ele. Além disso, houve separação no tempo: as escolhas usaram modelos treinados até setembro de 2024 e medidos de outubro a dezembro; o resultado final usa modelos treinados até dezembro de 2024 e medidos de janeiro a julho de 2025."),
    ("p", "A segunda base tem só um ano, o que impede a separação no tempo. Nela, dois grupos de produtos serviram para as escolhas, e os outros três, para a medição. Como o treino inclui outros produtos do mesmo ano, esse resultado pode ser um pouco otimista."),
    ("p", "Um teste automático altera as semanas futuras e confere que a previsão de campanha não muda. Ele encontrou um erro durante o trabalho: o índice da categoria usava semanas posteriores. O índice foi corrigido, e todos os modelos foram treinados de novo."),
    ("sub", "Medida de erro"),
    ("p", "O erro é a soma das diferenças absolutas entre estimado e vendido, dividida pela soma do que foi vendido, como na {E:erro}. A referência é a média das oito semanas anteriores sem desconto, a conta mais comum."),
    ("eq", "erro", r"\mathrm{Erro} = \frac{\sum_i |\hat{y}_i - y_i|}{\sum_i y_i}"),
    ("p", "em que cada caso *i* é um produto, em uma loja, durante todas as semanas do período."),
    ("sub", "Conta da margem"),
    ("p", "A diferença de margem de uma promoção segue a {E:margem}."),
    ("eq", "margem", r"\Delta = (R + F - c\,q) - (p - c)\,\hat{q}_0"),
    ("p", "em que *R* é o valor recebido na promoção; *F*, a parte do desconto paga pelo fornecedor; *c*, o custo por unidade; *q*, as unidades vendidas; *p*, o preço sem desconto; e *q̂*₀, as unidades que seriam vendidas sem o desconto. O único valor estimado é *q̂*₀, quando o usuário informa os demais."),
    ("sub", "Faixa de incerteza"),
    ("p", "Cada estimativa vem com uma faixa feita para conter 80% dos casos. A largura cresce para quem vende pouco e para quem oscila muito, e foi calibrada na validação, no espírito da regressão quantílica conforme (Romano; Patterson; Candès, 2019). Se a faixa da diferença de margem passa pelo zero, o aplicativo responde que não dá para afirmar."),
    ("p", f"Dizer que uma promoção ganhou margem exige mais. Como a maioria perde, um ganho aparente é mais vezes um engano da estimativa. Para afirmar o ganho, a faixa é alargada em {n(cal['rigor_ganho'], 1)} vezes, valor escolhido na validação para que pelo menos 85% dos ganhos afirmados estivessem certos."),
    ("p", "O aplicativo também mede o erro no arquivo enviado. Ele esconde até 300 períodos sem desconto, estima cada um e compara com o que foi vendido. Faz o mesmo com as promoções passadas, vistas só com o que se sabia antes. A largura da faixa é então ajustada a esse erro."),
    ("p", "Na soma de várias promoções, os erros não se cancelam por inteiro, porque promoções do mesmo produto tendem a errar para o mesmo lado. A faixa da soma usa uma correlação entre os erros, também estimada na validação."),
]),
("Como conferir o que não aconteceu", [
    ("p", "A venda sem desconto de uma promoção real não existe em nenhum registro. Por isso, a estimativa foi conferida de três formas que não dependem dela."),
    ("lista", ["semanas escondidas: períodos sem desconto, com a duração das promoções reais, foram escondidos do modelo; nesses períodos, a venda sem desconto é conhecida",
               "cidades sem desconto: quando o mesmo produto estava sem desconto em pelo menos cinco lojas de outras cidades, a evolução dessas lojas deu uma segunda estimativa, que não usa o modelo",
               "resposta conhecida: o desconto e o efeito de promoções de 2024 foram aplicados aos períodos escondidos de 2025, para contar quantas vezes a conclusão sobre a margem estava certa"]),
    ("p", "A primeira forma tem um limite: as semanas em que o varejista escolhe fazer promoção podem ser diferentes das outras. A segunda reduz essa dúvida, porque compara as mesmas semanas da promoção."),
]),
("Resultados", [
    ("sub", "Venda sem desconto e campanha"),
    ("p", f"No teste, a venda sem desconto foi estimada com erro de {pc(sd['modelo']['janela'])}% por loja e período (intervalo de 95%: {faixa(sd['ic95'])}), contra {pc(sd['media8']['janela'])}% da média de oito semanas. Somando os períodos de cada produto, o erro caiu para {pc(sd['modelo']['produto'])}%. "
          f"A previsão de campanha errou {pc(ca['modelo']['janela'])}% (intervalo de 95%: {faixa(ca['ic95'])}), contra {pc(ca['media8']['janela'])}%. A {{T:erros}} e a {{F:erros}} mostram os resultados."),
    ("tabela", "erros", "Erro no teste, de janeiro a julho de 2025, em %", ["Medida", "Combinação", "Só a rede", "Só as árvores", "Média de 8 semanas"],
     [linha_erro("Venda sem desconto, por loja e período", sd), linha_erro("Venda sem desconto, por produto e cidade", sd, "produto_cidade"), linha_erro("Venda sem desconto, por produto", sd, "produto"),
      linha_erro("Campanha, por loja e promoção", ca), linha_erro("Campanha, por produto e cidade", ca, "produto_cidade"), linha_erro("Campanha, por produto", ca, "produto")], FRN + f" Nota: {n(sd['casos'])} períodos sem desconto e {n(ca['casos'])} promoções."),
    ("figura", "erros", "Erro do modelo e da média de oito semanas no teste", "erros.png", DUAS),
    ("p", f"No total, a venda sem desconto estimada ficou {pc(abs(sd['modelo']['total']))}% {'acima' if sd['modelo']['total'] > 0 else 'abaixo'} da real, e a da campanha, {pc(abs(ca['modelo']['total']))}% {'acima' if ca['modelo']['total'] > 0 else 'abaixo'}. O erro depende do volume, como mostra a {{T:volume}}."),
    ("tabela", "volume", "Erro da venda sem desconto por volume semanal em cada loja", ["Unidades por semana", "Casos", "Modelo (%)", "Média de 8 semanas (%)"], por_volume(sd["volume"]), FRN),
    ("p", f"A faixa de 80% conteve {pc(sd['cobertura']['janela'], 0)}% dos casos na venda sem desconto e {pc(ca['cobertura']['janela'], 0)}% na campanha. Na venda sem desconto, a faixa do estudo ficou estreita para o período de teste, quando o erro foi maior que na validação. O ajuste feito em cada arquivo existe para corrigir isso."),
    ("sub", "Segundo varejista"),
    ("p", f"No supermercado dos Estados Unidos, com poucas unidades por produto, o erro da venda sem desconto foi de {pc(usd['modelo']['janela'])}%, contra {pc(usd['media8']['janela'])}% da média de oito semanas. Na campanha, foi de {pc(uca['modelo']['janela'])}%, contra {pc(uca['media8']['janela'])}%."),
    ("p", f"Esse resultado só veio depois que a segunda base entrou no treino. Um modelo treinado apenas com a base chinesa errava {pc(antes['sem_desconto']['modelo'])}% na venda sem desconto e {pc(antes['campanha']['modelo'])}% na campanha dos produtos dos Estados Unidos, pior que a média simples. "
          "É o sinal mais importante para quem for usar o piloto: em um varejista novo, o erro pode ser bem diferente. Por isso, o aplicativo refaz a medição em cada arquivo e mostra o resultado antes da conta."),
    ("p", f"O ajuste da faixa ao arquivo faz diferença. Nesse varejista, a faixa do estudo conteve {pc(usd['cobertura_estudo'], 0)}% dos casos na venda sem desconto; ajustada com até 300 casos dele, conteve {pc(usd['cobertura_ajustada'], 0)}% dos demais. Na campanha, passou de {pc(uca['cobertura_estudo'], 0)}% para {pc(uca['cobertura_ajustada'], 0)}%."),
    ("sub", "Comparação com cidades sem desconto"),
    ("p", f"Em {n(cid['rea']['casos'])} promoções de {n(cid['rea']['produtos'])} produtos, foi possível comparar com lojas de outras cidades. No total, a venda sem desconto do modelo ficou {pc(abs(cid['rea']['total']))}% {'acima' if cid['rea']['total'] > 0 else 'abaixo'} da obtida pela comparação. "
          f"A {{T:cidades}} mostra que a diferença se concentra nos descontos de 3% a 5%. Nos descontos maiores, as duas estimativas são próximas."),
    ("tabela", "cidades", "Venda sem desconto do modelo e da comparação entre cidades, por tamanho do desconto", ["Desconto", "Promoções", "Diferença no total (%)", "Aumento da venda, modelo (%)", "Aumento da venda, comparação (%)"],
     [[f"{pc(z['de'], 0)}% a {pc(z['ate'], 0)}%" if z["ate"] < .9 else f"{pc(z['de'], 0)}% ou mais", n(z["casos"]), pc(z["total"]), pc(z["aumento_modelo"]), pc(z["aumento_comparacao"])] for z in cid["rea"]["por_desconto"]], FRN),
    ("p", f"Nos descontos pequenos, a comparação indica que a venda caiu durante a promoção. Isso sugere que o desconto foi dado quando o produto já vendia menos naquela cidade, ou que a venda subiu nas outras cidades por outro motivo. Poucos produtos pesam muito: sem o maior deles, a diferença total cai para {pc(abs(cid['rea']['sem_o_maior']))}%, "
          f"e a mediana dos produtos é de {pc(abs(cid['rea']['mediana_por_produto']))}%. Se a comparação estiver certa nesses casos, o prejuízo das promoções com desconto pequeno é maior que o mostrado."),
    ("p", f"A comparação também erra. Nos períodos escondidos em que era possível usá-la, errou {pc(cid['esc']['erro_comparacao'])}%, e o modelo, {pc(cid['esc']['erro_modelo'])}%. O modelo tem a vantagem de não depender de lojas sem desconto."),
    ("sub", "Acerto da conclusão"),
    ("p", "A {T:veredito} mostra o teste com resposta conhecida. O custo é o que mais pesa: com margem baixa, quase todo desconto dá prejuízo."),
    ("tabela", "veredito", "Acerto da conclusão, por margem sem desconto, em %", ["Margem sem desconto", "Perdiam de fato", "Com conclusão", "“Perdeu” estava certo", "“Ganhou” estava certo", "Ganhos reais sem conclusão"],
     [[pc(float(k), 0), *(pc(z[c], 0) for c in ("perde_de_fato", "conclusivas", "perda_certa", "ganho_certo", "ganho_sem_conclusao"))] for k, z in ver.items()], FRN),
    ("p", f"Quando o aplicativo diz que a promoção perdeu margem, quase sempre está certo. Quando diz que ganhou, acerta em {pc(min(z['ganho_certo'] for z in ver.values()), 0)}% a {pc(max(z['ganho_certo'] for z in ver.values()), 0)}% dos casos. O preço dessa cautela é que a maior parte dos ganhos reais, em geral pequenos, fica sem conclusão. "
          f"Cerca de {pc(ver['0.30']['ganho_chamado_de_perda'], 0)}% dos ganhos reais são chamados de prejuízo."),
    ("sub", "Efeito do desconto"),
    ("p", "A {T:efeito} e a {F:efeito} mostram quanto a venda subiu nas promoções reais do teste, em relação à venda estimada sem desconto, e quanto precisaria subir para empatar com uma margem de 30%."),
    ("tabela", "efeito", "Aumento de venda por tamanho do desconto", ["Desconto", "Promoções", "Aumento da venda (%)", "Aumento para empatar com margem de 30% (%)"],
     [[f"{pc(e['de'], 0)}% a {pc(e['ate'], 0)}%", n(e["casos"]), pc(e["aumento"], 0), (lambda d: n(100 * (.3 / (.3 - d) - 1)) if d < .3 else "Não há empate")((e["de"] + e["ate"]) / 2)] for e in av["efeito"]], FRN + " Nota: o empate usa o desconto do meio de cada faixa."),
    ("figura", "efeito", "Aumento de venda observado e aumento necessário para empatar", "efeito.png", FRN),
    ("p", f"Se todos os produtos do teste tivessem margem de 30%, {pc(av['perda_reais']['0.30'], 0)}% das promoções teriam reduzido a margem do próprio produto. Com margem de 20%, seriam {pc(av['perda_reais']['0.20'], 0)}%; com 40%, {pc(av['perda_reais']['0.40'], 0)}%. "
          "São contas ilustrativas, porque a margem verdadeira desse varejista não é conhecida. Em produtos frescos, o desconto também serve para evitar perda por vencimento, o que esta conta não considera."),
]),
("Limitações", [
    ("lista", ["a conta avalia só o produto em promoção: a venda tirada de produtos parecidos e a compra de outros itens pelo cliente atraído não entram",
               "a compra adiantada, que reduz a venda das semanas seguintes, não é descontada; em produtos que se estocam, o resultado real pode ser pior que o mostrado",
               "o resultado depende do custo informado; sem a coluna de custo, uma única margem é usada para todos os produtos",
               "sem a coluna de preço sem desconto, o aplicativo usa o preço usual das semanas vizinhas; no arquivo de exemplo, essa regra classificou 82,5% das semanas como a coluna verdadeira",
               "falta de estoque não é separada de falta de procura: se o produto acabou durante a promoção, o efeito do desconto parece menor",
               "encarte, exposição e ações de concorrentes não estão nos dados",
               "as bases são de um varejista de alimentos frescos da China e de um supermercado dos Estados Unidos; não há dados brasileiros no treino"]),
    ("p", "O próximo passo é aplicar o piloto ao histórico de um varejista, com o custo de cada produto e o calendário de campanhas. Um teste com lojas sorteadas, em que parte delas não recebe a promoção, daria a medida mais segura do efeito."),
]),
("Aplicativo", [
    ("p", f"O aplicativo está em {APP}. Na primeira página, o usuário envia o histórico em CSV ou Excel, confere as colunas e recebe o total ganho ou perdido, o resultado de cada produto e a conta aberta de cada promoção. Na segunda, simula um desconto e vê até onde ele se paga."),
    ("p", "O arquivo de exemplo traz as vendas e os descontos reais de 24 produtos da base principal, que ficaram fora do treino da versão publicada. Os preços e os custos em reais são simulados, porque a base não os informa. Os valores em reais do exemplo servem só para mostrar o funcionamento."),
    ("p", "O arquivo enviado é lido na memória e descartado no fim da visita."),
]),
("Como reproduzir", [
    ("p", f"O código está em repositório público, no endereço {REPO}. É preciso ter Python 3.12. Para abrir o aplicativo com os modelos já treinados, use:"),
    ("codigo", "pip install -r requirements.txt\nstreamlit run app.py"),
    ("p", "Para refazer o estudo, instale também `requirements-treino.txt` e siga o {Q:etapas}. O treino da rede exige placa de vídeo compatível com CUDA."),
    ("quadro", "etapas", "Etapas para refazer o estudo", ["Etapa", "Comando", "O que faz"], [
        ["1", "`python 01_obter_dados.py`", "Baixa as duas bases"], ["2", "`python 02_preparar_dados.py`", "Soma as vendas por semana e monta os painéis"],
        ["3", "`python 03_treinar.py val`", "Treina a rede para as escolhas; repetir com `teste` e `final`, e cada um também com `arvores` no fim"], ["4", "`python 04_avaliar.py`", "Escolhe os pesos, ajusta as faixas e mede o erro"],
        ["5", "`python 05_preparar_exemplo.py`", "Monta o arquivo de exemplo"], ["6", "`python 06_gerar_relatorio.py`", "Monta as figuras, este relatório e o README"]], PROPRIA),
    ("p", "Os testes automáticos rodam com `python -m pytest tests`."),
]),
("Considerações finais", [
    ("p", f"O piloto mostra que é possível estimar a venda sem desconto com erro de {pc(sd['modelo']['janela'], 0)}% por loja e período e de {pc(sd['modelo']['produto'], 0)}% por produto, bem abaixo da conta usual, e transformar a estimativa em uma resposta direta: a promoção ganhou ou perdeu margem."),
    ("p", "A resposta vem com a incerteza e com o erro medido no arquivo de quem usa. Quando os dados não bastam, o aplicativo diz que não dá para afirmar. A decisão de repetir a promoção continua com o varejista, que conhece os motivos que não estão na conta."),
]),
]

ACESSO = "Acesso em: 30 dez. 2026."
REFERENCIAS = [
    "AILAWADI, K. L. *et al*. Promotion profitability for a retailer: the role of promotion, brand, category, and store characteristics. **Journal of Marketing Research**, v. 43, n. 4, p. 518-535, 2006. DOI: https://doi.org/10.1509/jmkr.43.4.518.",
    "ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. **ABNT NBR 10719**: informação e documentação: relatório técnico e/ou científico: apresentação. Rio de Janeiro: ABNT, 2025.",
    f"BOEHMKE, B.; MORTIMER, S. M. **completejourney**: retail shopping data. Versão 1.1.1. [S. l.]: CRAN, 2025. Conjunto de dados. Disponível em: https://cran.r-project.org/package=completejourney. {ACESSO}",
    f"DINGDONG. **FreshRetailNet-LT**: a stockout-annotated censored demand dataset for latent demand recovery and forecasting in fresh retail. Versão 1.0. [S. l.]: Hugging Face, 2026. Conjunto de dados. Disponível em: https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-LT. {ACESSO}",
    "JØRGENSEN, B. Exponential dispersion models. **Journal of the Royal Statistical Society**: series B, v. 49, n. 2, p. 127-145, 1987. DOI: https://doi.org/10.1111/j.2517-6161.1987.tb01685.x.",
    f"KE, G. *et al*. LightGBM: a highly efficient gradient boosting decision tree. **Advances in Neural Information Processing Systems**, v. 30, 2017. Disponível em: https://proceedings.neurips.cc/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html. {ACESSO}",
    f"ROMANO, Y.; PATTERSON, E.; CANDÈS, E. Conformalized quantile regression. **Advances in Neural Information Processing Systems**, v. 32, 2019. Disponível em: https://arxiv.org/abs/1905.03222. {ACESSO}",
    "VAN HEERDE, H. J.; LEEFLANG, P. S. H.; WITTINK, D. R. Decomposing the sales promotion bump with store data. **Marketing Science**, v. 23, n. 3, p. 317-334, 2004. DOI: https://doi.org/10.1287/mksc.1040.0061.",
    f"VASWANI, A. *et al*. Attention is all you need. **Advances in Neural Information Processing Systems**, v. 30, 2017. Disponível em: https://arxiv.org/abs/1706.03762. {ACESSO}",
]
SIGLAS = [("ABNT", "Associação Brasileira de Normas Técnicas"), ("CC BY", "Licença Creative Commons com atribuição"), ("CC0", "Dedicação ao domínio público da Creative Commons"), ("CSV", "Arquivo de texto com valores separados (comma-separated values)")]

APENDICES = [
("Entradas dos modelos", [
    ("p", "O {Q:entradas} agrupa as entradas. Todas são proporções do nível de venda da própria série ou medidas do calendário e do desconto. Na previsão de campanha, só entram valores conhecidos antes do início."),
    ("quadro", "entradas", "Entradas dos modelos, por grupo", ["Grupo", "O que contém", "Onde entra"], [
        ["Vizinhança", "Venda média das 1 a 26 semanas sem desconto mais próximas", "Nas duas; na campanha, só as semanas anteriores"], ["Mercado", "Venda da categoria e da loja ou cidade em relação ao normal, sem o próprio produto", "Nas duas; na campanha, só as últimas semanas"],
        ["Ano anterior", "Venda da mesma semana um ano antes, em relação ao nível daquela época", "Nas duas"], ["Oscilação e volume", "Coeficiente de variação, nível de venda e quantidade de semanas disponíveis", "Nas duas"],
        ["Promoções recentes", "Desconto e frequência de promoções nas 8 semanas anteriores", "Nas duas"], ["Desconto planejado", "Tamanho e duração do desconto", "Só na campanha"],
        ["Resposta a promoções", "Elasticidade do mercado, da categoria, do produto e da série, estimada só com o passado", "Só na campanha"]], PROPRIA)]),
("Arquivos usados pelo aplicativo", [
    ("p", "O {Q:arquivos} descreve os arquivos que o aplicativo lê. Os dados derivam da FreshRetailNet-LT e seguem a mesma licença, a CC BY 4.0."),
    ("quadro", "arquivos", "Arquivos do aplicativo", ["Arquivo", "Conteúdo"], [
        ["`dados_app/exemplo_vendas.csv`", "Vendas e descontos reais de 24 produtos, com preços e custos simulados"], ["`dados_app/amostra_teste.npz`", "Amostra de 3.000 períodos escondidos para o gráfico de estimado e observado"],
        ["`modelos/rede_*.onnx`", "As três redes neurais"], ["`modelos/arvores_*.txt`", "As árvores de decisão da venda sem desconto e da campanha"], ["`relatorios/*.json`", "Medidas de erro, pesos, faixas e descrição das bases"]], PROPRIA)]),
]


def _numerar() -> dict[str, int]:
    """Número de cada tabela, quadro, figura e equação, na ordem em que aparecem."""
    conta, saida = {}, {}
    for _, blocos in SECOES + APENDICES:
        for b in blocos:
            if b[0] in ("tabela", "quadro", "figura", "eq"):
                letra = {"tabela": "T", "quadro": "Q", "figura": "F", "eq": "E"}[b[0]]
                conta[letra] = conta.get(letra, 0) + 1
                assert f"{letra}:{b[1]}" not in saida, b[1]
                saida[f"{letra}:{b[1]}"] = conta[letra]
    return saida


NUMERO = _numerar()
NOME = {"T": "Tabela", "Q": "Quadro", "F": "Figura"}


def texto(t: str) -> str:
    """Troca as chamadas {T:chave} pelo nome numerado."""
    f = lambda m: f"Equação ({NUMERO[m[0][1:-1]]})" if m[1] == "E" else f"{NOME[m[1]]} {NUMERO[m[0][1:-1]]}"
    return re.sub(r"\{([TQFE]):\w+\}", f, t)
