"""Coleta e preparação dos dados fundamentalistas e de mercado da TAEE11."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from io import BytesIO
import unicodedata
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests

CNPJ_TAESA = "07.859.971/0001-30"
CVM_ITR_URL = (
    "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/ITR/DADOS/"
    "itr_cia_aberta_{year}.zip"
)
YAHOO_CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/TAEE11.SA"
HORIZON_SESSIONS = 63

CORE_FEATURE_COLUMNS = [
    "current_ratio",
    "debt_to_assets",
    "debt_to_equity",
    "net_margin",
    "roa_quarter",
    "roe_quarter",
]
FEATURE_COLUMNS = [
    *CORE_FEATURE_COLUMNS,
    "pe_annualized",
    "ev_to_ebitda_annualized",
    "dividend_yield_ttm",
    "net_debt_to_ebitda",
]

ACCOUNT_CODES = {
    "total_assets": ("BPA", "1"),
    "current_assets": ("BPA", "1.01"),
    "cash_and_equivalents": ("BPA", "1.01.01"),
    "current_liabilities": ("BPP", "2.01"),
    "equity": ("BPP", "2.03"),
    "revenue_quarter": ("DRE", "3.01"),
    "ebit_quarter": ("DRE", "3.05"),
    "net_income_quarter": ("DRE", "3.11"),
}
OPTIONAL_ACCOUNT_CODES = {
    "short_term_debt": ("BPP", "2.01.04"),
    "long_term_debt": ("BPP", "2.02.01"),
    "net_income_parent_quarter": ("DRE", "3.11.01"),
    "basic_eps_on": ("DRE", "3.99.01.01"),
    "basic_eps_pn": ("DRE", "3.99.01.02"),
}
DEPRECIATION_AMORTIZATION_CODE = "6.01.01.03"


def _normalize(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value))
    return "".join(char for char in text if not unicodedata.combining(char)).upper()


def _read_member(archive: ZipFile, member: str, *, is_income: bool) -> pd.DataFrame:
    columns = [
        "CNPJ_CIA",
        "DT_REFER",
        "VERSAO",
        "GRUPO_DFP",
        "MOEDA",
        "ESCALA_MOEDA",
        "ORDEM_EXERC",
        "DT_FIM_EXERC",
        "CD_CONTA",
        "DS_CONTA",
        "VL_CONTA",
    ]
    if is_income:
        columns.append("DT_INI_EXERC")
    with archive.open(member) as file:
        frame = pd.read_csv(
            file,
            sep=";",
            encoding="latin1",
            usecols=columns,
            dtype={"CNPJ_CIA": str, "VERSAO": str, "CD_CONTA": str},
            low_memory=False,
        )
    return frame.loc[frame["CNPJ_CIA"].eq(CNPJ_TAESA)].copy()


def _select_statement_row(
    frame: pd.DataFrame,
    code: str,
    report_date: str,
    version: str,
    *,
    income_start: str | None = None,
) -> pd.Series | None:
    selected = frame.loc[
        frame["DT_REFER"].eq(report_date)
        & frame["VERSAO"].eq(version)
        & frame["CD_CONTA"].eq(code)
        & frame["DT_FIM_EXERC"].eq(report_date)
        & frame["GRUPO_DFP"].map(_normalize).str.contains("CONSOLIDADO")
        & frame["ORDEM_EXERC"].map(_normalize).eq("ULTIMO")
    ]
    if income_start is not None:
        selected = selected.loc[selected["DT_INI_EXERC"].eq(income_start)]
    if selected.empty:
        return None
    values = pd.to_numeric(selected["VL_CONTA"], errors="coerce").dropna()
    if values.empty:
        return None
    return selected.loc[values.index[0]]


def _get_value(
    frame: pd.DataFrame,
    code: str,
    report_date: str,
    version: str,
    *,
    income_start: str | None = None,
) -> float:
    row = _select_statement_row(
        frame, code, report_date, version, income_start=income_start
    )
    if row is None:
        return np.nan
    currency = _normalize(row["MOEDA"])
    if currency not in {"REAL", "REAIS"}:
        raise ValueError(f"Moeda não suportada no demonstrativo da Taesa: {currency}")
    scale = _normalize(row["ESCALA_MOEDA"])
    if scale in {"REAL", "REAIS", "UNIDADE", "UNIDADES"}:
        multiplier = 1.0
    elif scale.startswith("MIL"):
        multiplier = 1_000.0
    elif scale.startswith("MILHAO"):
        multiplier = 1_000_000.0
    else:
        raise ValueError(f"Escala monetária não suportada na CVM: {scale}")
    return float(pd.to_numeric(row["VL_CONTA"])) * multiplier / 1_000_000


def _get_per_share_value(
    frame: pd.DataFrame,
    code: str,
    report_date: str,
    version: str,
    *,
    income_start: str,
) -> float:
    row = _select_statement_row(
        frame, code, report_date, version, income_start=income_start
    )
    if row is None:
        return np.nan
    currency = _normalize(row["MOEDA"])
    if currency not in {"REAL", "REAIS"}:
        raise ValueError(f"Moeda não suportada no lucro por ação: {currency}")
    scale = _normalize(row["ESCALA_MOEDA"])
    if scale not in {"UNIDADE", "UNIDADES", "MIL"}:
        raise ValueError(f"Escala não suportada no lucro por ação: {scale}")
    value = float(pd.to_numeric(row["VL_CONTA"]))
    # Some early CVM filings report per-share amounts with inconsistent scaling.
    return value if abs(value) >= 0.01 else np.nan


def collect_fundamentals(
    start_year: int = 2011,
    end_year: int | None = None,
    *,
    timeout: int = 120,
) -> pd.DataFrame:
    """Obtém a primeira versão disponível dos ITRs consolidados da Taesa."""
    end_year = end_year or date.today().year
    if start_year > end_year:
        raise ValueError("start_year deve ser menor ou igual a end_year")

    session = requests.Session()
    filings: list[dict[str, object]] = []
    for year in range(start_year, end_year + 1):
        response = session.get(
            CVM_ITR_URL.format(year=year),
            timeout=timeout,
            headers={"User-Agent": "projeto-academico-mineracao-dados/1.0"},
        )
        response.raise_for_status()
        with ZipFile(BytesIO(response.content)) as archive:
            metadata_name = f"itr_cia_aberta_{year}.csv"
            with archive.open(metadata_name) as file:
                metadata = pd.read_csv(
                    file,
                    sep=";",
                    encoding="latin1",
                    dtype={"CNPJ_CIA": str, "VERSAO": str},
                )
            metadata = metadata.loc[
                metadata["CNPJ_CIA"].eq(CNPJ_TAESA)
                & metadata["CATEG_DOC"].eq("ITR")
            ].copy()
            if metadata.empty:
                continue
            metadata["DT_RECEB"] = pd.to_datetime(metadata["DT_RECEB"], errors="coerce")
            metadata["_VERSAO_NUMERICA"] = pd.to_numeric(
                metadata["VERSAO"], errors="coerce"
            )
            metadata = (
                metadata.dropna(subset=["DT_RECEB", "DT_REFER"])
                .sort_values(
                    ["DT_REFER", "DT_RECEB", "_VERSAO_NUMERICA", "VERSAO"],
                    na_position="last",
                )
            )

            statements: dict[str, pd.DataFrame] = {}
            for kind in ("BPA", "BPP", "DRE", "DFC_MI"):
                name = f"itr_cia_aberta_{kind}_con_{year}.csv"
                if name in archive.namelist():
                    statements[kind] = _read_member(
                        archive,
                        name,
                        is_income=(kind in {"DRE", "DFC_MI"}),
                    )
            statement_kinds = {kind for kind, _ in ACCOUNT_CODES.values()}

            for report_date, candidates in metadata.groupby("DT_REFER", sort=True):
                for filing in candidates.drop_duplicates("VERSAO").to_dict("records"):
                    version = str(filing["VERSAO"])
                    if not all(
                        kind in statements
                        and (
                            statements[kind]["DT_REFER"].eq(str(report_date))
                            & statements[kind]["VERSAO"].eq(version)
                        ).any()
                        for kind in statement_kinds
                    ):
                        continue

                    report_date_str = str(report_date)
                    period = pd.Timestamp(report_date_str)
                    quarter_start = period.to_period("Q").start_time.strftime("%Y-%m-%d")
                    row: dict[str, object] = {
                        "financial_period": report_date_str,
                        "filing_date": pd.Timestamp(filing["DT_RECEB"]).date().isoformat(),
                        "filing_version": version,
                    }
                    for feature, (kind, code) in ACCOUNT_CODES.items():
                        row[feature] = _get_value(
                            statements[kind],
                            code,
                            report_date_str,
                            version,
                            income_start=quarter_start if kind == "DRE" else None,
                        )
                    for feature, (kind, code) in OPTIONAL_ACCOUNT_CODES.items():
                        if feature.startswith("basic_eps_"):
                            row[feature] = _get_per_share_value(
                                statements[kind],
                                code,
                                report_date_str,
                                version,
                                income_start=quarter_start,
                            )
                        else:
                            row[feature] = (
                                _get_value(
                                    statements[kind],
                                    code,
                                    report_date_str,
                                    version,
                                )
                                if kind in statements
                                else np.nan
                            )
                    dfc = statements.get("DFC_MI")
                    row["depreciation_amortization_ytd"] = (
                        _get_value(
                            dfc,
                            DEPRECIATION_AMORTIZATION_CODE,
                            report_date_str,
                            version,
                            income_start=f"{period.year}-01-01",
                        )
                        if dfc is not None
                        else np.nan
                    )
                    if all(np.isfinite(row[feature]) for feature in ACCOUNT_CODES):
                        filings.append(row)
                        break

    if not filings:
        raise ValueError(
            f"Nenhum ITR consolidado da Taesa encontrado entre {start_year} e {end_year}."
        )
    result = pd.DataFrame(filings).sort_values(["financial_period", "filing_date"])
    result["total_liabilities"] = result["total_assets"] - result["equity"]
    result["current_ratio"] = result["current_assets"] / result["current_liabilities"]
    result["debt_to_assets"] = result["total_liabilities"] / result["total_assets"]
    result["debt_to_equity"] = result["total_liabilities"] / result["equity"]
    result["net_margin"] = result["net_income_quarter"] / result["revenue_quarter"]
    result["roa_quarter"] = result["net_income_quarter"] / result["total_assets"]
    result["roe_quarter"] = result["net_income_quarter"] / result["equity"]
    result["net_debt"] = (
        result["short_term_debt"]
        + result["long_term_debt"]
        - result["cash_and_equivalents"]
    )
    quarter_number = pd.to_datetime(result["financial_period"]).dt.quarter
    result["ebitda_annualized"] = 4 * (
        result["ebit_quarter"]
        + result["depreciation_amortization_ytd"] / quarter_number
    )
    result["net_debt_to_ebitda"] = np.where(
        result["ebitda_annualized"] > 0,
        result["net_debt"] / result["ebitda_annualized"],
        np.nan,
    )
    result = result.replace([np.inf, -np.inf], np.nan)
    required_values = list(ACCOUNT_CODES) + [
        "current_ratio",
        "debt_to_assets",
        "debt_to_equity",
        "net_margin",
        "roa_quarter",
        "roe_quarter",
    ]
    return result.dropna(subset=required_values).reset_index(drop=True)


def download_adjusted_prices(
    start_year: int = 2011,
    *,
    end_date: date | None = None,
    timeout: int = 30,
) -> pd.DataFrame:
    """Baixa o fechamento ajustado e os eventos da TAEE11 pelo Yahoo Finance."""
    end_date = end_date or date.today()
    period1 = int(datetime(start_year, 1, 1, tzinfo=timezone.utc).timestamp())
    period2 = int(
        datetime.combine(end_date + timedelta(days=2), datetime.min.time(), timezone.utc)
        .timestamp()
    )
    response = requests.get(
        YAHOO_CHART_URL,
        params={
            "period1": period1,
            "period2": period2,
            "interval": "1d",
            "events": "div,splits",
        },
        timeout=timeout,
        headers={"User-Agent": "Mozilla/5.0"},
    )
    response.raise_for_status()
    payload = response.json()["chart"]
    if payload.get("error"):
        raise ValueError(f"Yahoo Finance retornou erro: {payload['error']}")
    result = payload.get("result")
    if not result:
        raise ValueError("Yahoo Finance não retornou preços para TAEE11.SA.")
    quote = result[0]
    adjusted = quote.get("indicators", {}).get("adjclose")
    if not adjusted:
        raise ValueError("A fonte não retornou fechamento ajustado para TAEE11.SA.")
    quote_prices = quote.get("indicators", {}).get("quote")
    if not quote_prices or quote_prices[0].get("close") is None:
        raise ValueError("A fonte não retornou fechamento bruto para TAEE11.SA.")
    dividend_events = quote.get("events", {}).get("dividends")
    if not isinstance(dividend_events, dict) or not dividend_events:
        raise ValueError("A fonte não retornou histórico de proventos para TAEE11.SA.")
    dividends: dict[pd.Timestamp, float] = {}
    for event_timestamp, event in dividend_events.items():
        event_date = pd.to_datetime(
            event.get("date", int(event_timestamp)), unit="s", utc=True
        ).tz_convert("America/Sao_Paulo").tz_localize(None).normalize()
        amount = pd.to_numeric(event.get("amount"), errors="coerce")
        if not np.isfinite(amount):
            raise ValueError("A fonte retornou um provento sem valor numérico.")
        dividends[event_date] = dividends.get(event_date, 0.0) + float(amount)
    frame = pd.DataFrame(
        {
            "date": pd.to_datetime(quote["timestamp"], unit="s", utc=True)
            .tz_convert("America/Sao_Paulo")
            .date,
            "adjusted_close": adjusted[0]["adjclose"],
            "close": quote_prices[0]["close"],
        }
    )
    frame["date"] = pd.to_datetime(frame["date"])
    frame["adjusted_close"] = pd.to_numeric(frame["adjusted_close"], errors="coerce")
    frame["close"] = pd.to_numeric(frame["close"], errors="coerce")
    frame["dividend_amount"] = frame["date"].map(dividends).fillna(0.0)
    return (
        frame.dropna(subset=["date", "adjusted_close", "close"])
        .drop_duplicates("date")
        .sort_values("date")
        .reset_index(drop=True)
    )


def build_labeled_dataset(
    fundamentals: pd.DataFrame,
    prices: pd.DataFrame,
    *,
    horizon_sessions: int = HORIZON_SESSIONS,
) -> pd.DataFrame:
    """Alinha cada ITR à primeira sessão após divulgação e calcula retorno futuro."""
    if horizon_sessions < 1:
        raise ValueError("horizon_sessions deve ser maior que zero")
    required_price_columns = {"date", "adjusted_close"}
    if not required_price_columns.issubset(prices.columns):
        raise ValueError(f"prices precisa conter {sorted(required_price_columns)}")

    price_data = prices.copy()
    price_data["date"] = pd.to_datetime(price_data["date"])
    price_data = (
        price_data.dropna(subset=["date", "adjusted_close"])
        .sort_values("date")
        .drop_duplicates("date")
        .reset_index(drop=True)
    )
    if "close" in price_data:
        price_data["close"] = pd.to_numeric(price_data["close"], errors="coerce")
    if "dividend_amount" in price_data:
        price_data["dividend_amount"] = pd.to_numeric(
            price_data["dividend_amount"], errors="coerce"
        )
    dates = price_data["date"].to_numpy(dtype="datetime64[ns]")
    close = price_data["adjusted_close"].to_numpy(dtype=float)

    rows: list[dict[str, object]] = []
    for filing in fundamentals.to_dict("records"):
        row = dict(filing)
        filing_date = pd.Timestamp(filing["filing_date"])
        if "close" in price_data and price_data["close"].notna().any():
            available_prices = price_data.loc[
                (price_data["date"] < filing_date)
                & price_data["close"].notna()
            ]
            if not available_prices.empty:
                reference = available_prices.iloc[-1]
                market_price = float(reference["close"])
                eps_on = pd.to_numeric(filing.get("basic_eps_on"), errors="coerce")
                eps_pn = pd.to_numeric(filing.get("basic_eps_pn"), errors="coerce")
                unit_eps = eps_on + 2 * eps_pn
                row["pe_annualized"] = (
                    market_price / (4 * unit_eps)
                    if market_price > 0 and np.isfinite(unit_eps) and unit_eps > 0
                    else np.nan
                )
                if "dividend_amount" in price_data:
                    window_start = filing_date - pd.Timedelta(days=365)
                    dividend_window = price_data.loc[
                        (price_data["date"] >= window_start)
                        & (price_data["date"] < filing_date),
                        "dividend_amount",
                    ]
                    row["dividend_yield_ttm"] = (
                        float(dividend_window.sum()) / market_price
                        if (
                            market_price > 0
                            and price_data["date"].min() <= window_start
                            and not dividend_window.empty
                            and dividend_window.notna().all()
                        )
                        else np.nan
                    )
                else:
                    row["dividend_yield_ttm"] = np.nan
                net_income_parent = pd.to_numeric(
                    filing.get("net_income_parent_quarter"), errors="coerce"
                )
                net_debt = pd.to_numeric(filing.get("net_debt"), errors="coerce")
                annualized_ebitda = pd.to_numeric(
                    filing.get("ebitda_annualized"), errors="coerce"
                )
                implied_units = (
                    net_income_parent / unit_eps
                    if np.isfinite(net_income_parent)
                    and np.isfinite(unit_eps)
                    and unit_eps != 0
                    else np.nan
                )
                enterprise_value = (
                    market_price * implied_units + net_debt
                    if market_price > 0
                    and np.isfinite(implied_units)
                    and implied_units > 0
                    and np.isfinite(net_debt)
                    else np.nan
                )
                row["ev_to_ebitda_annualized"] = (
                    enterprise_value / annualized_ebitda
                    if np.isfinite(enterprise_value)
                    and enterprise_value > 0
                    and np.isfinite(annualized_ebitda)
                    and annualized_ebitda > 0
                    else np.nan
                )
            else:
                row["pe_annualized"] = np.nan
                row["dividend_yield_ttm"] = np.nan
                row["ev_to_ebitda_annualized"] = np.nan
        else:
            row["pe_annualized"] = np.nan
            row["dividend_yield_ttm"] = np.nan
            row["ev_to_ebitda_annualized"] = np.nan

        available_after = pd.Timestamp(filing["filing_date"]) + pd.Timedelta(days=1)
        entry = int(np.searchsorted(dates, available_after.to_datetime64(), side="left"))
        exit_index = entry + horizon_sessions
        if entry >= len(price_data) or exit_index >= len(price_data):
            continue
        initial = close[entry]
        future = close[exit_index]
        if not np.isfinite(initial) or initial <= 0 or not np.isfinite(future):
            continue
        total_return = future / initial - 1
        rows.append(
            {
                **row,
                "price_start_date": price_data.loc[entry, "date"].date().isoformat(),
                "price_end_date": price_data.loc[exit_index, "date"].date().isoformat(),
                "total_return_next_quarter": total_return,
                "target_up": int(total_return > 0),
            }
        )

    if not rows:
        raise ValueError("Não há observações com horizonte futuro completo.")
    dataset = pd.DataFrame(rows)
    return dataset.sort_values("filing_date").reset_index(drop=True)


def prepare_dataset(
    start_year: int = 2011,
    end_year: int | None = None,
    *,
    horizon_sessions: int = HORIZON_SESSIONS,
) -> pd.DataFrame:
    """Executa a coleta e produz a base final pronta para EDA e modelagem."""
    end_year = end_year or date.today().year
    fundamentals = collect_fundamentals(start_year, end_year)
    prices = download_adjusted_prices(start_year)
    return build_labeled_dataset(
        fundamentals, prices, horizon_sessions=horizon_sessions
    )
