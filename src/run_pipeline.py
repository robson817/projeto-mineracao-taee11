"""Executa coleta, ETL e avaliação da modelagem."""

from __future__ import annotations

import argparse
from pathlib import Path

from src.data_pipeline import CORE_FEATURE_COLUMNS, FEATURE_COLUMNS, prepare_dataset
from src.modeling import evaluate_models, write_model_results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start-year", type=int, default=2011)
    parser.add_argument("--end-year", type=int)
    parser.add_argument("--horizon-sessions", type=int, default=63)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    data_dir = root / "data" / "processed"
    results_dir = root / "resultados"
    data_dir.mkdir(parents=True, exist_ok=True)

    dataset = prepare_dataset(
        args.start_year,
        args.end_year,
        horizon_sessions=args.horizon_sessions,
    )
    dataset.to_csv(data_dir / "taee11_quarterly.csv", index=False)
    current_feature_results = evaluate_models(
        dataset,
        feature_columns=CORE_FEATURE_COLUMNS,
    )
    results = evaluate_models(dataset)
    feature_set_comparison = {
        "current_six": {
            "feature_columns": current_feature_results["feature_columns"],
            "selected_model": current_feature_results["selected_model"],
            "cv_f1_mean": current_feature_results["cv_f1_mean"],
        },
        "extended_ten": {
            "feature_columns": FEATURE_COLUMNS,
            "selected_model": results["selected_model"],
            "cv_f1_mean": results["cv_f1_mean"],
        },
    }
    results["feature_set_comparison"] = feature_set_comparison
    write_model_results(results, results_dir)
    print(f"Base salva: {data_dir / 'taee11_quarterly.csv'}")
    print(f"Observações: {results['n_observations']}")
    print(f"Treino/teste: {results['n_train']}/{results['n_test']}")
    print(f"Modelo escolhido na validação temporal: {results['selected_model']}")
    print("F1 médio temporal por conjunto de indicadores:")
    for name, comparison in feature_set_comparison.items():
        print(f"  {name}: {comparison['cv_f1_mean']}")
    print("Métricas no bloco final:")
    for name, metrics in results["test_metrics"].items():
        print(f"  {name}: {metrics}")
    print(f"Resultados salvos em: {results_dir}")


if __name__ == "__main__":
    main()
