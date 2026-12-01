"""Modelagem temporal para o projeto de classificação da TAEE11."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

from .data_pipeline import FEATURE_COLUMNS


def _models() -> dict[str, Pipeline | DummyClassifier]:
    return {
        "baseline_majoritaria": DummyClassifier(strategy="prior"),
        "regressao_logistica": Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                (
                    "classifier",
                    LogisticRegression(
                        class_weight="balanced", max_iter=2000, random_state=42
                    ),
                ),
            ]
        ),
        "arvore_decisao": Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                (
                    "classifier",
                    DecisionTreeClassifier(
                        max_depth=2,
                        min_samples_leaf=3,
                        class_weight="balanced",
                        random_state=42,
                    ),
                ),
            ]
        ),
    }


def _classification_metrics(y_true: pd.Series, y_pred: np.ndarray) -> dict[str, float]:
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)),
        "precision_alta": float(
            precision_score(y_true, y_pred, zero_division=0, pos_label=1)
        ),
        "recall_alta": float(recall_score(y_true, y_pred, zero_division=0, pos_label=1)),
        "f1_alta": float(f1_score(y_true, y_pred, zero_division=0, pos_label=1)),
    }


def evaluate_models(
    dataset: pd.DataFrame,
    *,
    feature_columns: Sequence[str] | None = None,
    test_fraction: float = 0.2,
    n_splits: int = 3,
) -> dict[str, object]:
    """Compara modelos em validação temporal e avalia no bloco final separado."""
    if not 0 < test_fraction < 0.5:
        raise ValueError("test_fraction deve estar entre 0 e 0.5")
    selected_features = (
        list(FEATURE_COLUMNS) if feature_columns is None else list(feature_columns)
    )
    if not selected_features:
        raise ValueError("feature_columns não pode estar vazio.")
    missing = set(selected_features + ["target_up", "filing_date"]) - set(
        dataset.columns
    )
    if missing:
        raise ValueError(f"Colunas ausentes na base: {sorted(missing)}")
    ordered = dataset.sort_values("filing_date").reset_index(drop=True)
    if len(ordered) < 12:
        raise ValueError(
            f"São necessárias ao menos 12 observações; a base tem {len(ordered)}."
        )
    X = ordered[selected_features].apply(pd.to_numeric, errors="coerce")
    y = ordered["target_up"].astype(int)
    split_at = int(len(ordered) * (1 - test_fraction))
    test_start = pd.Timestamp(ordered.loc[split_at, "price_start_date"])
    train_mask = (
        pd.to_datetime(ordered.loc[: split_at - 1, "price_end_date"]) < test_start
    ).to_numpy()
    train_indices = np.flatnonzero(train_mask)
    test_indices = np.arange(split_at, len(ordered))
    X_train, X_test = X.iloc[train_indices], X.iloc[test_indices]
    y_train, y_test = y.iloc[train_indices], y.iloc[test_indices]
    if len(X_train) < 8:
        raise ValueError(
            "Após remover observações cujo horizonte invade o teste, restam "
            f"apenas {len(X_train)} exemplos de treino."
        )
    if y_train.nunique() < 2:
        raise ValueError("O bloco de treino contém apenas uma classe.")

    models = _models()
    splitter = TimeSeriesSplit(n_splits=min(n_splits, max(2, len(X_train) // 5)))
    cv_scores: dict[str, list[float]] = {name: [] for name in models}
    for train_idx, valid_idx in splitter.split(X_train):
        validation_start = pd.Timestamp(
            ordered.iloc[train_indices[valid_idx[0]]]["price_start_date"]
        )
        purged_train_idx = train_idx[
            pd.to_datetime(
                ordered.iloc[train_indices[train_idx]]["price_end_date"]
            ).to_numpy()
            < validation_start
        ]
        y_fold_train = y_train.iloc[purged_train_idx]
        if y_fold_train.nunique() < 2:
            continue
        for name in models:
            model = _models()[name]
            model.fit(X_train.iloc[purged_train_idx], y_fold_train)
            prediction = model.predict(X_train.iloc[valid_idx])
            cv_scores[name].append(
                float(f1_score(y_train.iloc[valid_idx], prediction, zero_division=0))
            )

    available = {
        name: float(np.mean(scores)) for name, scores in cv_scores.items() if scores
    }
    if not available:
        raise ValueError(
            "Não foi possível calcular validação temporal: os folds iniciais não "
            "contêm as duas classes."
        )
    best_model_name = max(available, key=available.get)

    test_metrics: dict[str, dict[str, float]] = {}
    predictions: dict[str, np.ndarray] = {}
    probabilities: dict[str, np.ndarray] = {}
    confusion_matrices: dict[str, list[list[int]]] = {}
    for name in models:
        model = _models()[name]
        model.fit(X_train, y_train)
        pred = model.predict(X_test)
        predictions[name] = pred
        test_metrics[name] = _classification_metrics(y_test, pred)
        confusion_matrices[name] = confusion_matrix(
            y_test, pred, labels=[0, 1]
        ).tolist()
        if hasattr(model, "predict_proba"):
            probabilities[name] = model.predict_proba(X_test)[:, 1]

    selected = best_model_name
    test_predictions = pd.DataFrame(
        {
            "filing_date": ordered.loc[X_test.index, "filing_date"].to_numpy(),
            "target_real": y_test.to_numpy(),
            "target_previsto": predictions[selected],
            "probabilidade_alta": probabilities.get(
                selected, predictions[selected].astype(float)
            ),
        }
    )
    return {
        "n_observations": len(ordered),
        "feature_columns": selected_features,
        "n_train": len(X_train),
        "n_test": len(X_test),
        "class_counts": y.value_counts().sort_index().to_dict(),
        "train_class_counts": y_train.value_counts().sort_index().to_dict(),
        "test_class_counts": y_test.value_counts().sort_index().to_dict(),
        "cv_f1_mean": available,
        "cv_f1_by_fold": cv_scores,
        "selected_model": selected,
        "test_metrics": test_metrics,
        "confusion_matrices": confusion_matrices,
        "test_predictions": test_predictions,
    }


def write_model_results(results: dict[str, object], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    summary = {key: value for key, value in results.items() if key != "test_predictions"}
    (output_dir / "model_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    results["test_predictions"].to_csv(
        output_dir / "test_predictions.csv", index=False
    )
