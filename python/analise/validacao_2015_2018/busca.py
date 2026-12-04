"""Nested CV and temporal comparison of Appendix feature-based models."""
import argparse
import json
from pathlib import Path

from sklearn.model_selection import ParameterSampler, RandomizedSearchCV
from validacao_appendix import SEED, cohort, folds, metrics, models, np, roc_auc_score

SPACES = {
    "Rede neural (MLP)": {
        "mlpclassifier__hidden_layer_sizes": [(4,), (8,), (16,), (32,), (8, 4), (16, 8), (16, 8, 4)],
        "mlpclassifier__activation": ["relu", "tanh", "logistic"],
        "mlpclassifier__alpha": [0.01, 0.1, 1, 5, 10, 25, 50, 100],
    },
    "CatBoost": {
        "depth": [2, 3, 4, 5, 6], "iterations": [80, 150, 250, 350],
        "learning_rate": [0.025, 0.05, 0.1, 0.2], "l2_leaf_reg": [1, 3, 8, 15],
        "random_strength": [0, 0.5, 1],
    },
    "XGBoost": {
        "max_depth": [1, 2, 3, 4, 5], "n_estimators": [80, 150, 250, 350],
        "learning_rate": [0.025, 0.05, 0.1, 0.2], "min_child_weight": [1, 3, 6],
        "subsample": [0.7, 0.85, 1.0], "colsample_bytree": [0.75, 1.0], "reg_lambda": [1, 5, 10],
    },
    "Random Forest": {
        "max_depth": [2, 3, 5, 7, 10, None], "n_estimators": [120, 250, 400],
        "min_samples_leaf": [2, 4, 8, 12, 18], "min_samples_split": [2, 8, 16],
        "max_features": ["sqrt", 0.67, 1.0], "criterion": ["gini", "entropy"],
    },
    "Regressão logística": {"logisticregression__C": [0.01, 0.03, 0.1, 0.3, 1, 3, 10, 30]},
}

def candidates(name, original_grid):
    from sklearn.model_selection import ParameterGrid
    original = list(ParameterGrid(original_grid)) if original_grid else []
    additions = list(ParameterSampler(SPACES[name], n_iter=32 if original else 8, random_state=SEED))
    settings = {tuple(sorted(p.items())): p for p in original + additions}
    return [{key: [value] for key, value in p.items()} for p in settings.values()]

def evaluate(train, test, output):
    import pandas as pd
    xd, yd, gd = train
    xt, yt, gt = test
    x, y, groups = (pd.concat(items, ignore_index=True) for items in ((xd, xt), (yd, yt), (gd, gt)))
    splits = list(folds(5).split(x, y, groups))
    seen = np.zeros(len(y), dtype=int)
    for fit_idx, test_idx in splits:
        assert set(groups.iloc[fit_idx]).isdisjoint(groups.iloc[test_idx])
        seen[test_idx] += 1
    assert (seen == 1).all()
    results = {}
    for name, (estimator, grid) in models().items():
        options = candidates(name, grid)
        def search(n):
            return RandomizedSearchCV(estimator, options, n_iter=len(options), scoring="roc_auc",
                                      cv=folds(n), n_jobs=3, error_score="raise", random_state=SEED)
        predictions, aucs = np.full(len(y), np.nan), []
        for fit_idx, test_idx in splits:
            fit = search(4).fit(x.iloc[fit_idx], y.iloc[fit_idx], groups=groups.iloc[fit_idx])
            p = fit.predict_proba(x.iloc[test_idx])[:, 1]
            predictions[test_idx] = p
            aucs.append(roc_auc_score(y.iloc[test_idx], p))
        assert np.isfinite(predictions).all()
        temporal = search(5).fit(xd, yd, groups=gd)
        results[name] = dict(configuracoes=len(options), oof=metrics(y, predictions), folds=aucs,
                             auc_media=float(np.mean(aucs)), temporal=metrics(yt, temporal.predict_proba(xt)[:, 1]),
                             ajustes_temporais=temporal.best_params_)
        (output / "metricas.json").write_text(json.dumps(results, indent=2, ensure_ascii=False))
        print(name, results[name], flush=True)

def main():
    from validacao_appendix import pd
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("planilha", type=Path)
    parser.add_argument("saida", type=Path)
    args = parser.parse_args()
    train, (xt, yt) = cohort(args.planilha)
    source = pd.read_excel(args.planilha, sheet_name="Form Responses 1")
    gt = source.loc[xt.index, "Prontuário (local)"].astype(str).str.strip()
    assert set(train[2]).isdisjoint(gt)
    args.saida.mkdir(exist_ok=True, parents=True)
    evaluate(train, (xt, yt, gt), args.saida)

if __name__ == "__main__":
    main()
