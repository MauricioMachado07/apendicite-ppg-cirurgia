"""Refresh the public calculator snapshot with aggregate results and tested coefficients."""
import argparse
import json
import re
import subprocess
from pathlib import Path

from validacao_appendix import GridSearchCV, LogisticRegression, StandardScaler, cohort, folds, make_pipeline, metrics, pd, plt, np
from busca import SPACES

def decimal(value):
    return f"{value:.3f}".replace(".", ",")

def plot_matrices(results, output):
    for key, label, filename in (
        ("oof", "validação cruzada em 5 folds", "Matrizes_5_Folds.jpeg"),
        ("temporal", "teste temporal de 2018", "Matrizes_2018.jpeg"),
    ):
        fig, axes = plt.subplots(2, 3, figsize=(10, 7), layout="constrained")
        fig.suptitle(f"Appendix · Matrizes no {label}" if key == "temporal"
                     else f"Appendix · Matrizes na {label}", weight="bold", fontsize=16)
        vmax = max(max(map(sum, data[key]["matriz"])) for data in results.values())
        for ax, (name, data) in zip(axes.flat, results.items()):
            cells = np.asarray(data[key]["matriz"])
            ax.imshow(cells, cmap="Blues", vmin=0, vmax=vmax)
            ax.set(title=name, xticks=[0, 1], xticklabels=["Negativo", "Positivo"],
                   yticks=[0, 1], yticklabels=["Negativo", "Positivo"],
                   xlabel="Predito", ylabel="Registrado")
            for (i, j), value in np.ndenumerate(cells):
                ax.text(j, i, str(value), ha="center", va="center", fontsize=16,
                        color="white" if value > 0.55 * vmax else "#13294b", weight="bold")
        axes.flat[-1].axis("off")
        axes.flat[-1].text(0.05, 0.68, f"{sum(map(sum, cells))} registros\nLimiar exploratório de 0,50",
                           transform=axes.flat[-1].transAxes, linespacing=1.6)
        fig.savefig(output / filename, dpi=180, pil_kwargs={"quality": 95, "subsampling": 0})
        plt.close(fig)

def update_coefficients(source, output, results):
    (x, y, groups), (xt, yt) = cohort(source)
    reference = results["Regressão logística"]
    model = make_pipeline(StandardScaler(), LogisticRegression()).set_params(
        **reference["ajustes_temporais"]).fit(x, y)
    checked = metrics(yt, model.predict_proba(xt)[:, 1])
    assert np.isclose(checked["auc"], reference["temporal"]["auc"])
    assert checked["matriz"] == reference["temporal"]["matriz"]
    source_rows = pd.read_excel(source, sheet_name="Form Responses 1")
    test_groups = source_rows.loc[xt.index, "Prontuário (local)"].astype(str).str.strip()
    all_x, all_y, all_groups = (pd.concat(items, ignore_index=True)
                               for items in ((x, xt), (y, yt), (groups, test_groups)))
    final = GridSearchCV(make_pipeline(StandardScaler(), LogisticRegression()), SPACES["Regressão logística"],
                         scoring="roc_auc", cv=folds(5), error_score="raise")
    final.fit(all_x, all_y, groups=all_groups)
    model = final.best_estimator_
    (output / "modelo_final.json").write_text(json.dumps({
        "modelo": "Regressão logística L2", "registros": len(all_y), "periodo": "2015–2018",
        "ajustes": final.best_params_,
    }, ensure_ascii=False, indent=2))
    scaler, logistic = (step for _, step in model.steps)
    keys = ["age", "sex", "migration", "blumberg", "duration", "wbc"]
    terms = dict(zip(keys, map(list, zip(scaler.mean_, scaler.scale_, logistic.coef_[0]))))
    app = output / "app"
    target = app / "learned-model.mjs"
    before = target.read_text()
    block = f"const intercept = {logistic.intercept_[0]!s};\nconst terms = {json.dumps(terms, indent=2)};"
    after, count = re.subn(r"const intercept = .*?\n};", block, before, flags=re.S)
    assert count == 1
    target.write_text(after.replace("(2015–2017)", "(2015–2018)").replace("união do treino e do teste temporal", "base de treino final"))
    fixtures = [
        dict(age=28, sex="F", migration="yes", blumberg="no", duration=2, wbc=14500),
        dict(age=91, sex="M", migration="no", blumberg="yes", duration=120, wbc=76270),
        dict(age=4, sex="F", migration="no", blumberg="no", duration=1, wbc=1250),
    ]
    table = pd.DataFrame([[case["age"], int(case["sex"] == "M"), int(case["migration"] == "yes"),
                          int(case["blumberg"] == "yes"), np.log(case["duration"]), np.log(case["wbc"])]
                          for case in fixtures], columns=x.columns)
    js = "import { learnedModel } from './learned-model.mjs';\n" + (
         f"console.log(JSON.stringify({json.dumps(fixtures)}.map(c => learnedModel(c).probability)));")
    got = subprocess.check_output(["node", "--input-type=module", "-e", js], cwd=app, text=True)
    assert np.allclose(json.loads(got), model.predict_proba(table)[:, 1], rtol=0, atol=1e-12)
    return final.best_params_["logisticregression__C"]

def update_page(output, results, regularization):
    app = output / "app"
    target = app / "index.html"
    page = target.read_text()
    page = re.sub(r"        <h3>Comparação experimental</h3>.*?(?=        <h3>Proteínas em estudo</h3>)", "", page, flags=re.S)
    page = page.replace("default-src 'none'; img-src 'self';", "default-src 'none';").replace("default-src 'none';", "default-src 'none'; img-src 'self';")
    page = page.replace("Avaliação de apendicite · PPG em Cirurgia", "Appendix · PPG em Cirurgia")
    page = page.replace('<h1 id="page-title">Avaliação de apendicite</h1>', '<h1 id="page-title">Appendix</h1>')
    page = page.replace("Estime a probabilidade de apendicite em um caso simulado com o modelo treinado na planilha do projeto.",
                        "Explore o escore Appendix e compare os resultados em um caso simulado.")
    page = page.replace('id="learned-tab" aria-pressed="true">Aprendizado de máquina',
                        'id="learned-tab" aria-pressed="false">Regressão logística')
    page = page.replace('id="model-tab" aria-pressed="false">Modelo histórico',
                        'id="model-tab" aria-pressed="true">Escore Appendix')
    page = page.replace('id="alvarado-tab" aria-pressed="false">Escore de Alvarado',
                        'id="alvarado-tab" aria-pressed="false">Alvarado (comparador)')
    page = page.replace('id="result-title" tabindex="-1">Probabilidade estimada',
                        'id="result-title" tabindex="-1">Resultado do Appendix')
    page = page.replace('id="result-description">Regressão logística',
                        'id="result-description">Comparação pré e pós-teste')
    page = re.sub(r"<p>A regressão logística L2 (?:foi treinada|\(C = [^)]+\) foi ajustada|do app).*?</p>", (
        f"<p>A regressão logística L2 do app (C = {decimal(regularization)}) foi treinada com 431 registros de "
        f"2015 a 2018. Uma versão ajustada apenas com 2015 a 2017 teve AUC de "
        f"{decimal(results['Regressão logística']['temporal']['auc'])}. "
        "Esse número vem do teste em 178 registros de 2018. A versão final precisa de avaliação em outra amostra. "
        "O modelo estima a classe positiva registrada na planilha, cuja definição clínica está em revisão.</p>"
    ), page)
    rows = "\n".join(f"            <tr><th scope=\"row\">{name}</th><td>{m['configuracoes']}</td>"
                     f"<td>{decimal(m['auc_media'])}</td><td>{decimal(m['temporal']['auc'])}</td></tr>"
                     for name, m in results.items())
    section = f"""        <h3>Comparação experimental</h3>
        <p>Os cinco folds externos incluíram 431 casos elegíveis de 2015 a 2018. O ajuste de cada modelo ocorreu dentro dos folds de treino. No teste temporal, o ajuste usou 2015 a 2017 e a avaliação usou 2018. As duas avaliações compartilham registros.</p>
        <table class="factor-table">
          <caption>AUC ROC por modelo</caption>
          <thead><tr><th scope="col">Modelo</th><th scope="col">Ajustes</th><th scope="col">Média nos 5 folds</th><th scope="col">Teste de 2018</th></tr></thead>
          <tbody>
{rows}
          </tbody>
        </table>
        <p class="source-links"><a href="./Matrizes_5_Folds.jpeg">Matrizes dos cinco folds</a><a href="./Matrizes_2018.jpeg">Matrizes do teste de 2018</a></p>
"""
    page = page.replace("        <h3>Proteínas em estudo</h3>", section + "        <h3>Proteínas em estudo</h3>")
    target.write_text(page)
    js = app / "app.mjs"
    code = js.read_text().replace("let active = 'learned';", "let active = 'model';")
    code = code.replace("Probabilidade de apendicite</span>", "Estimativa da classe positiva</span>", 1)
    code = code.replace("resultTitle: 'Resultado do modelo'", "resultTitle: 'Resultado do Appendix'")
    code = code.replace("resultTitle: 'Probabilidade estimada'", "resultTitle: 'Estimativa do modelo'")
    js.write_text(code)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("planilha", type=Path)
    parser.add_argument("diretorio", type=Path)
    args = parser.parse_args()
    results = json.loads((args.diretorio / "metricas.json").read_text())
    assert len(results) == 5
    regularization = update_coefficients(args.planilha, args.diretorio, results)
    update_page(args.diretorio, results, regularization)
    plot_matrices(results, args.diretorio / "app")
