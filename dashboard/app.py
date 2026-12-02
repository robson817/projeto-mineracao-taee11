"""Dashboard interativo dos resultados do projeto TAEE11."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data" / "processed" / "taee11_quarterly.csv"
SUMMARY_PATH = PROJECT_ROOT / "resultados" / "model_summary.json"
PREDICTIONS_PATH = PROJECT_ROOT / "resultados" / "test_predictions.csv"
REPORT_PATH = PROJECT_ROOT / "resultados" / "relatorio_final.md"

MODEL_LABELS = {
    "baseline_majoritaria": "Baseline majoritário",
    "regressao_logistica": "Regressão logística",
    "arvore_decisao": "Árvore de decisão",
}
FEATURE_LABELS = {
    "current_ratio": "Liquidez corrente",
    "debt_to_assets": "Endividamento / ativos",
    "debt_to_equity": "Endividamento / patrimônio",
    "net_margin": "Margem líquida",
    "roa_quarter": "ROA trimestral",
    "roe_quarter": "ROE trimestral",
    "pe_annualized": "P/L anualizado",
    "ev_to_ebitda_annualized": "EV/EBITDA anualizado",
    "dividend_yield_ttm": "Dividend yield (12 meses)",
    "net_debt_to_ebitda": "Dívida líquida / EBITDA",
}


@st.cache_data
def load_data() -> tuple[pd.DataFrame, dict[str, object], pd.DataFrame]:
    missing = [
        path
        for path in (DATA_PATH, SUMMARY_PATH, PREDICTIONS_PATH)
        if not path.is_file()
    ]
    if missing:
        raise FileNotFoundError(
            "Arquivos do projeto não encontrados: "
            + ", ".join(str(path) for path in missing)
            + ". Execute `python -m src.run_pipeline` na pasta do projeto."
        )

    data = pd.read_csv(DATA_PATH, parse_dates=["financial_period", "filing_date"])
    summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    predictions = pd.read_csv(
        PREDICTIONS_PATH,
        parse_dates=["filing_date"],
    )
    required = {
        "filing_date",
        "financial_period",
        "total_return_next_quarter",
        "target_up",
        *FEATURE_LABELS,
    }
    absent = required - set(data.columns)
    if absent:
        raise ValueError(f"A base processada não contém colunas obrigatórias: {sorted(absent)}")
    return data.sort_values("filing_date"), summary, predictions


st.set_page_config(
    page_title="TAEE11 | Mineração de Dados",
    page_icon="📊",
    layout="wide",
)

st.title("TAEE11 | Indicadores fundamentalistas e retorno futuro")
st.caption(
    "Projeto acadêmico de Mineração de Dados · retorno total em 63 pregões "
    "após a divulgação do ITR · ERIC VINICIUS DA SILVA MENEGON, "
    "GRAZIELLA SOUZA e ROBSON ALAN MANTOVANI"
)

try:
    df, summary, test_predictions = load_data()
except (FileNotFoundError, ValueError, json.JSONDecodeError) as error:
    st.error(f"Não foi possível carregar os resultados do projeto: {error}")
    st.stop()

st.warning(
    "Estudo retrospectivo com uma amostra pequena. As métricas não são "
    "recomendação de investimento nem garantia de desempenho futuro."
)

date_range = st.sidebar.date_input(
    "Período de divulgação",
    value=(df["filing_date"].min().date(), df["filing_date"].max().date()),
    min_value=df["filing_date"].min().date(),
    max_value=df["filing_date"].max().date(),
)
if not isinstance(date_range, (tuple, list)) or len(date_range) != 2:
    st.sidebar.info("Selecione uma data inicial e uma data final.")
    st.stop()
start_date, end_date = date_range
if start_date > end_date:
    st.sidebar.error("A data inicial precisa ser anterior à data final.")
    st.stop()

target_filter = st.sidebar.selectbox(
    "Classe observada",
    ["Todas", "Retorno positivo", "Retorno não positivo"],
)

filtered = df.loc[
    df["filing_date"].dt.date.between(start_date, end_date)
].copy()
if target_filter == "Retorno positivo":
    filtered = filtered.loc[filtered["target_up"].eq(1)]
elif target_filter == "Retorno não positivo":
    filtered = filtered.loc[filtered["target_up"].eq(0)]

if filtered.empty:
    st.info("Não há observações para os filtros escolhidos.")
    st.stop()

positive_share = float(filtered["target_up"].mean())
metrics = summary["test_metrics"]
selected_model = str(summary["selected_model"])

st.subheader("Visão geral")
col1, col2, col3 = st.columns(3)
col1.metric("Observações no filtro", f"{len(filtered)}")
col2.metric("Retornos positivos no filtro", f"{positive_share:.1%}")
col3.metric(
    "Retorno médio no filtro",
    f"{filtered['total_return_next_quarter'].mean():.1%}",
)

st.caption(
    f"Dados de {df['financial_period'].min():%d/%m/%Y} a "
    f"{df['financial_period'].max():%d/%m/%Y} · "
    f"treino: {summary['n_train']} observações · "
    f"teste final: {summary['n_test']} observações · "
    f"modelo escolhido na validação: {MODEL_LABELS.get(selected_model, selected_model)}."
)

left, right = st.columns((3, 2))
with left:
    st.subheader("Retorno total futuro")
    return_chart = filtered.set_index("filing_date")[
        ["total_return_next_quarter"]
    ].rename(columns={"total_return_next_quarter": "Retorno (%)"})
    return_chart = return_chart.mul(100)
    st.line_chart(return_chart, height=300)
    st.caption(
        "Cada ponto representa o retorno ajustado da primeira sessão após "
        "a divulgação até 63 pregões depois."
    )
with right:
    st.subheader("Distribuição das classes")
    target_counts = (
        filtered["target_up"]
        .map({0: "Não positivo", 1: "Positivo"})
        .value_counts()
        .rename_axis("Classe")
        .to_frame("Observações")
    )
    st.bar_chart(target_counts, height=300)

st.subheader("Indicadores fundamentalistas")
selected_feature = st.selectbox(
    "Indicador para visualizar",
    list(FEATURE_LABELS),
    format_func=lambda value: FEATURE_LABELS[value],
)
feature_chart = filtered.set_index("filing_date")[[selected_feature]].rename(
    columns={selected_feature: FEATURE_LABELS[selected_feature]}
)
st.line_chart(feature_chart, height=260)
st.caption(
    "Os valores contábeis foram associados usando a data de recebimento do "
    "documento na CVM; portanto, cada indicador só aparece após a divulgação. "
    "P/L e EV/EBITDA usam aproximações anualizadas do trimestre, o dividend "
    "yield considera os proventos dos 365 dias anteriores e a dívida "
    "líquida/EBITDA é anualizada."
)

st.subheader("Comparação dos classificadores")
comparison = pd.DataFrame(metrics).T.rename(
    index={key: MODEL_LABELS.get(key, key) for key in metrics}
)
st.dataframe(
    comparison[
        ["accuracy", "balanced_accuracy", "precision_alta", "recall_alta", "f1_alta"]
    ].rename(
        columns={
            "accuracy": "Acurácia",
            "balanced_accuracy": "Acurácia balanceada",
            "precision_alta": "Precisão (alta)",
            "recall_alta": "Recall (alta)",
            "f1_alta": "F1 (alta)",
        }
    ).style.format("{:.2f}"),
    use_container_width=True,
)

feature_set_comparison = summary.get("feature_set_comparison")
if isinstance(feature_set_comparison, dict):
    st.subheader("Conjunto atual versus conjunto estendido")
    feature_set_metrics = pd.DataFrame(
        {
            "Seis indicadores": feature_set_comparison["current_six"]["cv_f1_mean"],
            "Dez indicadores": feature_set_comparison["extended_ten"]["cv_f1_mean"],
        }
    ).rename(index={key: MODEL_LABELS.get(key, key) for key in metrics})
    st.dataframe(
        feature_set_metrics.style.format("{:.2f}"),
        use_container_width=True,
    )
    st.caption(
        "Comparação feita apenas pela validação temporal do treino; o conjunto "
        "não é escolhido com base nas métricas do teste final."
    )

model_to_show = st.selectbox(
    "Matriz de confusão do modelo",
    list(metrics),
    index=list(metrics).index(selected_model),
    format_func=lambda value: MODEL_LABELS.get(value, value),
)
matrix = summary["confusion_matrices"][model_to_show]
matrix_df = pd.DataFrame(
    matrix,
    index=["Real: não positivo", "Real: positivo"],
    columns=["Previsto: não positivo", "Previsto: positivo"],
)
st.dataframe(matrix_df, use_container_width=True)
st.caption(
    f"Modelo selecionado apenas pela validação temporal: "
    f"{MODEL_LABELS.get(selected_model, selected_model)} "
    f"(F1 médio = {summary['cv_f1_mean'][selected_model]:.2f}). "
    "No teste, a árvore teve acurácia e acurácia balanceada maiores que o "
    "baseline, mas o mesmo F1 (0,67) e recall menor; o bloco final não "
    "foi usado para escolher o modelo."
)

st.subheader("Observações do teste final")
st.dataframe(
    test_predictions.rename(
        columns={
            "filing_date": "Data de divulgação",
            "target_real": "Classe real",
            "target_previsto": "Classe prevista",
            "probabilidade_alta": "Probabilidade de alta",
        }
    ),
    use_container_width=True,
    hide_index=True,
)

with st.expander("Ver dados filtrados"):
    st.dataframe(
        filtered[
            [
                "financial_period",
                "filing_date",
                *FEATURE_LABELS,
                "total_return_next_quarter",
                "target_up",
            ]
        ],
        use_container_width=True,
        hide_index=True,
    )

download_col, report_col = st.columns(2)
download_col.download_button(
    "Baixar base processada (CSV)",
    data=DATA_PATH.read_bytes(),
    file_name="taee11_quarterly.csv",
    mime="text/csv",
)
if REPORT_PATH.is_file():
    report_col.download_button(
        "Baixar relatório final",
        data=REPORT_PATH.read_bytes(),
        file_name="relatorio_final.md",
        mime="text/markdown",
    )

st.divider()
st.caption(
    "Fontes: ITRs da CVM e histórico ajustado TAEE11.SA do Yahoo Finance. "
    "Consulte o README e o relatório final para metodologia, limitações e referências."
)
