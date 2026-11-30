"""Leitura dos resultados agregados escritos pela macro ApendiciteML."""

from math import isfinite

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from analisar_apendicite import FEATURES


SHEET = "ML_Resultados"
REPORT_MARK = "Análise de apendicite | Validação temporal"
ORIGIN_EXCEL = "Excel VBA · ML_Resultados"
AUDIT_EXCLUSIONS = (
    "sem_desfecho_binario",
    "sem_chave_de_prontuario",
    "preditores_ausentes_ou_invalidos",
    "sem_data_utilizavel",
    "fora_da_janela",
    "prontuario_ambiguo",
    "repeticao_identica",
)
FEATURE_LABELS = (
    "Idade", "Sexo masculino", "Migração da dor", "Blumberg", "Log dos dias", "Log dos leucócitos"
)


class ExcelResultsError(ValueError):
    """Resultado ausente, incompleto ou incompatível com a macro."""


def read_excel_results(path):
    workbook = load_workbook(path, read_only=True, data_only=True, keep_links=False, keep_vba=False)
    try:
        if SHEET not in workbook.sheetnames:
            raise ExcelResultsError(
                "A aba ML_Resultados ainda não existe. Execute AnalisarApendicite no Excel, "
                "salve a planilha e tente importar novamente."
            )
        cells = tuple(workbook[SHEET].iter_rows(min_row=1, max_row=35, max_col=10, values_only=True))
    finally:
        workbook.close()

    def cell(row, column):
        return cells[row - 1][column - 1]

    def incompatible():
        raise ExcelResultsError(
            "A aba ML_Resultados tem uma estrutura diferente da macro ApendiciteML. "
            "Atualize os resultados no Excel e salve a planilha."
        )

    def number(row, column, *, count=False, probability=False):
        value = cell(row, column)
        valid = type(value) in (int, float) and isfinite(value)
        if valid and count:
            valid = value >= 0 and int(value) == value
        if valid and probability:
            valid = 0 <= value <= 1
        if not valid:
            coordinate = f"{get_column_letter(column)}{row}"
            raise ExcelResultsError(f"Confira a célula {coordinate} em ML_Resultados e salve o relatório da macro.")
        return int(value) if count else float(value)

    if len(cells) < 35 or cell(1, 1) != REPORT_MARK or cell(6, 2) != "AUC":
        incompatible()
    if tuple(cell(row, 1) for row in (7, 8, 9)) != (
        "Regressão logística L2", "Random Forest (VBA)", "Referência constante"
    ):
        incompatible()
    if cell(29, 1) != "Intercepto" or tuple(cell(row, 1) for row in range(30, 36)) != FEATURE_LABELS:
        incompatible()

    by_year = {}
    for row, year in enumerate(range(2015, 2019), start=16):
        if cell(row, 4) != year:
            incompatible()
        n = number(row, 6, count=True)
        positives = number(row, 7, count=True)
        if positives > n:
            incompatible()
        by_year[str(year)] = {"n": n, "positivos": positives}

    train_years = [by_year[str(year)] for year in range(2015, 2018)]
    train = {key: sum(group[key] for group in train_years) for key in ("n", "positivos")}
    test = by_year["2018"]
    if train["n"] != number(3, 2, count=True) or test["n"] != number(3, 5, count=True):
        incompatible()
    if any(not 0 < group["positivos"] < group["n"] for group in (train, test)):
        incompatible()

    n_included = number(25, 2, count=True)
    n_source = number(15, 2, count=True)
    n_with_outcome = number(16, 2, count=True)
    n_positive_source = number(17, 2, count=True)
    exclusions = {
        key: n for row, key in enumerate(AUDIT_EXCLUSIONS, start=18)
        if (n := number(row, 2, count=True))
    }
    if (n_source != n_included + sum(exclusions.values()) or
            n_included != train["n"] + test["n"] or
            n_with_outcome != n_source - exclusions.get("sem_desfecho_binario", 0) or
            not train["positivos"] + test["positivos"] <= n_positive_source <= n_with_outcome):
        incompatible()

    metrics = {}
    negatives = test["n"] - test["positivos"]
    for row, key in ((7, "regressao_logistica"), (8, "random_forest")):
        lower = number(row, 3, probability=True)
        upper = number(row, 4, probability=True)
        tp = number(row, 8, count=True)
        fn = number(row, 9, count=True)
        fp = number(row, 10, count=True)
        tn = negatives - fp
        sensitivity = number(row, 5, probability=True)
        specificity = number(row, 6, probability=True)
        if (lower > upper or tp + fn != test["positivos"] or tn < 0 or
                abs(sensitivity - tp / test["positivos"]) > 1e-6 or
                abs(specificity - tn / negatives) > 1e-6):
            incompatible()
        metrics[key] = {
            "auroc": number(row, 2, probability=True),
            "ic95_auroc": [lower, upper],
            "sensibilidade": sensitivity,
            "especificidade": specificity,
            "brier": number(row, 7, probability=True),
            "vp": tp, "fn": fn, "fp": fp, "vn": tn,
        }
    metrics["random_forest"]["rotulo"] = "Random Forest (VBA)"
    metrics["referencia_prevalencia_treino"] = {
        "auroc": number(9, 2, probability=True), "brier": number(9, 7, probability=True)
    }

    predictors = []
    for row, feature in enumerate(FEATURES, start=30):
        scale = number(row, 3)
        if scale <= 0:
            incompatible()
        predictors.append({
            "nome": feature,
            "transformacao": "log_natural" if row >= 34 else "identidade",
            "media": number(row, 2),
            "escala": scale,
            "coeficiente": number(row, 4),
        })

    summary = {
        "origem": ORIGIN_EXCEL,
        "limiar_descritivo": 0.5,
        "auditoria": {
            "registros_aba_principal": n_source,
            "com_desfecho_binario": n_with_outcome,
            "desfechos_antes_dos_filtros": {
                "0": n_with_outcome - n_positive_source, "1": n_positive_source
            },
            "treino": train,
            "teste": test,
            "por_ano_de_registro": by_year,
            "exclusoes": exclusions,
        },
        "metricas_teste_temporal": metrics,
    }
    model = {
        "origem": ORIGIN_EXCEL,
        "uso": "Pesquisa retrospectiva. Validação externa pendente.",
        "modelo": "Regressão logística L2, C=1, ajustada nos anos de 2015 a 2017.",
        "classe_positiva": "sim no campo Desfecho Sim/Não",
        "calculo": "Transforme a entrada, padronize por (x - média) / escala, "
                   "some intercepto e produtos por coeficiente e aplique a função sigmoide.",
        "intercepto": number(29, 4),
        "preditores": predictors,
        "codificacao_binaria": {
            "sexo_masculino": {"feminino": 0, "masculino": 1},
            "migracao_dor": {"não": 0, "sim": 1},
            "blumberg": {"não": 0, "sim": 1},
        },
    }
    return summary, model
