# Indicadores fundamentalistas e retorno da TAEE11

Desenvolvi este projeto final para a disciplina ISW-039 — Mineração de Dados (DSM/Fatec Indaiatuba).

## Equipe

- ERIC VINICIUS DA SILVA MENEGON
- GRAZIELLA SOUZA
- ROBSON ALAN MANTOVANI

## Pergunta de pesquisa

Neste trabalho, investiguei se os indicadores fundamentalistas publicados pela Taesa ajudam a classificar se o retorno total da TAEE11 será positivo nos próximos três meses.

Realizei uma investigação acadêmica de classificação binária, não uma recomendação de compra ou venda. Defini “alta” como retorno total positivo no período futuro; classifiquei retorno zero ou negativo como “não alta”.

## Escopo e método

- **Ativo:** escolhi TAEE11, emitida pela Transmissora Aliança de Energia Elétrica S.A. (CNPJ 07.859.971/0001-30).
- **Unidade de observação:** considerei um ITR trimestral e usei a primeira versão disponível nos arquivos históricos da CVM que continha os demonstrativos necessários, junto da data de recebimento correspondente.
- **Disponibilidade da informação:** associei os indicadores a preços somente após `DT_RECEB`, data de recebimento do documento na CVM. Usei como primeira cotação a sessão seguinte à divulgação.
- **Alvo:** defini o alvo como a variação do fechamento ajustado entre a primeira sessão após a divulgação e 63 sessões de negociação depois (aproximação de três meses). O fechamento ajustado do Yahoo Finance incorpora ajustes por eventos e proventos.
- **Validação:** usei separação cronológica, validação `TimeSeriesSplit` no bloco de treino e avaliação final no trecho temporal mais recente. Removi do treino as observações cujo horizonte alcançava a janela de validação/teste (*purge*).

Como analisei uma única empresa com divulgações trimestrais, trabalhei com poucas observações. Isso limita a generalização e torna as métricas instáveis; não interpreto os resultados como evidência de previsibilidade nem como estratégia de investimento.

## Fontes

1. **CVM — ITR de companhias abertas:** consultei os [dados abertos de ITR](https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/ITR/DADOS/) e usei demonstrativos consolidados de balanço, resultado e fluxo de caixa. `DT_RECEB` registra quando o documento foi recebido.
2. **Yahoo Finance — TAEE11.SA:** consultei pela API de gráficos o histórico diário de fechamentos ajustados e brutos e os eventos de proventos. A coleta requer conexão com a internet; recomendo verificar os termos da fonte antes de redistribuir os dados.

Implementei o pipeline para baixar os arquivos anuais diretamente para a memória, sem manter os ZIPs completos no projeto. Derivei a base processada dessas fontes e registrei referências e datas para rastreabilidade.

## Indicadores usados

Extraí dos demonstrativos consolidados da CVM:

- caixa e equivalentes;
- ativo circulante e ativo total;
- passivo circulante e patrimônio líquido;
- receita, resultado operacional antes do resultado financeiro e lucro líquido do trimestre.

Derivei os seguintes indicadores:

- liquidez corrente;
- passivo total estimado como ativo total menos patrimônio líquido, dividido pelo ativo total e pelo patrimônio líquido;
- margem líquida;
- retorno trimestral sobre ativos (ROA) e patrimônio líquido (ROE);
- P/L anualizado, usando lucro por ação trimestral divulgado para a unidade TAEE11 e o último fechamento bruto anterior à divulgação;
- EV/EBITDA anualizado, com capitalização de mercado estimada pelo número de unidades implícito no lucro por ação divulgado;
- dividend yield dos 365 dias anteriores à divulgação, calculado a partir dos proventos históricos e do último fechamento bruto anterior;
- dívida líquida/EBITDA anualizado, usando empréstimos e financiamentos, caixa, EBIT trimestral e depreciação/amortização divulgada no fluxo de caixa.

Normalizei os valores das demonstrações para milhões de reais com base na moeda e na escala informadas pela CVM, mantendo o lucro por ação em reais por ação. Não anualizei as razões contábeis trimestrais. Para os novos indicadores, anualizei P/L e EBITDA a partir do trimestre mais recente, em vez de usar o lucro dos últimos 12 meses; estimei o EV com a capitalização de mercado derivada do lucro da controladora e do lucro por unidade divulgado. Calculei a dívida líquida com empréstimos e financiamentos circulantes e não circulantes menos caixa e equivalentes, e o dividend yield com os proventos dos 365 dias anteriores. Usei dez indicadores derivados na modelagem, não os valores monetários brutos. Mantive ausentes as features sem histórico ou denominador válido e imputei esses valores dentro do pipeline de treino.

## Estrutura

```text
projeto-mineracao-taee11/
├── README.md
├── requirements.txt
├── data/
│   └── processed/
├── notebooks/
│   ├── 01_coleta_etl.ipynb
│   ├── 02_eda.ipynb
│   └── 03_modelagem.ipynb
├── dashboard/
│   ├── app.py
│   └── README.md
├── resultados/
│   ├── pitch.md
│   ├── relatorio_final.md
│   ├── apresentacao_pitch.pptx
│   └── apresentacao_pitch.pdf
├── src/
│   ├── data_pipeline.py
│   ├── modeling.py
│   └── run_pipeline.py
└── tests/
```

## Como executar

Em um ambiente Python 3.10+:

```bash
python -m pip install -r requirements.txt
python -m src.run_pipeline
streamlit run dashboard/app.py
```

Também é possível limitar o período ou alterar a aproximação do horizonte:

```bash
python -m src.run_pipeline --start-year 2011 --end-year 2026 --horizon-sessions 63
```

Para executar os testes automatizados:

```bash
python -m unittest discover -s tests -v
```

O pipeline grava:

- `data/processed/taee11_quarterly.csv`: observações, indicadores, datas e alvo;
- `resultados/model_summary.json`: contagens, validação temporal, métricas e matrizes de confusão;
- `resultados/test_predictions.csv`: rótulos reais e predições do modelo selecionado;
- `resultados/graficos/`: visualizações de EDA criadas pelo notebook correspondente.
- `resultados/relatorio_final.md`: relatório consolidado da entrega final AT5.
- `resultados/apresentacao_pitch.pptx` e `resultados/apresentacao_pitch.pdf`: apresentação final.

## Dashboard e pitch

Para iniciar o painel interativo, execute `streamlit run dashboard/app.py` na raiz do projeto. O dashboard permite filtrar o período e a classe observada, explorar os retornos e indicadores, comparar modelos e visualizar matrizes de confusão.

O roteiro de slides em `resultados/pitch.md` é a fonte editável da apresentação. O PowerPoint e o PDF são versões prontas para revisar e apresentar.

Para recriar os arquivos de apresentação após editar o roteiro, instale Pandoc e LibreOffice e execute:

```bash
pandoc --slide-level=1 resultados/pitch.md -o resultados/apresentacao_pitch.pptx
libreoffice --headless --convert-to pdf --outdir resultados resultados/apresentacao_pitch.pptx
```

Execute os notebooks em ordem para acompanhar a coleta/ETL, EDA e modelagem. A coleta pode levar alguns minutos, pois a CVM publica um arquivo ZIP por ano e cada arquivo contém dados de muitas companhias.

## Modelagem e avaliação

Comparei um baseline de classe majoritária, uma regressão logística e uma árvore de decisão rasa com conjuntos de seis e dez indicadores. Selecionei o modelo e comparei os conjuntos pela média de F1 nos folds temporais do treino; não usei o bloco final para a seleção desta execução. Como também consultei esse bloco durante as iterações do projeto, considero suas métricas exploratórias, não uma confirmação independente. Para uma confirmação, preciso avaliar dados futuros ainda não observados. Em cada corte, removi do treino observações cujo rótulo futuro ainda não estaria conhecido no início da validação/teste. Ajustei a imputação e a padronização da regressão logística somente nos dados de treino.

Calculei acurácia, acurácia balanceada, precisão, recall e F1 da classe “alta”, além da matriz de confusão. Como a amostra é pequena, interpreto essas métricas junto da distribuição das classes e da comparação com o baseline.

## Resultados desta execução

Na coleta de 1º de dezembro de 2026, obtive 47 observações válidas, de 2011-03-31 a 2026-06-30, com 32 retornos positivos e 15 não positivos. Separei cronologicamente 37 observações para treino e 10 para teste; após remover a sobreposição entre horizontes, os folds temporais têm ainda menos exemplos para ajuste.

Na EDA, calculei retorno médio de 3,8%, mediana de 3,1%, mínimo de -18,6% e máximo de 30,6%. Encontrei as maiores correlações lineares exploratórias com o retorno no P/L anualizado (-0,47), EV/EBITDA anualizado (-0,39), dívida líquida/EBITDA (-0,35), ROA trimestral (0,33), ROE trimestral (0,30) e margem líquida (0,17). Interpreto a correlação negativa do P/L como compatível com a hipótese de que múltiplos menores se associem a retornos maiores, mas ela não demonstra que um P/L baixo cause ou antecipe uma alta. O dividend yield teve correlação de -0,10. P/L e EV/EBITDA ficaram ausentes em uma observação cada; o dividend yield, em três. Com 47 observações, não considero essas associações evidência de causalidade ou poder de previsão.

Na validação temporal, o F1 médio do baseline foi 0,85 com os conjuntos de seis e dez indicadores. O F1 da regressão logística caiu de 0,49 para 0,36; o da árvore subiu de 0,49 para 0,53, mas ambos ficaram abaixo do baseline. No teste de 10 observações, o baseline teve acurácia balanceada de 0,50 e F1 de 0,67; a regressão logística teve acurácia balanceada de 0,60 e F1 de 0,71; e a árvore teve acurácia balanceada de 0,60 e F1 de 0,67. Não usei esse teste para alterar a seleção feita na validação.

Considero os resultados inconclusivos: a validação temporal me levou a selecionar o baseline, enquanto no pequeno teste a regressão logística teve o maior F1 e a árvore apresentou acurácia balanceada superior ao baseline, mas empatou em F1. Não posso afirmar que os indicadores fundamentalistas prevejam a TAEE11 com confiabilidade.

## Limitações

Reconheço as seguintes limitações:

- Analisei uma única ação e poucos documentos trimestrais, insuficientes para estimar com confiança o comportamento de outras ações.
- Não incluí indicadores contábeis que representem todos os fatores de preço, como juros, regulação, notícias e condições de mercado.
- Usei 63 pregões como aproximação de três meses; esse horizonte não coincide necessariamente com o trimestre fiscal.
- Utilizei fechamentos ajustados e dados históricos do Yahoo Finance, que podem ser revisados.
- Calculei as razões contábeis a partir de contas agregadas; outras definições podem produzir valores diferentes.
- Anualizei P/L e dívida líquida/EBITDA com base no trimestre mais recente, não no lucro completo dos últimos 12 meses.
- Consultei o bloco final durante as iterações; preciso confirmar os resultados com dados futuros ainda não observados.
- Ao classificar os retornos em duas classes, descartei sua magnitude e agrupei retornos zero com os negativos.

## Reprodutibilidade e segurança

Fixei `random_state` nos modelos, registrei as datas de divulgação e não usei credenciais no pipeline. Listei as dependências em `requirements.txt`.

## Referências

- Comissão de Valores Mobiliários. **Dados Abertos — Companhias Abertas, ITR**. https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/ITR/DADOS/
- Yahoo Finance. **TAEE11.SA historical market data**. https://finance.yahoo.com/quote/TAEE11.SA/history/
- Aula 16 — Projeto Final de Mineração de Dados, material da disciplina ISW-039.
