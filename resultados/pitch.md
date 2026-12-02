# TAEE11: fundamentos e retorno futuro

Projeto final · Mineração de Dados · Fatec Indaiatuba

**Equipe:** ERIC VINICIUS DA SILVA MENEGON · GRAZIELLA SOUZA · ROBSON ALAN MANTOVANI

---

# 1. Problema

## Pergunta

**Investiguei se os indicadores fundamentalistas divulgados pela Taesa ajudam a classificar o retorno total da TAEE11 nos próximos três meses.**

- Escolhi TAEE11 por sua atuação no setor elétrico, sem ignorar sua exposição a juros, regulação e mercado.
- Apresento este estudo como trabalho acadêmico, não como recomendação de investimento.

---

# 2. Dados

- **Consultei** ITRs consolidados da CVM e preços/proventos de TAEE11 no Yahoo Finance.
- **Reuni 47 observações** trimestrais válidas, de 2011 a 2026.
- Associei os indicadores após a data de recebimento do ITR (`DT_RECEB`).
- Calculei os indicadores de mercado com dados anteriores à divulgação.
- Defini o alvo como retorno ajustado em **63 pregões**: **32 positivos** e **15 não positivos**.

---

# 3. Método: indicadores

## ETL e atributos

Limpei e normalizei as contas consolidadas da CVM. Derivei dez indicadores: liquidez, endividamento, margem, ROA, ROE, P/L, EV/EBITDA, dividend yield e dívida líquida/EBITDA.

Anualizei P/L e EV/EBITDA a partir do último trimestre; não são múltiplos trailing de 12 meses. Estimei a capitalização do EV e usei apenas dados anteriores à divulgação.

---

# 4. Método: validação

## Modelos e protocolo

- Comparei baseline majoritário, regressão logística e árvore rasa.
- Separei cronologicamente **37 observações para treino** e **10 para teste**.
- Usei três folds `TimeSeriesSplit` e expurguei retornos futuros sobrepostos.
- Ajustei imputação e padronização no treino; selecionei pelo F1 médio temporal.

---

# 5. Resultados

| Modelo | F1 médio na validação temporal | F1 no teste | Acurácia balanceada no teste |
|---|---:|---:|---:|
| Baseline majoritário | **0,85** | 0,67 | 0,50 |
| Regressão logística | 0,36 | **0,71** | 0,60 |
| Árvore de decisão | 0,53 | 0,67 | 0,60 |

---

# 6. Resultados: interpretação

- Selecionei o baseline: F1 temporal **0,85**; os classificadores ficaram abaixo dele.
- Com dez indicadores, observei árvore: 0,49 → 0,53; logística: 0,49 → 0,36.
- No teste (10 casos), obtive F1 de **0,71** na logística e **0,67** no baseline e na árvore.
- Consultei o teste durante as iterações; interpreto os resultados como exploratórios.

---

# 7. Conclusão

**Concluo que o resultado é inconclusivo:** não encontrei evidência de previsão confiável do retorno da TAEE11.

- Minha amostra contém 47 trimestres de uma ação e apenas 10 casos no teste.
- Pretendo avaliar novas janelas prospectivamente e ampliar a amostra.

> Não apresento os resultados como recomendação de investimento.
