# Dashboard TAEE11

Desenvolvi este painel em Streamlit para explorar a base trimestral, visualizar o retorno total futuro e comparar as métricas dos modelos avaliados.

**Equipe:** ERIC VINICIUS DA SILVA MENEGON, GRAZIELLA SOUZA e ROBSON ALAN MANTOVANI.

Na raiz do projeto:

```bash
python -m pip install -r requirements.txt
python -m src.run_pipeline --start-year 2011 --end-year 2026 --horizon-sessions 63
streamlit run dashboard/app.py
```

Configurei o dashboard para ler `data/processed/taee11_quarterly.csv`, `resultados/model_summary.json` e `resultados/test_predictions.csv`. Se algum arquivo estiver ausente, o painel informa a etapa necessária.

Incluí filtros por período de divulgação e classe observada. No painel, comparo acurácia, acurácia balanceada, precisão, recall e F1, e disponibilizo as matrizes de confusão e as observações do teste.

Exibo liquidez, endividamento, margem líquida, ROA, ROE, P/L anualizado, EV/EBITDA anualizado, dividend yield dos últimos 365 dias e dívida líquida/EBITDA anualizado. Tratei P/L e EBITDA como aproximações anualizadas do trimestre mais recente, não como métricas trailing de 12 meses. Estimei a capitalização usada no EV/EBITDA pelo lucro trimestral da controladora e pelo lucro por unidade reportado. Os indicadores de mercado usam preço e eventos anteriores à divulgação do ITR.

Apresento o painel apenas para fins demonstrativos; ele não fornece recomendações de investimento.
