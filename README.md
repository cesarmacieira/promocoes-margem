# Resultado de promoções no varejo: estimativa da venda sem desconto, conta da margem e simulação de campanhas

César Macieira, 2026

**Aplicativo:** https://promocoes-margem.streamlit.app  
**Relatório técnico:** [PDF](documentacao/relatorio_tecnico.pdf) e [Word](documentacao/relatorio_tecnico.docx)

## Resumo

Uma promoção pode vender mais e, ainda assim, reduzir o lucro. Para saber, é preciso comparar o que foi vendido com o que seria vendido sem o desconto, um valor que ninguém observa. Este trabalho apresenta um piloto que estima esse valor, faz a conta da margem de cada promoção e simula descontos antes da campanha. Foram usados 7,9 milhões de registros diários de um varejista de alimentos frescos, com 87.653 promoções de 2023 a 2025, e um ano de compras de um supermercado dos Estados Unidos. A estimativa combina uma rede neural e árvores de decisão. Em 25.367 períodos sem desconto, escondidos do modelo e de produtos fora do treino, o erro foi de 18,2% por loja e período, contra 30,3% da média das oito semanas anteriores, e de 3,2% na soma de cada produto. Na previsão de campanhas, feita só com o passado, o erro foi de 26,7%, contra 36,0%. Em varejistas com vendas pequenas por produto o erro é maior, e o aplicativo mede o erro no próprio arquivo do usuário para ajustar a faixa de incerteza. Nenhuma das bases traz o custo dos produtos: a margem é calculada com o custo que o usuário informa. O resultado está em um aplicativo aberto, em que se envia o histórico de vendas e se recebe a conta de cada promoção.

**Palavras-chave:** promoções; varejo; margem de contribuição; previsão de demanda; redes neurais.

## Sumário

1. Introdução
2. Dados
3. Método
4. Como conferir o que não aconteceu
5. Resultados
6. Limitações
7. Aplicativo
8. Como reproduzir
9. Considerações finais

Referências, Apêndice A e Apêndice B e Licenças

## 1 Introdução

Dar desconto é uma das decisões mais frequentes do varejo e uma das menos conferidas. A venda sobe, e a promoção parece ter dado certo. Mas cada unidade vendida com desconto deixa menos margem, inclusive as que seriam vendidas pelo preço cheio. Se o aumento da venda não compensa essa perda, a promoção dá prejuízo.

O problema é conhecido. Ailawadi *et al*. (2006) analisaram todas as promoções de um ano de uma grande rede de farmácias dos Estados Unidos e concluíram que, na média, elas reduziam o lucro do varejista, porque a margem com desconto era bem menor que a normal. Van Heerde, Leeflang e Wittink (2004) mostraram que boa parte do aumento de venda vem de outros produtos ou de compras adiantadas.

A dificuldade está em saber quanto seria vendido sem o desconto. Esse valor nunca é observado. O costume é usar a média das semanas anteriores, que ignora a época do ano, a tendência e o movimento da loja. Este trabalho estima esse valor com um modelo, mede o erro da estimativa e mostra a incerteza de cada resultado.

### 1.1 Objetivos

O objetivo geral é ajudar o varejista a decidir quais promoções repetir, mudar ou abandonar. Os objetivos específicos são:

- a) estimar quanto cada promoção venderia sem o desconto, com uma faixa de incerteza;
- b) calcular a diferença de margem de cada promoção;
- c) prever a venda e a margem de uma campanha antes de ela começar, para cada desconto;
- d) medir o erro das estimativas em produtos que o modelo não viu e compará-lo com uma regra simples;
- e) reunir tudo em um aplicativo que aceite o histórico de vendas de qualquer varejista.

## 2 Dados

A base principal é a FreshRetailNet-LT (Dingdong, 2026), publicada sob a licença CC BY 4.0. Ela traz a venda diária e o desconto de 576 produtos frescos em 1.057 lojas de 18 cidades da China, de junho de 2023 a julho de 2025. Os produtos, as lojas e as cidades aparecem só como códigos.

A segunda base é a Complete Journey (Boehmke; Mortimer, 2025), publicada sob a licença CC0. São 1,4 milhão de itens comprados por 2.469 famílias em um supermercado dos Estados Unidos durante um ano. Foram usados os 1.282 produtos com venda regular, somando as lojas. Ela representa uma situação diferente e mais difícil: muitas categorias e poucas unidades por produto, cerca de 12 por semana.

As vendas foram somadas por semana. Uma semana com desconto médio de 3% ou mais é de promoção; com menos de 2%, é uma semana normal. Semanas de promoção seguidas formam uma promoção. A Tabela 1 resume as duas bases.

**Tabela 1 – Conteúdo das duas bases**

| Item | FreshRetailNet-LT | Complete Journey |
| --- | --- | --- |
| Período | jun. 2023 a jul. 2025 | 2017 |
| Produtos | 576 | 1.282 |
| Séries (produto e loja, ou produto) | 22.939 | 1.282 |
| Promoções | 87.653 | 6.162 |
| Promoções com até 12 semanas | 82.244 | 5.534 |

Fonte: elaboração própria, com dados de Dingdong (2026) e de Boehmke e Mortimer (2025).

Na base principal, metade das promoções dura até 2 semanas, e o desconto médio é de 14,5%. Descontos seguidos por mais de 12 semanas não foram avaliados, porque já são o preço praticado.

Nenhuma das bases traz o custo dos produtos. Outras bases públicas têm custo, mas a licença delas não permite uso comercial. Por isso, o modelo estima unidades, e a margem depende do custo ou da margem que o usuário informa.

## 3 Método

A Figura 1 resume o caminho, do histórico de vendas à conta de cada promoção.

**Figura 1 – Etapas do estudo e do aplicativo**

![Etapas do estudo e do aplicativo](documentacao/figuras/fluxo.png)

Fonte: elaboração própria.

### 3.1 Duas perguntas, duas estimativas

A primeira pergunta olha para trás: quanto a promoção venderia sem o desconto? Para respondê-la, o modelo vê as semanas de antes e de depois, e a venda da promoção fica escondida. A segunda olha para a frente: quanto uma campanha venderá? Nesse caso, o modelo só vê o passado e o desconto planejado.

Nos dois casos, tudo é expresso como proporção do nível de venda da própria série, e não por nome de produto ou de loja. É isso que permite usar o modelo em outro varejista. As entradas incluem a venda das semanas vizinhas, o mesmo período do ano anterior, o movimento da categoria e da loja sem contar o próprio produto e a resposta a promoções passadas. O Apêndice A lista as entradas.

### 3.2 Rede neural

A rede usa camadas de atenção (Vaswani *et al*., 2017) sobre uma janela de 64 semanas, com 15 valores por semana. São cinco camadas, com largura de 160 e oito cabeças de atenção. A mesma rede responde às duas perguntas: o que muda é quais semanas ela pode ver. O treino foi feito em placa de vídeo, com janelas reais de promoção e janelas sem desconto escondidas de propósito.

O ajuste soma a perda da distribuição de Tweedie (Jørgensen, 1987), adequada a vendas com muitos valores pequenos, e o erro absoluto. Quem vende mais pesa mais. Três redes, treinadas com sorteios diferentes, formam a versão do aplicativo, que roda sem placa de vídeo.

### 3.3 Árvores de decisão

O segundo modelo é o LightGBM (Ke *et al*., 2017), que soma centenas de árvores pequenas, cada uma corrigindo o erro das anteriores. Na previsão de campanha, ele foi impedido de prever menos venda com mais desconto.

A estimativa final é a média ponderada dos dois. O peso foi escolhido na validação, em passos de 0,1, pelo menor erro médio entre as duas bases: a rede pesa 30% na venda sem desconto e 70% na campanha.

### 3.4 Separação dos dados

Os produtos foram divididos em cinco grupos. Cada produto foi medido por um modelo treinado sem ele. Além disso, houve separação no tempo: as escolhas usaram modelos treinados até setembro de 2024 e medidos de outubro a dezembro; o resultado final usa modelos treinados até dezembro de 2024 e medidos de janeiro a julho de 2025.

A segunda base tem só um ano, o que impede a separação no tempo. Nela, dois grupos de produtos serviram para as escolhas, e os outros três, para a medição. Como o treino inclui outros produtos do mesmo ano, esse resultado pode ser um pouco otimista.

Um teste automático altera as semanas futuras e confere que a previsão de campanha não muda. Ele encontrou um erro durante o trabalho: o índice da categoria usava semanas posteriores. O índice foi corrigido, e todos os modelos foram treinados de novo.

### 3.5 Medida de erro

O erro é a soma das diferenças absolutas entre estimado e vendido, dividida pela soma do que foi vendido, como na Equação (1). A referência é a média das oito semanas anteriores sem desconto, a conta mais comum.

$$ \mathrm{Erro} = \frac{\sum_i |\hat{y}_i - y_i|}{\sum_i y_i} \qquad (1) $$

em que cada caso *i* é um produto, em uma loja, durante todas as semanas do período.

### 3.6 Conta da margem

A diferença de margem de uma promoção segue a Equação (2).

$$ \Delta = (R + F - c\,q) - (p - c)\,\hat{q}_0 \qquad (2) $$

em que *R* é o valor recebido na promoção; *F*, a parte do desconto paga pelo fornecedor; *c*, o custo por unidade; *q*, as unidades vendidas; *p*, o preço sem desconto; e *q̂*₀, as unidades que seriam vendidas sem o desconto. O único valor estimado é *q̂*₀, quando o usuário informa os demais.

### 3.7 Faixa de incerteza

Cada estimativa vem com uma faixa feita para conter 80% dos casos. A largura cresce para quem vende pouco e para quem oscila muito, e foi calibrada na validação, no espírito da regressão quantílica conforme (Romano; Patterson; Candès, 2019). Se a faixa da diferença de margem passa pelo zero, o aplicativo responde que não dá para afirmar.

Dizer que uma promoção ganhou margem exige mais. Como a maioria perde, um ganho aparente é mais vezes um engano da estimativa. Para afirmar o ganho, a faixa é alargada em 2,2 vezes, valor escolhido na validação para que pelo menos 85% dos ganhos afirmados estivessem certos.

O aplicativo também mede o erro no arquivo enviado. Ele esconde até 300 períodos sem desconto, estima cada um e compara com o que foi vendido. Faz o mesmo com as promoções passadas, vistas só com o que se sabia antes. A largura da faixa é então ajustada a esse erro.

Na soma de várias promoções, os erros não se cancelam por inteiro, porque promoções do mesmo produto tendem a errar para o mesmo lado. A faixa da soma usa uma correlação entre os erros, também estimada na validação.

## 4 Como conferir o que não aconteceu

A venda sem desconto de uma promoção real não existe em nenhum registro. Por isso, a estimativa foi conferida de três formas que não dependem dela.

- a) semanas escondidas: períodos sem desconto, com a duração das promoções reais, foram escondidos do modelo; nesses períodos, a venda sem desconto é conhecida;
- b) cidades sem desconto: quando o mesmo produto estava sem desconto em pelo menos cinco lojas de outras cidades, a evolução dessas lojas deu uma segunda estimativa, que não usa o modelo;
- c) resposta conhecida: o desconto e o efeito de promoções de 2024 foram aplicados aos períodos escondidos de 2025, para contar quantas vezes a conclusão sobre a margem estava certa.

A primeira forma tem um limite: as semanas em que o varejista escolhe fazer promoção podem ser diferentes das outras. A segunda reduz essa dúvida, porque compara as mesmas semanas da promoção.

## 5 Resultados

### 5.1 Venda sem desconto e campanha

No teste, a venda sem desconto foi estimada com erro de 18,2% por loja e período (intervalo de 95%: 14,8% a 22,5%), contra 30,3% da média de oito semanas. Somando os períodos de cada produto, o erro caiu para 3,2%. A previsão de campanha errou 26,7% (intervalo de 95%: 22,8% a 30,8%), contra 36,0%. A Tabela 2 e a Figura 2 mostram os resultados.

**Tabela 2 – Erro no teste, de janeiro a julho de 2025, em %**

| Medida | Combinação | Só a rede | Só as árvores | Média de 8 semanas |
| --- | --- | --- | --- | --- |
| Venda sem desconto, por loja e período | 18,2 | 18,3 | 19,0 | 30,3 |
| Venda sem desconto, por produto e cidade | 4,2 | 6,3 | 4,5 | 15,0 |
| Venda sem desconto, por produto | 3,2 | 5,6 | 3,6 | 13,8 |
| Campanha, por loja e promoção | 26,7 | 28,7 | 26,8 | 36,0 |
| Campanha, por produto e cidade | 18,5 | 20,9 | 17,8 | 28,0 |
| Campanha, por produto | 17,0 | 19,7 | 15,9 | 25,6 |

Fonte: elaboração própria, com dados de Dingdong (2026). Nota: 25.367 períodos sem desconto e 19.136 promoções.

**Figura 2 – Erro do modelo e da média de oito semanas no teste**

![Erro do modelo e da média de oito semanas no teste](documentacao/figuras/erros.png)

Fonte: elaboração própria, com dados de Dingdong (2026) e de Boehmke e Mortimer (2025).

No total, a venda sem desconto estimada ficou 2,1% abaixo da real, e a da campanha, 13,2% abaixo. O erro depende do volume, como mostra a Tabela 3.

**Tabela 3 – Erro da venda sem desconto por volume semanal em cada loja**

| Unidades por semana | Casos | Modelo (%) | Média de 8 semanas (%) |
| --- | --- | --- | --- |
| Até 50 | 3.274 | 30,2 | 54,0 |
| De 50 a 100 | 11.610 | 19,2 | 32,2 |
| De 100 a 200 | 8.610 | 17,0 | 28,9 |
| De 200 a 500 | 1.779 | 17,2 | 25,9 |

Fonte: elaboração própria, com dados de Dingdong (2026).

A faixa de 80% conteve 74% dos casos na venda sem desconto e 80% na campanha. Na venda sem desconto, a faixa do estudo ficou estreita para o período de teste, quando o erro foi maior que na validação. O ajuste feito em cada arquivo existe para corrigir isso.

### 5.2 Segundo varejista

No supermercado dos Estados Unidos, com poucas unidades por produto, o erro da venda sem desconto foi de 21,0%, contra 28,4% da média de oito semanas. Na campanha, foi de 29,3%, contra 57,9%.

Esse resultado só veio depois que a segunda base entrou no treino. Um modelo treinado apenas com a base chinesa errava 30,5% na venda sem desconto e 64,1% na campanha dos produtos dos Estados Unidos, pior que a média simples. É o sinal mais importante para quem for usar o piloto: em um varejista novo, o erro pode ser bem diferente. Por isso, o aplicativo refaz a medição em cada arquivo e mostra o resultado antes da conta.

O ajuste da faixa ao arquivo faz diferença. Nesse varejista, a faixa do estudo conteve 77% dos casos na venda sem desconto; ajustada com até 300 casos dele, conteve 78% dos demais. Na campanha, passou de 78% para 83%.

### 5.3 Comparação com cidades sem desconto

Em 5.450 promoções de 55 produtos, foi possível comparar com lojas de outras cidades. No total, a venda sem desconto do modelo ficou 14,0% abaixo da obtida pela comparação. A Tabela 4 mostra que a diferença se concentra nos descontos de 3% a 5%. Nos descontos maiores, as duas estimativas são próximas.

**Tabela 4 – Venda sem desconto do modelo e da comparação entre cidades, por tamanho do desconto**

| Desconto | Promoções | Diferença no total (%) | Aumento da venda, modelo (%) | Aumento da venda, comparação (%) |
| --- | --- | --- | --- | --- |
| 3% a 5% | 2.982 | −22,9 | 9,8 | −15,3 |
| 5% a 10% | 1.819 | −2,3 | 5,0 | 2,6 |
| 10% a 20% | 536 | −1,3 | 14,2 | 12,7 |
| 20% ou mais | 113 | 3,1 | 31,1 | 35,1 |

Fonte: elaboração própria, com dados de Dingdong (2026).

Nos descontos pequenos, a comparação indica que a venda caiu durante a promoção. Isso sugere que o desconto foi dado quando o produto já vendia menos naquela cidade, ou que a venda subiu nas outras cidades por outro motivo. Poucos produtos pesam muito: sem o maior deles, a diferença total cai para 8,3%, e a mediana dos produtos é de 0,7%. Se a comparação estiver certa nesses casos, o prejuízo das promoções com desconto pequeno é maior que o mostrado.

A comparação também erra. Nos períodos escondidos em que era possível usá-la, errou 17,8%, e o modelo, 18,0%. O modelo tem a vantagem de não depender de lojas sem desconto.

### 5.4 Acerto da conclusão

A Tabela 5 mostra o teste com resposta conhecida. O custo é o que mais pesa: com margem baixa, quase todo desconto dá prejuízo.

**Tabela 5 – Acerto da conclusão, por margem sem desconto, em %**

| Margem sem desconto | Perdiam de fato | Com conclusão | “Perdeu” estava certo | “Ganhou” estava certo | Ganhos reais sem conclusão |
| --- | --- | --- | --- | --- | --- |
| 20 | 95 | 80 | 99 | 82 | 77 |
| 30 | 88 | 67 | 98 | 85 | 79 |
| 40 | 81 | 58 | 97 | 87 | 80 |

Fonte: elaboração própria, com dados de Dingdong (2026).

Quando o aplicativo diz que a promoção perdeu margem, quase sempre está certo. Quando diz que ganhou, acerta em 82% a 87% dos casos. O preço dessa cautela é que a maior parte dos ganhos reais, em geral pequenos, fica sem conclusão. Cerca de 8% dos ganhos reais são chamados de prejuízo.

### 5.5 Efeito do desconto

A Tabela 6 e a Figura 3 mostram quanto a venda subiu nas promoções reais do teste, em relação à venda estimada sem desconto, e quanto precisaria subir para empatar com uma margem de 30%.

**Tabela 6 – Aumento de venda por tamanho do desconto**

| Desconto | Promoções | Aumento da venda (%) | Aumento para empatar com margem de 30% (%) |
| --- | --- | --- | --- |
| 3% a 10% | 14.151 | 5 | 28 |
| 10% a 20% | 3.720 | 27 | 100 |
| 20% a 30% | 1.020 | 36 | 500 |
| 30% a 50% | 210 | 77 | Não há empate |

Fonte: elaboração própria, com dados de Dingdong (2026). Nota: o empate usa o desconto do meio de cada faixa.

**Figura 3 – Aumento de venda observado e aumento necessário para empatar**

![Aumento de venda observado e aumento necessário para empatar](documentacao/figuras/efeito.png)

Fonte: elaboração própria, com dados de Dingdong (2026).

Se todos os produtos do teste tivessem margem de 30%, 80% das promoções teriam reduzido a margem do próprio produto. Com margem de 20%, seriam 89%; com 40%, 72%. São contas ilustrativas, porque a margem verdadeira desse varejista não é conhecida. Em produtos frescos, o desconto também serve para evitar perda por vencimento, o que esta conta não considera.

## 6 Limitações

- a) a conta avalia só o produto em promoção: a venda tirada de produtos parecidos e a compra de outros itens pelo cliente atraído não entram;
- b) a compra adiantada, que reduz a venda das semanas seguintes, não é descontada; em produtos que se estocam, o resultado real pode ser pior que o mostrado;
- c) o resultado depende do custo informado; sem a coluna de custo, uma única margem é usada para todos os produtos;
- d) sem a coluna de preço sem desconto, o aplicativo usa o preço usual das semanas vizinhas; no arquivo de exemplo, essa regra classificou 82,5% das semanas como a coluna verdadeira;
- e) falta de estoque não é separada de falta de procura: se o produto acabou durante a promoção, o efeito do desconto parece menor;
- f) encarte, exposição e ações de concorrentes não estão nos dados;
- g) as bases são de um varejista de alimentos frescos da China e de um supermercado dos Estados Unidos; não há dados brasileiros no treino.

O próximo passo é aplicar o piloto ao histórico de um varejista, com o custo de cada produto e o calendário de campanhas. Um teste com lojas sorteadas, em que parte delas não recebe a promoção, daria a medida mais segura do efeito.

## 7 Aplicativo

O aplicativo está em https://promocoes-margem.streamlit.app. Na primeira página, o usuário envia o histórico em CSV ou Excel, confere as colunas e recebe o total ganho ou perdido, o resultado de cada produto e a conta aberta de cada promoção. Na segunda, simula um desconto e vê até onde ele se paga.

O arquivo de exemplo traz as vendas e os descontos reais de 24 produtos da base principal, que ficaram fora do treino da versão publicada. Os preços e os custos em reais são simulados, porque a base não os informa. Os valores em reais do exemplo servem só para mostrar o funcionamento.

O arquivo enviado é lido na memória e descartado no fim da visita.

## 8 Como reproduzir

O código está em repositório público, no endereço https://github.com/cesarmacieira/promocoes-margem. É preciso ter Python 3.12. Para abrir o aplicativo com os modelos já treinados, use:

```powershell
pip install -r requirements.txt
streamlit run app.py
```

Para refazer o estudo, instale também `requirements-treino.txt` e siga o Quadro 1. O treino da rede exige placa de vídeo compatível com CUDA.

**Quadro 1 – Etapas para refazer o estudo**

| Etapa | Comando | O que faz |
| --- | --- | --- |
| 1 | `python 01_obter_dados.py` | Baixa as duas bases |
| 2 | `python 02_preparar_dados.py` | Soma as vendas por semana e monta os painéis |
| 3 | `python 03_treinar.py val` | Treina a rede para as escolhas; repetir com `teste` e `final`, e cada um também com `arvores` no fim |
| 4 | `python 04_avaliar.py` | Escolhe os pesos, ajusta as faixas e mede o erro |
| 5 | `python 05_preparar_exemplo.py` | Monta o arquivo de exemplo |
| 6 | `python 06_gerar_relatorio.py` | Monta as figuras, este relatório e o README |

Fonte: elaboração própria.

Os testes automáticos rodam com `python -m pytest tests`.

## 9 Considerações finais

O piloto mostra que é possível estimar a venda sem desconto com erro de 18% por loja e período e de 3% por produto, bem abaixo da conta usual, e transformar a estimativa em uma resposta direta: a promoção ganhou ou perdeu margem.

A resposta vem com a incerteza e com o erro medido no arquivo de quem usa. Quando os dados não bastam, o aplicativo diz que não dá para afirmar. A decisão de repetir a promoção continua com o varejista, que conhece os motivos que não estão na conta.

## Referências

AILAWADI, K. L. *et al*. Promotion profitability for a retailer: the role of promotion, brand, category, and store characteristics. **Journal of Marketing Research**, v. 43, n. 4, p. 518-535, 2006. DOI: https://doi.org/10.1509/jmkr.43.4.518.

ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. **ABNT NBR 10719**: informação e documentação: relatório técnico e/ou científico: apresentação. Rio de Janeiro: ABNT, 2025.

BOEHMKE, B.; MORTIMER, S. M. **completejourney**: retail shopping data. Versão 1.1.1. [S. l.]: CRAN, 2025. Conjunto de dados. Disponível em: https://cran.r-project.org/package=completejourney. Acesso em: 30 dez. 2026.

DINGDONG. **FreshRetailNet-LT**: a stockout-annotated censored demand dataset for latent demand recovery and forecasting in fresh retail. Versão 1.0. [S. l.]: Hugging Face, 2026. Conjunto de dados. Disponível em: https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-LT. Acesso em: 30 dez. 2026.

JØRGENSEN, B. Exponential dispersion models. **Journal of the Royal Statistical Society**: series B, v. 49, n. 2, p. 127-145, 1987. DOI: https://doi.org/10.1111/j.2517-6161.1987.tb01685.x.

KE, G. *et al*. LightGBM: a highly efficient gradient boosting decision tree. **Advances in Neural Information Processing Systems**, v. 30, 2017. Disponível em: https://proceedings.neurips.cc/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html. Acesso em: 30 dez. 2026.

ROMANO, Y.; PATTERSON, E.; CANDÈS, E. Conformalized quantile regression. **Advances in Neural Information Processing Systems**, v. 32, 2019. Disponível em: https://arxiv.org/abs/1905.03222. Acesso em: 30 dez. 2026.

VAN HEERDE, H. J.; LEEFLANG, P. S. H.; WITTINK, D. R. Decomposing the sales promotion bump with store data. **Marketing Science**, v. 23, n. 3, p. 317-334, 2004. DOI: https://doi.org/10.1287/mksc.1040.0061.

VASWANI, A. *et al*. Attention is all you need. **Advances in Neural Information Processing Systems**, v. 30, 2017. Disponível em: https://arxiv.org/abs/1706.03762. Acesso em: 30 dez. 2026.

## Apêndice A – Entradas dos modelos

O Quadro 2 agrupa as entradas. Todas são proporções do nível de venda da própria série ou medidas do calendário e do desconto. Na previsão de campanha, só entram valores conhecidos antes do início.

**Quadro 2 – Entradas dos modelos, por grupo**

| Grupo | O que contém | Onde entra |
| --- | --- | --- |
| Vizinhança | Venda média das 1 a 26 semanas sem desconto mais próximas | Nas duas; na campanha, só as semanas anteriores |
| Mercado | Venda da categoria e da loja ou cidade em relação ao normal, sem o próprio produto | Nas duas; na campanha, só as últimas semanas |
| Ano anterior | Venda da mesma semana um ano antes, em relação ao nível daquela época | Nas duas |
| Oscilação e volume | Coeficiente de variação, nível de venda e quantidade de semanas disponíveis | Nas duas |
| Promoções recentes | Desconto e frequência de promoções nas 8 semanas anteriores | Nas duas |
| Desconto planejado | Tamanho e duração do desconto | Só na campanha |
| Resposta a promoções | Elasticidade do mercado, da categoria, do produto e da série, estimada só com o passado | Só na campanha |

Fonte: elaboração própria.

## Apêndice B – Arquivos usados pelo aplicativo

O Quadro 3 descreve os arquivos que o aplicativo lê. Os dados derivam da FreshRetailNet-LT e seguem a mesma licença, a CC BY 4.0.

**Quadro 3 – Arquivos do aplicativo**

| Arquivo | Conteúdo |
| --- | --- |
| `dados_app/exemplo_vendas.csv` | Vendas e descontos reais de 24 produtos, com preços e custos simulados |
| `dados_app/amostra_teste.npz` | Amostra de 3.000 períodos escondidos para o gráfico de estimado e observado |
| `modelos/rede_*.onnx` | As três redes neurais |
| `modelos/arvores_*.txt` | As árvores de decisão da venda sem desconto e da campanha |
| `relatorios/*.json` | Medidas de erro, pesos, faixas e descrição das bases |

Fonte: elaboração própria.

## Licenças

Os arquivos de `dados_app/` derivam da FreshRetailNet-LT, da Dingdong, publicada sob a licença [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/legalcode.pt). No arquivo de exemplo, as vendas foram somadas por produto e dia, e os preços e custos são simulados. A Complete Journey, usada só no treino, foi publicada sob a licença [CC0](https://creativecommons.org/publicdomain/zero/1.0/deed.pt-br).
