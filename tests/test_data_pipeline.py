import unittest

import pandas as pd

from src.data_pipeline import _get_per_share_value, _get_value, build_labeled_dataset


class BuildLabeledDatasetTests(unittest.TestCase):
    def test_financial_value_is_converted_to_millions_of_reais(self):
        frame = pd.DataFrame(
            [
                {
                    "DT_REFER": "2024-03-31",
                    "VERSAO": "1",
                    "CD_CONTA": "1",
                    "DT_FIM_EXERC": "2024-03-31",
                    "GRUPO_DFP": "DF Consolidado - Balanço Patrimonial Ativo",
                    "ORDEM_EXERC": "ÚLTIMO",
                    "MOEDA": "REAL",
                    "ESCALA_MOEDA": "MIL",
                    "VL_CONTA": "2500",
                }
            ]
        )

        value = _get_value(frame, "1", "2024-03-31", "1")

        self.assertEqual(value, 2.5)

    def test_per_share_value_is_not_scaled_to_millions(self):
        frame = pd.DataFrame(
            [
                {
                    "DT_REFER": "2024-06-30",
                    "VERSAO": "1",
                    "CD_CONTA": "3.99.01.01",
                    "DT_FIM_EXERC": "2024-06-30",
                    "DT_INI_EXERC": "2024-04-01",
                    "GRUPO_DFP": "DF Consolidado - Demonstração do Resultado",
                    "ORDEM_EXERC": "ÚLTIMO",
                    "MOEDA": "REAL",
                    "ESCALA_MOEDA": "MIL",
                    "VL_CONTA": "0.54876",
                }
            ]
        )

        value = _get_per_share_value(
            frame,
            "3.99.01.01",
            "2024-06-30",
            "1",
            income_start="2024-04-01",
        )

        self.assertAlmostEqual(value, 0.54876)

    def test_market_features_use_only_information_before_filing_date(self):
        filing_date = pd.Timestamp("2024-04-15")
        fundamentals = pd.DataFrame(
            [
                {
                    "financial_period": "2024-03-31",
                    "filing_date": filing_date.date().isoformat(),
                    "basic_eps_on": 0.5,
                    "basic_eps_pn": 0.5,
                    "net_income_parent_quarter": 150.0,
                    "net_debt": 300.0,
                    "ebitda_annualized": 100.0,
                    "net_debt_to_ebitda": 2.0,
                }
            ]
        )
        dates = pd.bdate_range("2023-04-10", "2024-07-15")
        prices = pd.DataFrame(
            {
                "date": dates,
                "adjusted_close": [100.0] * len(dates),
                "close": [30.0] * len(dates),
                "dividend_amount": [0.0] * len(dates),
            }
        )
        prices.loc[prices["date"].eq("2023-04-14"), "dividend_amount"] = 20.0
        prices.loc[prices["date"].eq("2023-04-20"), "dividend_amount"] = 0.2
        prices.loc[prices["date"].eq("2024-04-12"), "dividend_amount"] = 0.5
        prices.loc[prices["date"].eq(filing_date), "close"] = 60.0
        prices.loc[prices["date"].eq(filing_date), "dividend_amount"] = 10.0

        result = build_labeled_dataset(fundamentals, prices)

        self.assertAlmostEqual(result.loc[0, "pe_annualized"], 5.0)
        self.assertAlmostEqual(result.loc[0, "dividend_yield_ttm"], 0.7 / 30.0)
        self.assertAlmostEqual(result.loc[0, "ev_to_ebitda_annualized"], 33.0)
        self.assertEqual(result.loc[0, "net_debt_to_ebitda"], 2.0)
        self.assertEqual(result.loc[0, "price_start_date"], "2024-04-16")

    def test_target_uses_first_session_after_filing_and_adjusted_future_price(self):
        fundamentals = pd.DataFrame(
            [
                {
                    "financial_period": "2024-03-31",
                    "filing_date": "2024-04-15",
                    "current_ratio": 1.5,
                }
            ]
        )
        dates = pd.bdate_range("2024-04-15", periods=66)
        prices = pd.DataFrame(
            {"date": dates, "adjusted_close": [100.0] * 64 + [110.0, 110.0]}
        )

        result = build_labeled_dataset(fundamentals, prices, horizon_sessions=63)

        self.assertEqual(
            result.loc[0, "price_start_date"], dates[1].date().isoformat()
        )
        self.assertEqual(result.loc[0, "price_end_date"], dates[64].date().isoformat())
        self.assertAlmostEqual(result.loc[0, "total_return_next_quarter"], 0.10)
        self.assertEqual(result.loc[0, "target_up"], 1)

    def test_target_marks_zero_return_as_not_up(self):
        fundamentals = pd.DataFrame(
            [{"financial_period": "2024-03-31", "filing_date": "2024-04-15"}]
        )
        dates = pd.bdate_range("2024-04-16", periods=64)
        prices = pd.DataFrame({"date": dates, "adjusted_close": [100.0] * len(dates)})

        result = build_labeled_dataset(fundamentals, prices, horizon_sessions=63)

        self.assertEqual(result.loc[0, "total_return_next_quarter"], 0)
        self.assertEqual(result.loc[0, "target_up"], 0)

    def test_target_drops_filings_without_complete_future_horizon(self):
        fundamentals = pd.DataFrame(
            [{"financial_period": "2024-03-31", "filing_date": "2024-04-15"}]
        )
        prices = pd.DataFrame(
            {
                "date": pd.bdate_range("2024-04-16", periods=10),
                "adjusted_close": [100.0] * 10,
            }
        )

        with self.assertRaisesRegex(ValueError, "horizonte futuro"):
            build_labeled_dataset(fundamentals, prices, horizon_sessions=63)


if __name__ == "__main__":
    unittest.main()
