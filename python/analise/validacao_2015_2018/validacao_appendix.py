"""Run: python validacao_appendix.py 'Appendix Valida Real Deal.xlsx' output_dir"""
import argparse
import json
from pathlib import Path

import catboost
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
import xgboost
from catboost import CatBoostClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, confusion_matrix, roc_auc_score
from sklearn.model_selection import GridSearchCV, StratifiedGroupKFold
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

SEED = 42

def cohort(path):
    source = pd.read_excel(path, sheet_name="Form Responses 1")
    year = pd.to_datetime(source["Timestamp"], errors="coerce").dt.year
    y = source["Desfecho Sim/Não"].map({"sim": 1, "não": 0})
    groups = source["Prontuário (local)"].astype(str).str.strip()
    x = pd.DataFrame({
        "idade": source["Idade"],
        "masculino": source["Sexo"].map({"masculino": 1, "feminino": 0}),
        "migracao": source["Migração da dor"].map({"sim": 1, "não": 0}),
        "blumberg": source["Blumberg"].map({"sim": 1, "não": 0}),
        "log_dias": np.log(source["Dias com sintomas"]),
        "log_leucocitos": np.log(source.iloc[:, 14]),
    })
    available = y.notna() & np.isfinite(x).all(axis=1)
    develop = available & year.between(2015, 2017)
    test = available & year.eq(2018)
    overlap = groups.isin(groups[test])
    train = develop & ~overlap
    print(json.dumps({
        "total": len(source), "sem_desfecho": int(y.isna().sum()),
        "treino_excluido_por_sobreposicao": int((develop & overlap).sum()),
        "treino": int(train.sum()), "teste": int(test.sum()),
        "positivos_treino": int(y[train].sum()), "positivos_teste": int(y[test].sum()),
    }))
    return (x[train], y[train].astype(int), groups[train]), (x[test], y[test].astype(int))

def folds(n):
    return StratifiedGroupKFold(n_splits=n, shuffle=True, random_state=SEED)

def models():
    return {
        "Regressão logística": (make_pipeline(StandardScaler(), LogisticRegression(C=1)), {}),
        "Rede neural (MLP)": (
            make_pipeline(StandardScaler(), MLPClassifier(random_state=SEED, max_iter=1500, solver="lbfgs")),
            {"mlpclassifier__hidden_layer_sizes": [(4,), (8,), (16,), (8, 4)],
             "mlpclassifier__activation": ["tanh", "relu"], "mlpclassifier__alpha": [1, 10, 50]}),
        "CatBoost": (CatBoostClassifier(verbose=False, allow_writing_files=False, thread_count=1, random_seed=SEED),
                     {"depth": [2, 4, 6], "iterations": [100, 250], "learning_rate": [0.03, 0.1]}),
        "XGBoost": (XGBClassifier(n_jobs=1, random_state=SEED, eval_metric="logloss"),
                    {"max_depth": [2, 3, 5], "n_estimators": [100, 250], "learning_rate": [0.03, 0.1]}),
        "Random Forest": (RandomForestClassifier(n_estimators=250, n_jobs=1, random_state=SEED),
                          {"max_depth": [3, 6, None], "min_samples_leaf": [3, 8, 15],
                           "max_features": ["sqrt", 1.0]}),
    }

def metrics(y, p):
    tn, fp, fn, tp = confusion_matrix(y, p >= 0.5, labels=[0, 1]).ravel().tolist()
    return dict(auc=roc_auc_score(y, p), ap=average_precision_score(y, p),
                brier=brier_score_loss(y, p), sens=tp/(tp+fn), esp=tn/(tn+fp),
                acc=(tn+tp)/len(y), matriz=[[tn, fp], [fn, tp]])

def evaluation(train, test):
    x, y, groups = train
    xt, yt = test
    outer = list(folds(5).split(x, y, groups))
    results = {}
    for name, (estimator, grid) in models().items():
        def search(n):
            return GridSearchCV(estimator, grid, scoring="roc_auc", cv=folds(n), n_jobs=2, error_score="raise")
        oof = np.full(len(y), np.nan)
        auc = []
        for a, b in outer:
            fit = search(4).fit(x.iloc[a], y.iloc[a], groups=groups.iloc[a])
            oof[b] = fit.predict_proba(x.iloc[b])[:, 1]
            auc.append(roc_auc_score(y.iloc[b], oof[b]))
        assert np.isfinite(oof).all()
        fit = search(5).fit(x, y, groups=groups)
        results[name] = dict(cv=metrics(y, oof), auc_folds=auc,
                             media=float(np.mean(auc)), dp=float(np.std(auc, ddof=1)),
                             teste=metrics(yt, fit.predict_proba(xt)[:, 1]), ajustes=fit.best_params_)
        print(name, round(results[name]["media"], 3), round(results[name]["teste"]["auc"], 3), flush=True)
    return results

def plot(results, dest):
    fig, axes = plt.subplots(2, 3, figsize=(10, 7.6), layout="constrained")
    fig.suptitle("Appendix | Matrizes de confusão no teste temporal de 2018",
                 fontsize=15, weight="bold")
    for ax, (label, result) in zip(axes.flat, results.items()):
        cells = np.asarray(result["teste"]["matriz"])
        ax.imshow(cells, cmap="Blues", vmin=0, vmax=99)
        ax.set_title(label, weight="bold")
        ax.set(xticks=[0, 1], xticklabels=["Não", "Sim"], yticks=[0, 1],
               yticklabels=["Não", "Sim"], xlabel="Predito", ylabel="Observado")
        for (i, j), count in np.ndenumerate(cells):
            ax.text(j, i, str(count), ha="center", va="center",
                    color="white" if count > 60 else "#13294b", fontsize=16, weight="bold")
    axes.flat[-1].axis("off")
    axes.flat[-1].text(0.07, 0.75, "178 registros\n99 positivos · 79 negativos\nLimiar de classificação: 0,50",
                      transform=axes.flat[-1].transAxes, va="top", linespacing=1.7)
    fig.savefig(dest, dpi=180)
    plt.close(fig)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("planilha", type=Path)
    parser.add_argument("saida", type=Path)
    args = parser.parse_args()
    args.saida.mkdir(parents=True, exist_ok=True)
    results = evaluation(*cohort(args.planilha))
    versions = {"scikit-learn": sklearn.__version__, "catboost": catboost.__version__, "xgboost": xgboost.__version__}
    (args.saida / "metricas.json").write_text(json.dumps({"versoes": versions, "modelos": results},
                                                        ensure_ascii=False, indent=2), encoding="utf-8")
    plot(results, args.saida / "Appendix_Matrizes_Confusao.png")

if __name__ == "__main__":
    main()
