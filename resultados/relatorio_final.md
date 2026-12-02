# Projeto Final — Indicadores fundamentalistas e retorno da TAEE11

**Disciplina:** ISW-039 — Mineração de Dados  
**Curso:** Desenvolvimento de Software Multiplataforma — Fatec Indaiatuba  
**Etapa:** AT5 — Projeto Final + Pitch

**Equipe:**

- ERIC VINICIUS DA SILVA MENEGON
- GRAZIELLA SOUZA
- ROBSON ALAN MANTOVANI

## Resumo executivo

Neste trabalho, investigo se os indicadores fundamentalistas divulgados pela Transmissora Aliança de Energia Elétrica S.A. (Taesa) ajudam a classificar o retorno total futuro de TAEE11 como positivo ou não positivo. Para isso, combinei ITRs consolidados da CVM com o histórico de fechamentos brutos e ajustados e os proventos da TAEE11.SA no Yahoo Finance.

Reuni 47 observações trimestrais entre 31/03/2011 e 30/06/2026 e classifiquei o retorno ao longo de 63 pregões após cada divulgação de ITR. Comparei um baseline majoritário, a regressão logística e uma árvore de decisão rasa, usando os seis indicadores originais e um conjunto ampliado com dez, que inclui P/L e EV/EBITDA anualizados, dividend yield e dívida líquida/EBITDA. Na validação temporal, selecionei o baseline; a árvore melhorou em relação ao conjunto de seis indicadores, mas continuou abaixo do baseline. No teste de apenas 10 observações, a regressão logística teve o maior F1. Como a validação e o teste não apontam para uma conclusão estável, considero o resultado **inconclusivo**: não encontrei evidência suficiente para afirmar que esses indicadores preveem a direção do retorno com confiabilidade.

Apresento esta análise como trabalho acadêmico, não como recomendação de investimento.

## 1. Entendimento do problema

### Contexto

Escolhi o mercado de ações como tema e a TAEE11 por sua ligação com o setor elétrico, que considero mais perene. Essa característica não elimina os riscos do mercado: preço e retorno também podem responder a juros, regulação, notícias, condições macroeconômicas e eventos específicos da empresa.

### Problema

Investigo se as informações fundamentalistas disponíveis publicamente no momento da divulgação ajudam a identificar se o retorno total futuro da TAEE11 será positivo.

### Pergunta de pesquisa

> Indicadores fundamentalistas publicados pela Taesa ajudam a classificar se o retorno total da TAEE11 será positivo nos próximos três meses?

### Objetivo geral

Meu objetivo geral é construir e avaliar um experimento de classificação binária que use indicadores fundamentalistas da Taesa para classificar o retorno total da TAEE11 após a divulgação de cada ITR.

### Objetivos específicos

Para alcançar esse objetivo, obtive e preparei ITRs consolidados e preços ajustados da TAEE11; derivei indicadores de liquidez, endividamento e rentabilidade; explorei a base e documentei suas distribuições e limitações; comparei modelos com validação temporal; e interpretei as métricas sem transformar os resultados em recomendação financeira.

## 2. Dados e fontes

### Dados fundamentalistas

Obtive os demonstrativos ITR nos arquivos anuais do conjunto [Dados Abertos da CVM — ITR](https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/ITR/DADOS/) e selecionei a companhia pelo CNPJ `07.859.971/0001-30`. Usei os demonstrativos consolidados de balanço patrimonial (BPA e BPP), resultado (DRE) e fluxo de caixa pelo método indireto (DFC_MI).

Associei cada observação ao período de referência e à data `DT_RECEB` registrada pela CVM. Quando encontrei várias versões, selecionei a primeira disponível nos demonstrativos históricos que continha todas as contas necessárias; usei a data de recebimento dessa mesma versão para definir quando a informação se tornava disponível.

### Dados de mercado

Consultei no Yahoo Finance os fechamentos bruto e ajustado e os eventos históricos de proventos de TAEE11.SA. Usei o fechamento ajustado para aproximar o retorno total e o bruto nos múltiplos de mercado, sempre junto de informações disponíveis antes da divulgação.
### Escopo observado

- 47 observações válidas;
- período contábil: 31/03/2011 a 30/06/2026;
- 32 observações com retorno positivo e 15 com retorno não positivo;
- proporção positiva: 68,1%.

Meu pipeline baixa os arquivos de fonte diretamente para a memória, sem copiar os ZIPs completos da CVM para o repositório. Documentei as fontes e transformações para permitir uma nova extração.

## 3. Coleta, ETL e preparação

Implementei em `src/data_pipeline.py` um pipeline que:

1. baixei os arquivos anuais da CVM e filtrei a companhia pelo CNPJ;
2. selecionei os demonstrativos consolidados, o período e a versão;
3. extraí as contas de balanço, resultado e fluxo de caixa pelos códigos padronizados da CVM;
4. converti os valores monetários para milhões de reais;
5. calculei seis indicadores contábeis e quatro adicionais;
6. baixei fechamentos ajustados e brutos e os eventos históricos da TAEE11.SA;
7. associei as features após `DT_RECEB` e calculei os indicadores de mercado com preços e proventos anteriores à divulgação;
8. calculei o retorno futuro, a classe-alvo e as datas inicial e final do horizonte;
9. removi observações sem contas fundamentais requeridas ou horizonte futuro completo e mantive ausentes os indicadores adicionais indisponíveis para imputação durante o treino.

Não apliquei balanceamento artificial: mantive a distribuição observada das classes e comparei os modelos com um baseline de classe majoritária.

## 4. Variável-alvo e engenharia de atributos

### Alvo

Para cada ITR, defini como cotação inicial a primeira sessão de negociação após `DT_RECEB`. Comparei o fechamento ajustado dessa sessão com o fechamento 63 pregões depois:

```text
retorno_total_futuro = fechamento_ajustado_futuro / fechamento_ajustado_inicial - 1
```

Defini `target_up = 1` quando o retorno é maior que zero e `target_up = 0` quando é zero ou negativo. Uso 63 pregões como aproximação operacional de três meses.

### Features usadas pelo modelo

Normalizei as contas monetárias de origem para milhões de reais. Usei no classificador os dez indicadores derivados a seguir:

| Indicador | Definição |
|---|---|
| Liquidez corrente | ativo circulante / passivo circulante |
| Endividamento / ativos | (ativo total − patrimônio líquido) / ativo total |
| Endividamento / patrimônio | (ativo total − patrimônio líquido) / patrimônio líquido |
| Margem líquida | lucro líquido trimestral / receita trimestral |
| ROA trimestral | lucro líquido trimestral / ativo total |
| ROE trimestral | lucro líquido trimestral / patrimônio líquido |
| P/L anualizado | preço TAEE11 anterior à divulgação / (lucro por unidade no trimestre × 4) |
| EV/EBITDA anualizado | (preço × número de unidades estimado + dívida líquida) / EBITDA trimestral anualizado |
| Dividend yield (12 meses) | proventos dos 365 dias anteriores / preço TAEE11 anterior à divulgação |
| Dívida líquida / EBITDA | (empréstimos circulantes + não circulantes − caixa) / EBITDA trimestral anualizado |

Mantive as razões de rentabilidade em base trimestral, sem anualizá-las. Para o P/L, anualizei o lucro por ação do trimestre mais recente divulgado; portanto, ele não corresponde ao múltiplo tradicional calculado com o lucro dos últimos 12 meses. Combinei os valores por ação ON e PN conforme a composição da unidade TAEE11 (uma ON e duas PN). Para estimar o EV/EBITDA, estimei o número de unidades dividindo o lucro trimestral atribuível à controladora pelo lucro por unidade informado; assim, a capitalização de mercado também é aproximada. Estimei o EBITDA anualizado somando ao EBIT do trimestre a depreciação/amortização média por trimestre, calculada a partir do fluxo de caixa acumulado no ano. Calculei a dívida líquida subtraindo caixa e equivalentes dos empréstimos e financiamentos circulantes e não circulantes. Essas definições preservam o recorte temporal, mas não reproduzem necessariamente as métricas de uma plataforma financeira. Tratei como ausentes os valores por ação anormalmente pequenos na fonte CVM e as razões com denominadores inválidos.

## 5. Análise exploratória

Na amostra de 47 observações, encontrei:

- retorno médio no horizonte: **3,8%**;
- mediana: **3,1%**;
- desvio-padrão: **10,3 pontos percentuais**;
- menor retorno: **−18,6%**;
- maior retorno: **30,6%**.

Encontrei as maiores correlações lineares exploratórias com o retorno no P/L anualizado (**−0,47**), EV/EBITDA anualizado (**−0,39**), dívida líquida/EBITDA (**−0,35**), ROA trimestral (**0,33**), ROE trimestral (**0,30**) e margem líquida (**0,17**). A liquidez corrente apresentou correlação de **0,14** e o dividend yield, de **−0,10**. Interpreto a correlação negativa do P/L como compatível com a hipótese de que múltiplos menores se associem a retornos maiores; ela não demonstra que um P/L baixo cause ou antecipe uma alta. P/L e EV/EBITDA ficaram ausentes em uma observação cada e o dividend yield, em três. Calculei as correlações com os pares disponíveis.

Considero essas correlações descritivas e sensíveis ao tamanho reduzido da amostra; elas não demonstram causalidade nem capacidade preditiva. Salvei os gráficos em `resultados/graficos/` e documentei as estatísticas, distribuições e interpretações no notebook `notebooks/02_eda.ipynb`.

## 6. Mineração de dados e validação

### Modelos

- **Baseline majoritário:** usei como referência um modelo que sempre prevê a classe mais frequente no conjunto de treino.
- **Regressão logística:** usei pesos balanceados e ajustei a imputação pela mediana e a padronização dentro do pipeline de treino.
- **Árvore de decisão:** limitei a profundidade a 2, defini no mínimo 3 observações por folha, usei pesos balanceados e imputei features ausentes pela mediana do treino.

Usei os dez indicadores como features e não selecionei variáveis com base nas métricas do teste final. Escolhi os indicadores adicionais pela relevância teórica e pela disponibilidade histórica, não por uma melhora observada no teste.

### Protocolo temporal

Ordenei os dados pela data de divulgação e separei os 37 registros anteriores para treino e os 10 mais recentes para o teste final. Dentro do treino, usei três folds de `TimeSeriesSplit`. Em cada corte, removi do treino os exemplos cujo rótulo futuro avançaria sobre o período de validação ou teste (*purge*).

Comparei os modelos e os conjuntos de features pela média de F1 da classe positiva nos folds temporais do treino. Não usei o bloco final para escolher o modelo ou os indicadores nesta avaliação. Como consultei esse mesmo bloco durante as iterações do projeto, trato suas métricas como exploratórias, não como confirmação independente. Para uma avaliação confirmatória, será necessário usar um período futuro ainda não observado.

### Métricas

Calculei acurácia, acurácia balanceada, precisão, recall e F1 da classe “retorno positivo”, além das matrizes de confusão. Usei o F1 médio temporal para selecionar o modelo; as métricas do teste ajudam a interpretar o desempenho nas duas classes.

## 7. Resultados da modelagem

### Validação temporal no treino

| Modelo | Conjunto atual (6 indicadores) | Conjunto estendido (10 indicadores) |
|---|---:|---:|
| Baseline majoritário | **0,847** | **0,847** |
| Regressão logística | 0,489 | 0,356 |
| Árvore de decisão | 0,495 | 0,528 |

Com os dez indicadores, observei que o F1 temporal da regressão logística caiu em relação ao conjunto de seis (0,356 contra 0,489), enquanto o da árvore aumentou (0,528 contra 0,495). Ainda assim, ambos ficaram abaixo do baseline (0,847), que selecionei. A inclusão ampliou a investigação, mas não demonstrou ganho preditivo sobre o baseline nesta amostra.

Na configuração estendida, obtive estes F1 por fold: baseline 0,800; 0,941; 0,800; regressão logística 0,000; 0,400; 0,667; árvore 0,000; 0,857; 0,727.

### Teste final (10 observações)

| Modelo | Acurácia | Acurácia balanceada | Precisão (alta) | Recall (alta) | F1 (alta) |
|---|---:|---:|---:|---:|---:|
| Baseline majoritário | 0,50 | 0,50 | 0,50 | 1,00 | 0,67 |
| Regressão logística | 0,60 | 0,60 | 0,56 | 1,00 | 0,71 |
| Árvore de decisão | 0,60 | 0,60 | 0,57 | 0,80 | 0,67 |

Matrizes de confusão (linhas: classe real 0/1; colunas: prevista 0/1):

- Baseline: `[[0, 5], [0, 5]]`;
- Regressão logística: `[[1, 4], [0, 5]]`;
- Árvore de decisão: `[[2, 3], [1, 4]]`.

No bloco final, a regressão logística alcançou o maior F1 (0,71), enquanto árvore e baseline ficaram em 0,67. A árvore teve acurácia e acurácia balanceada de 0,60, acima do baseline (0,50), mas recall menor (0,80 contra 1,00). Na validação temporal, porém, o F1 da regressão logística foi 0,356 e o da árvore, 0,528, ambos abaixo do baseline (0,847). Por isso, mantive a seleção feita na validação e não escolhi outro modelo a partir do teste.

## 8. Discussão e conclusão

Encontrei associações exploratórias entre alguns indicadores fundamentalistas e o retorno futuro, mas meus modelos não apresentaram desempenho estável. A validação temporal favoreceu o baseline; no teste de apenas 10 casos, a regressão logística teve F1 maior e a árvore empatou com o baseline nessa métrica, embora tivesse acurácia balanceada superior. A diferença entre esses resultados e o tamanho reduzido da amostra não me permite chegar a uma conclusão forte.

**Minha resposta à pergunta de pesquisa:** com os dados e o protocolo que utilizei, não encontrei evidência suficiente para afirmar que esses indicadores fundamentalistas permitem classificar com confiabilidade a direção do retorno futuro da TAEE11.

## 9. Limitações e trabalhos futuros

Reconheço as seguintes limitações:

- Analisei 47 observações trimestrais de uma única empresa, com apenas 10 casos no teste.
- As métricas de uma amostra tão pequena têm alta incerteza e variabilidade.
- Não incluí juros, dados macroeconômicos, regulação, notícias ou outros fatores de mercado.
- Usei 63 pregões como aproximação, horizonte que pode não coincidir com o trimestre fiscal.
- Os preços ajustados e dados históricos do provedor externo podem ser revisados.
- Calculei razões contábeis a partir de contas agregadas; outras definições podem gerar medidas diferentes.
- Anualizei P/L e dívida líquida/EBITDA a partir do trimestre mais recente; eles não equivalem a múltiplos calculados com o lucro completo dos últimos 12 meses.
- Consultei o bloco final durante as iterações; por isso, preciso confirmar qualquer ganho de desempenho com dados futuros ainda não observados.

Como próximos passos, pretendo acumular previsões prospectivas por mais períodos, compará-las com benchmarks simples adicionais e, se eu ampliar o escopo, estudar outras empresas de forma explícita e comparável. Não recomendo usar os resultados históricos como estratégia de investimento.

## 10. Dashboard e apresentação

Também disponibilizei o dashboard em `dashboard/app.py`, que permite filtrar o período e a classe observada, explorar retornos e indicadores, comparar métricas e visualizar matrizes de confusão. Preparei o pitch em Markdown, PowerPoint e PDF na pasta `resultados/`.

## 11. Reprodutibilidade

Para reproduzir a análise, instale as dependências listadas em `requirements.txt` e execute, a partir da raiz do projeto:

```bash
python -m src.run_pipeline --start-year 2011 --end-year 2026 --horizon-sessions 63
streamlit run dashboard/app.py
```

Disponibilizei os notebooks de coleta/ETL, EDA e modelagem em `notebooks/`. O pipeline gera a base processada, o resumo de métricas e as predições do teste. Incluí testes automatizados para o alinhamento temporal do alvo, o retorno total, horizontes incompletos, a conversão monetária e o expurgo da validação.

## Referências

- Comissão de Valores Mobiliários. **Dados Abertos — Companhias Abertas, ITR**. https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/ITR/DADOS/
- Yahoo Finance. **TAEE11.SA historical market data**. https://finance.yahoo.com/quote/TAEE11.SA/history/
