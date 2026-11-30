"""Experimento retrospectivo. Gera somente resultados agregados e coeficientes."""

import argparse
import hashlib
import io
import json
import math
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np
import openpyxl
import scipy
import sklearn
from scipy.optimize import brentq, root
from scipy.special import expit, logit
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, confusion_matrix, roc_auc_score, roc_curve
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


SEED = 26112026
TEST_YEAR = 2018
TRAIN_YEARS = (2015, 2016, 2017)
BOOTSTRAPS = 3000
COLS = (4, 6, 8, 10, 12, 14)
FEATURES = ("idade_anos", "sexo_masculino", "migracao_dor", "blumberg",
            "dias_sintomas", "leucocitos_primeiro_hemograma")


def normalized(value):
    if value is None:
        return ""
    value = unicodedata.normalize("NFKD", str(value).strip().casefold())
    return "".join(c for c in value if not unicodedata.combining(c))


def patient_key(value):
    """Preserva o dígito após a barra, quando disponível."""
    value = re.sub(r"\s+", "", normalized(value))
    value = re.sub(r"\.0+$", "", value)
    return value if re.fullmatch(r"\d+(?:/\d+)?", value) else None


def read_predictors(row):
    age, sex, migration, blumberg, days, leukocytes = [row[i] for i in COLS]
    cat = {"sim": 1, "nao": 0}
    sex = {"masculino": 1, "feminino": 0}.get(normalized(sex))
    migration, blumberg = cat.get(normalized(migration)), cat.get(normalized(blumberg))
    numbers = (age, days, leukocytes)
    if any(not isinstance(n, (int, float)) or not math.isfinite(n) for n in numbers):
        return None
    if age < 0 or min(days, leukocytes) <= 0 or None in (sex, migration, blumberg):
        return None
    return age, sex, migration, blumberg, days, leukocytes


def read_workbook(path):
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True, keep_links=False)
    try:
        if "Form Responses 1" not in workbook:
            raise ValueError("A planilha precisa conter a aba Form Responses 1.")
        form = iter(workbook["Form Responses 1"].values)
        header = next(form, ())
        expected_positions = {
            0: "timestamp", 3: "prontuario (local)", 4: "idade", 6: "sexo",
            8: "migracao da dor", 10: "blumberg", 12: "dias com sintomas",
            14: "leucograma", 19: "desfecho sim/nao",
        }
        if len(header) <= max(expected_positions) or any(
            not normalized(header[i]).startswith(name) for i, name in expected_positions.items()
        ):
            raise ValueError("A estrutura da aba Form Responses 1 mudou.")
        coded_counts, exclusions = Counter(), Counter()
        source_ids, labeled_ids = Counter(), Counter()
        registers = defaultdict(list)
        total = 0
        for row in form:
            row = row + (None,) * (23 - len(row))
            timestamp, key = row[0], patient_key(row[3])
            predictors = read_predictors(row)
            outcome = {"sim": 1, "nao": 0}.get(normalized(row[19]))
            if all(row[i] is None for i in (0, 3, 19, *COLS)):
                continue
            total += 1
            if key:
                source_ids[key] += 1
            if outcome is None:
                exclusions["sem_desfecho_binario"] += 1
                continue
            coded_counts[str(outcome)] += 1
            if key:
                labeled_ids[key] += 1
            if not key:
                exclusions["sem_chave_de_prontuario"] += 1
            elif predictors is None:
                exclusions["preditores_ausentes_ou_invalidos"] += 1
            elif not isinstance(timestamp, datetime):
                exclusions["sem_data_utilizavel"] += 1
            elif timestamp.year not in (*TRAIN_YEARS, TEST_YEAR):
                exclusions["fora_da_janela"] += 1
            else:
                registers[key].append((timestamp, predictors, outcome))

        sheet_rows = workbook["Sheet1"].iter_rows(min_row=2, values_only=True) if "Sheet1" in workbook else None
        sheet_keys = {
            parsed for row in sheet_rows
            if len(row) > 1 and (parsed := patient_key(row[1]))
        } if sheet_rows is not None else None
        # Se duas representações da mesma chave coexistirem, exclui ambas
        # conservadoramente, evitando que o mesmo paciente apareça nos dois períodos.
        compact_keys = defaultdict(set)
        for key in registers:
            base, _, suffix = key.partition("/")
            compact_keys[(base.lstrip("0") + suffix)].add(key)
        ambiguous_keys = set().union(*(keys for keys in compact_keys.values() if len(keys) > 1))
        for key in registers:
            base, slash, _ = key.partition("/")
            if slash and base in registers:
                ambiguous_keys.update((key, base))

        clean = []
        for key, records in registers.items():
            signatures = {(x, y) for _, x, y in records}
            if key in ambiguous_keys or len(signatures) > 1:
                exclusions["prontuario_ambiguo"] += len(records)
                continue
            exclusions["repeticao_identica"] += len(records) - 1
            clean.append((key, *min(records)))

        assert total == sum(exclusions.values()) + len(clean)
        assert len({row[0] for row in clean}) == len(clean)
        train_keys = {key for key, t, _, _ in clean if t.year in TRAIN_YEARS}
        test_keys = {key for key, t, _, _ in clean if t.year == TEST_YEAR}
        assert not train_keys & test_keys
        return clean, {
            "registros_aba_principal": total,
            "com_desfecho_binario": sum(coded_counts.values()),
            "desfechos_antes_dos_filtros": dict(sorted(coded_counts.items())),
            "grupos_de_prontuarios_repetidos": sum(count > 1 for count in source_ids.values()),
            "grupos_repetidos_com_mais_de_um_rotulo": sum(count > 1 for count in labeled_ids.values()),
            "prontuarios_compartilhados_com_sheet1": len(source_ids.keys() & sheet_keys) if sheet_keys is not None else None,
            "exclusoes": {k: v for k, v in sorted(exclusions.items()) if v},
        }
    finally:
        workbook.close()


def transform(x):
    result = np.array(x, dtype=float, copy=True)
    result[:, 4:] = np.log(result[:, 4:])
    return result


def wilson(numerator, denominator):
    proportion = numerator / denominator
    z = 1.959963984540054
    scale = 1 + z * z / denominator
    center = (proportion + z * z / (2 * denominator)) / scale
    margin = (z / scale) * math.sqrt(
        proportion * (1 - proportion) / denominator + z * z / (4 * denominator ** 2)
    )
    return [max(0, center - margin), min(1, center + margin)]


def calibration(y, probabilities):
    scores = logit(np.clip(probabilities, 1e-8, 1 - 1e-8))
    intercept = brentq(lambda a: (expit(a + scores) - y).mean(), -50, 50)
    design = np.column_stack((np.ones(len(scores)), scores))
    solution = root(lambda b: design.T @ (expit(design @ b) - y), np.array([0., 1.]))
    slope = float(solution.x[1]) if solution.success and np.ptp(scores) > 0 else None
    bins = np.array_split(np.argsort(probabilities, kind="stable"), 5)
    return {
        "probabilidade_media": float(probabilities.mean()),
        "prevalencia_observada": float(y.mean()),
        "intercepto_com_inclinacao_fixa_1": float(intercept),
        "inclinacao": slope,
        "quintis": [
            {"n": len(i), "predita": float(probabilities[i].mean()),
             "observada": float(y[i].mean())}
            for i in bins
        ],
    }


def evaluate(y, probabilities, with_threshold=True):
    stats = {
        "auroc": float(roc_auc_score(y, probabilities)),
        "brier": float(brier_score_loss(y, probabilities)),
        "probabilidade_media": float(probabilities.mean()),
    }
    if with_threshold:
        tn, fp, fn, tp = (int(v) for v in confusion_matrix(y, probabilities >= 0.5, labels=[0, 1]).ravel())
        stats.update({
            "vn": tn, "fp": fp, "fn": fn, "vp": tp,
            "sensibilidade": tp / (tp + fn), "especificidade": tn / (tn + fp),
            "ic95_sensibilidade_wilson": wilson(tp, tp + fn),
            "ic95_especificidade_wilson": wilson(tn, tn + fp),
        })
    return stats


def bootstrap_intervals(y, probabilities):
    rng = np.random.default_rng(SEED)
    classes = [np.flatnonzero(y == label) for label in (0, 1)]
    aucs = {model: [] for model in probabilities}
    briers = {model: [] for model in probabilities}
    for _ in range(BOOTSTRAPS):
        sample = np.concatenate([rng.choice(group, size=len(group), replace=True) for group in classes])
        for name, pred in probabilities.items():
            aucs[name].append(roc_auc_score(y[sample], pred[sample]))
            briers[name].append(brier_score_loss(y[sample], pred[sample]))
    intervals = {
        name: {"ic95_auroc": np.quantile(aucs[name], [.025, .975]).tolist(),
               "ic95_brier": np.quantile(briers[name], [.025, .975]).tolist()}
        for name in probabilities
    }
    diff = np.array(aucs["regressao_logistica"]) - np.array(aucs["random_forest"])
    return intervals, np.quantile(diff, [.025, .975]).tolist()


def plot(y, probabilities, logistic_calibration, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False,
        "axes.spines.right": False, "axes.labelcolor": "#20344a", "text.color": "#20344a",
        "xtick.color": "#536475", "ytick.color": "#536475",
    })
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.3, 3.38), layout="constrained")
    color = "#006a63"
    ax1.plot([0, 1], [0, 1], "--", color="#9ba9b6", linewidth=1)
    for name, label, line in [
        ("regressao_logistica", "Regressão logística", color),
        ("random_forest", "Random Forest", "#335e9b"),
    ]:
        fp, tp, _ = roc_curve(y, probabilities[name])
        ax1.step(fp, tp, where="post", color=line, label=label, linewidth=1.8)
    ax1.set(xlabel="Taxa de falsos positivos", ylabel="Sensibilidade",
            title="Discriminação (ROC)", xlim=(0, 1), ylim=(0, 1.02))
    ax1.legend(loc="lower right", frameon=False, fontsize=8)
    ax2.plot([0, 1], [0, 1], "--", color="#9ba9b6", linewidth=1, label="Calibração perfeita")
    bins = logistic_calibration["quintis"]
    ax2.plot([b["predita"] for b in bins], [b["observada"] for b in bins], "o-",
             color=color, linewidth=1.5, markersize=5, label="Regressão logística")
    ax2.set(xlabel="Probabilidade média estimada", ylabel="Proporção observada",
            title="Calibração em cinco grupos", xlim=(0, 1), ylim=(0, 1.02))
    ax2.legend(loc="lower right", frameon=False, fontsize=8)
    for ax in (ax1, ax2):
        ax.grid(color="#e3eaef", linewidth=.6)
        ax.set_axisbelow(True)
    try:
        fig.savefig(output, format="png", dpi=190, facecolor="white")
    finally:
        plt.close(fig)


def run_analysis(workbook_path, chart_output=None, report_progress=None):
    def progress(percent, message):
        if report_progress is not None:
            report_progress(percent, message)

    progress(10, "Lendo e auditando a planilha…")
    source = Path(workbook_path).read_bytes()
    records, audit = read_workbook(io.BytesIO(source))
    years = np.array([time.year for _, time, _, _ in records])
    raw = np.array([row for _, _, row, _ in records])
    y = np.array([label for _, _, _, label in records])
    train = np.isin(years, TRAIN_YEARS)
    test = years == TEST_YEAR
    assert train.sum() + test.sum() == len(y)
    if set(y[train]) != {0, 1} or set(y[test]) != {0, 1}:
        raise ValueError("O treino (2015 a 2017) e o teste (2018) precisam de desfechos 'sim' e 'não'.")
    progress(30, "Treinando regressão logística e Random Forest…")
    transformed = transform(raw)
    logistic = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, l1_ratio=0.0, max_iter=2000))
    forest = RandomForestClassifier(n_estimators=500, max_depth=3, min_samples_leaf=12,
                                    random_state=SEED, n_jobs=1)
    logistic.fit(transformed[train], y[train])
    forest.fit(raw[train], y[train])
    y_test = y[test]
    predictions = {
        "regressao_logistica": logistic.predict_proba(transformed[test])[:, 1],
        "random_forest": forest.predict_proba(raw[test])[:, 1],
        "referencia_prevalencia_treino": np.full(len(y_test), y[train].mean()),
    }
    metrics = {name: evaluate(y_test, pred, name != "referencia_prevalencia_treino")
               for name, pred in predictions.items()}
    learned_predictions = {name: predictions[name] for name in ("regressao_logistica", "random_forest")}
    progress(55, "Calculando métricas e intervalos de confiança…")
    intervals, diff_ci = bootstrap_intervals(y_test, learned_predictions)
    for name in learned_predictions:
        metrics[name].update(intervals[name])
    calibration_logistic = calibration(y_test, predictions["regressao_logistica"])
    adults = raw[test, 0] >= 18
    adult_result = {"n": int(adults.sum()), "positivos": int(y_test[adults].sum())}
    if set(y_test[adults]) == {0, 1}:
        adult_result.update(evaluate(y_test[adults], predictions["regressao_logistica"][adults], False))
    along_years = {str(year): {"n": int((years == year).sum()),
                              "positivos": int(y[years == year].sum())}
                   for year in (*TRAIN_YEARS, TEST_YEAR)}
    audit["planilha_sha256"] = hashlib.sha256(source).hexdigest()
    audit["treino"] = {"n": int(train.sum()), "positivos": int(y[train].sum())}
    audit["teste"] = {"n": int(test.sum()), "positivos": int(y_test.sum())}
    audit["por_ano_de_registro"] = along_years
    audit["menores_18_no_treino"] = int((raw[train, 0] < 18).sum())
    audit["menores_18_no_teste"] = int((~adults).sum())
    summary = {
        "auditoria": audit, "metricas_teste_temporal": metrics,
        "calibracao_regressao_logistica": calibration_logistic, "teste_restrito_a_adultos": adult_result,
        "diferenca_auroc_logistica_menos_forest": metrics["regressao_logistica"]["auroc"] - metrics["random_forest"]["auroc"],
        "ic95_diferenca_auroc": diff_ci,
        "limiar_descritivo": .5, "reamostragens_teste_estratificadas": BOOTSTRAPS, "semente": SEED,
        "versoes": {"numpy": np.__version__, "scipy": scipy.__version__,
                    "scikit-learn": sklearn.__version__, "openpyxl": openpyxl.__version__},
    }
    scaler, estimator = logistic.steps[0][1], logistic.steps[1][1]
    intercept = float(estimator.intercept_[0])
    coefficients = estimator.coef_[0]
    recalculated = expit(intercept + ((transformed[test] - scaler.mean_) / scaler.scale_) @ coefficients)
    np.testing.assert_allclose(recalculated, predictions["regressao_logistica"], rtol=0, atol=1e-12)
    payload = {
        "uso": "Pesquisas retrospectivas. Validacao externa pendente.",
        "modelo": "Regressao logistica L2, C=1.0, ajustada nos anos de 2015 a 2017.",
        "classe_positiva": "sim no campo Desfecho Sim/Não",
        "calculo": "Transforme a entrada, padronize por (x - media) / escala, some intercepto e produtos por coeficiente e aplique a funcao sigmoide.",
        "intercepto": intercept,
        "preditores": [
            {"nome": feature, "transformacao": "log_natural" if i >= 4 else "identidade",
             "media": float(scaler.mean_[i]), "escala": float(scaler.scale_[i]),
             "coeficiente": float(coefficients[i])}
            for i, feature in enumerate(FEATURES)
        ],
        "codificacao_binaria": {"sexo_masculino": {"feminino": 0, "masculino": 1},
                                "migracao_dor": {"não": 0, "sim": 1},
                                "blumberg": {"não": 0, "sim": 1}},
    }
    if chart_output is not None:
        progress(90, "Preparando as curvas de ROC e calibração…")
        plot(y_test, predictions, calibration_logistic, chart_output)
    return summary, payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("planilha", type=Path)
    parser.add_argument("--saida", type=Path, default=Path("resultados"))
    parser.add_argument("--grafico", action="store_true")
    args = parser.parse_args()
    args.saida.mkdir(parents=True, exist_ok=True)
    chart_path = args.saida / "validacao.png" if args.grafico else None
    summary, payload = run_analysis(args.planilha, chart_path)
    for name, result in [("resultados_agregados.json", summary), ("modelo_logistico.json", payload)]:
        (args.saida / name).write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                                      encoding="utf-8")


if __name__ == "__main__":
    main()
