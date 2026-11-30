"""App desktop para reproduzir a análise retrospectiva do projeto Apendicite."""

import csv
import io
import json
import queue
import sys
import tempfile
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

from openpyxl.utils.exceptions import InvalidFileException
from PIL import Image, ImageTk

from analisar_apendicite import run_analysis
from resultados_excel import ExcelResultsError, read_excel_results


BG = "#edf2f5"
PAPER = "#ffffff"
INK = "#172c3a"
MUTED = "#465c6a"
TEAL = "#00665d"
LIGHT = "#e8f4f0"
LINE = "#d4e0e5"

MODELS = (
    ("regressao_logistica", "Regressão logística L2"),
    ("random_forest", "Random Forest"),
    ("referencia_prevalencia_treino", "Referência constante"),
)
EXCLUSIONS = (
    ("sem_desfecho_binario", "Sem desfecho binário"),
    ("sem_data_utilizavel", "Sem data utilizável"),
    ("fora_da_janela", "Fora da janela analisada"),
    ("sem_chave_de_prontuario", "Sem chave de prontuário"),
    ("preditores_ausentes_ou_invalidos", "Preditores ausentes ou inválidos"),
    ("prontuario_ambiguo", "Prontuário ambíguo"),
    ("repeticao_identica", "Repetição idêntica"),
)


def decimal(value, digits=3):
    return "—" if value is None else f"{value:.{digits}f}".replace(".", ",")


def percent(value):
    return "—" if value is None else f"{decimal(value * 100, 1)}%"


def export_results(destination, summary, model, chart):
    metrics_csv = io.StringIO(newline="")
    writer = csv.writer(metrics_csv, delimiter=";", lineterminator="\r\n")
    writer.writerow(["Modelo", "AUC", "IC95 AUC inferior", "IC95 AUC superior", "Brier",
                     "Sensibilidade (%)", "Especificidade (%)", "VP", "FN", "VN", "FP"])
    for key, name in MODELS:
        result = summary["metricas_teste_temporal"][key]
        lower, upper = result.get("ic95_auroc", (None, None))
        writer.writerow([
            result.get("rotulo", name), decimal(result["auroc"]), decimal(lower) if lower is not None else "",
            decimal(upper) if upper is not None else "", decimal(result["brier"]),
            percent(result["sensibilidade"]).rstrip("%") if "sensibilidade" in result else "",
            percent(result["especificidade"]).rstrip("%") if "especificidade" in result else "",
            *(result.get(field, "") for field in ("vp", "fn", "vn", "fp")),
        ])

    destination = Path(destination)
    pending = None
    try:
        with tempfile.NamedTemporaryFile(dir=destination.parent, prefix=".apendicite-", delete=False) as stream:
            pending = Path(stream.name)
            with ZipFile(stream, "w", compression=ZIP_DEFLATED) as archive:
                archive.writestr("metricas.csv", metrics_csv.getvalue().encode("utf-8-sig"))
                for name, data in (("resultados_agregados.json", summary), ("modelo_logistico.json", model)):
                    archive.writestr(name, json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
                if chart is not None:
                    archive.writestr("validacao.png", chart)
        pending.replace(destination)
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)


class Desktop:
    def __init__(self, root):
        self.root = root
        self.root.title("Análise de apendicite")
        width = min(1060, self.root.winfo_screenwidth() - 65)
        height = min(730, self.root.winfo_screenheight() - 85)
        self.root.geometry(f"{width}x{height}")
        self.root.minsize(805, 665)
        self.root.configure(background=BG)
        self.source = None
        self.output = None
        self.busy = False
        self.events = queue.Queue()
        self.chart_image = None
        self.chart_tk = None
        self.chart_refresh = None
        self.status = tk.StringVar(value="Selecione a planilha para começar.")
        self.file_text = tk.StringVar(value="Selecione um arquivo .xlsx ou .xlsm")
        self.stat_values = [tk.StringVar(value="—") for _ in range(3)]
        self.summary_text = tk.StringVar(value="As métricas serão exibidas após a análise.")
        self.calibration_text = tk.StringVar(value="")
        self.audit_text = tk.StringVar(value="A auditoria será exibida após a análise.")
        self._style()
        self._build()
        self.root.bind("<Control-o>", lambda _event: self.choose_source())
        self.root.bind("<Control-s>", lambda _event: self.save())

    def _style(self):
        self.font = "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(".", font=(self.font, 10), foreground=INK)
        style.configure("App.TFrame", background=BG)
        style.configure("Card.TFrame", background=PAPER)
        style.configure("Stat.TFrame", background=LIGHT)
        style.configure("Title.TLabel", font=(self.font, 25, "bold"), background=BG, foreground=INK)
        style.configure("Intro.TLabel", background=BG, foreground=MUTED)
        style.configure("Body.TLabel", background=PAPER, foreground=MUTED)
        style.configure("Section.TLabel", font=(self.font, 11, "bold"), background=PAPER)
        style.configure("Status.TLabel", background=BG, foreground=MUTED)
        style.configure("Number.TLabel", font=(self.font, 23, "bold"), background=LIGHT, foreground=TEAL)
        style.configure("Caption.TLabel", background=LIGHT, foreground=INK)
        style.configure("TButton", padding=(13, 8), background=PAPER, bordercolor=LINE,
                        lightcolor=PAPER, darkcolor=PAPER)
        style.map("TButton", background=[("active", LIGHT), ("disabled", "#edf2f4")],
                  foreground=[("disabled", "#687985")])
        style.configure("Primary.TButton", background=TEAL, bordercolor=TEAL, foreground=PAPER,
                        lightcolor=TEAL, darkcolor=TEAL, padding=(14, 8))
        style.map("Primary.TButton", background=[("disabled", "#dce5e7"), ("active", "#00534b")],
                  foreground=[("disabled", "#536774")])
        style.configure("TEntry", padding=(8, 8), fieldbackground="#f5f8fa", bordercolor=LINE)
        style.map("TEntry", fieldbackground=[("readonly", "#f5f8fa")])
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", padding=(18, 9), background="#dce6eb", foreground=INK)
        style.map("TNotebook.Tab", background=[("selected", PAPER), ("active", LIGHT)],
                  foreground=[("selected", TEAL)])
        style.configure("Treeview", font=(self.font, 10), rowheight=30,
                        fieldbackground=PAPER, background=PAPER, bordercolor=LINE, foreground=INK)
        style.configure("Treeview.Heading", background="#eaf0f3", padding=(6, 6),
                        font=(self.font, 9, "bold"), foreground=INK)
        style.configure("Horizontal.TProgressbar", background=TEAL, troughcolor="#dce6eb",
                        bordercolor="#dce6eb", lightcolor=TEAL, darkcolor=TEAL, thickness=6)

    def _build(self):
        main = ttk.Frame(self.root, style="App.TFrame", padding=(26, 17))
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(3, weight=1)
        ttk.Label(main, text="Análise de apendicite", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(main, text="Pesquisa retrospectiva do PPG em Cirurgia · UFRGS",
                  style="Intro.TLabel").grid(row=1, column=0, sticky="w", pady=(2, 14))

        inputs = ttk.Frame(main, style="Card.TFrame", padding=(14, 10))
        inputs.grid(row=2, column=0, sticky="ew", pady=(0, 14))
        inputs.columnconfigure(0, weight=1)
        ttk.Label(inputs, text="Planilha da análise", style="Section.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 6))
        ttk.Entry(inputs, textvariable=self.file_text, state="readonly").grid(row=1, column=0, sticky="ew")
        self.choose_button = ttk.Button(inputs, text="Selecionar planilha", command=self.choose_source)
        self.choose_button.grid(row=1, column=1, padx=(8, 0), sticky="e")
        actions = ttk.Frame(inputs, style="Card.TFrame")
        actions.grid(row=2, column=0, columnspan=2, sticky="w", pady=(8, 0))
        self.run_button = ttk.Button(actions, text="Analisar no Python", style="Primary.TButton", command=self.start)
        self.run_button.pack(side="left")
        self.run_button.state(["disabled"])
        self.macro_button = ttk.Button(actions, text="Importar resultados do Excel",
                                       command=lambda: self.start(from_excel=True))
        self.macro_button.pack(side="left", padx=(8, 0))
        self.macro_button.state(["disabled"])

        self.tabs = ttk.Notebook(main)
        self.tabs.grid(row=3, column=0, sticky="nsew")
        self.tabs.enable_traversal()
        self.tabs.bind("<<NotebookTabChanged>>", self._schedule_chart)
        self.results_tab = ttk.Frame(self.tabs, style="Card.TFrame", padding=(15, 12))
        self.audit_tab = ttk.Frame(self.tabs, style="Card.TFrame", padding=(15, 12))
        self.chart_tab = ttk.Frame(self.tabs, style="Card.TFrame", padding=(15, 12))
        for widget, name in ((self.results_tab, "Resultados"), (self.audit_tab, "Auditoria"), (self.chart_tab, "Gráficos")):
            self.tabs.add(widget, text=name)
        self._build_results()
        self._build_audit()
        self._build_chart()

        footer = ttk.Frame(main, style="App.TFrame")
        footer.grid(row=4, column=0, sticky="ew", pady=(9, 0))
        footer.columnconfigure(0, weight=1)
        ttk.Label(footer, textvariable=self.status, style="Status.TLabel").grid(row=0, column=0, sticky="w")
        self.progress = ttk.Progressbar(footer, mode="determinate", maximum=100)
        self.progress.grid(row=1, column=0, sticky="ew", pady=(5, 0), padx=(0, 14))
        self.export_button = ttk.Button(footer, text="Exportar resultados", command=self.save)
        self.export_button.grid(row=0, column=1, rowspan=2)
        self.export_button.state(["disabled"])
        self.choose_button.focus_set()

    def _table(self, parent, columns, height):
        tree = ttk.Treeview(parent, columns=[col[0] for col in columns], show="headings", height=height,
                            selectmode="none")
        for key, title, size, min_width, alignment in columns:
            tree.heading(key, text=title, anchor=alignment)
            tree.column(key, width=size, minwidth=min_width, anchor=alignment, stretch=True)
        tree.tag_configure("even", background="#f4f8fa")
        tree.tag_configure("main", background=LIGHT)
        return tree

    def _build_results(self):
        tab = self.results_tab
        tab.columnconfigure(0, weight=1)
        stats = ttk.Frame(tab, style="Card.TFrame")
        stats.grid(row=0, column=0, sticky="ew")
        for index, label in enumerate(("Treino · 2015 a 2017", "Teste · 2018", "AUC da regressão logística")):
            stats.columnconfigure(index, weight=1, uniform="stats")
            tile = ttk.Frame(stats, style="Stat.TFrame", padding=(13, 8))
            tile.grid(row=0, column=index, sticky="ew", padx=(0, 8 if index < 2 else 0))
            ttk.Label(tile, textvariable=self.stat_values[index], style="Number.TLabel").pack(anchor="w")
            ttk.Label(tile, text=label, style="Caption.TLabel").pack(anchor="w")
        ttk.Label(tab, text="Desempenho no teste de 2018", style="Section.TLabel").grid(
            row=1, column=0, sticky="w", pady=(13, 5))
        self.metric_table = self._table(tab, (
            ("model", "Modelo", 192, 156, "w"), ("auc", "AUC (IC 95%)", 197, 180, "center"),
            ("sens", "Sensibilidade", 110, 96, "center"), ("spec", "Especificidade", 110, 97, "center"),
            ("brier", "Brier", 80, 61, "center"),
        ), 3)
        self.metric_table.grid(row=2, column=0, sticky="ew")
        summary_label = ttk.Label(tab, textvariable=self.summary_text, style="Body.TLabel", justify="left")
        summary_label.grid(row=3, column=0, sticky="ew", pady=(11, 4))
        self._wrap_to(summary_label, tab)
        ttk.Label(tab, text="Análise de pesquisa. A validação clínica externa está pendente.",
                  style="Body.TLabel").grid(row=4, column=0, sticky="w", pady=(3, 0))

    def _build_audit(self):
        tab = self.audit_tab
        tab.columnconfigure(0, weight=1)
        ttk.Label(tab, text="Composição por ano de registro", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        self.year_table = self._table(tab, (
            ("year", "Ano", 100, 65, "w"), ("role", "Uso", 100, 75, "w"),
            ("n", "Registros", 107, 75, "center"), ("pos", "Positivos", 90, 75, "center"),
            ("prop", "Proporção positiva", 147, 126, "center"),
        ), 4)
        self.year_table.grid(row=1, column=0, sticky="ew", pady=(6, 12))
        ttk.Label(tab, text="Filtros e duplicidade", style="Section.TLabel").grid(row=2, column=0, sticky="w")
        audit_label = ttk.Label(tab, textvariable=self.audit_text, style="Body.TLabel", justify="left")
        audit_label.grid(row=3, column=0, sticky="ew", pady=(6, 10))
        self._wrap_to(audit_label, tab)

    def _build_chart(self):
        tab = self.chart_tab
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(1, weight=1)
        ttk.Label(tab, text="Curva ROC e calibração", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        self.chart_box = ttk.Frame(tab, style="Card.TFrame")
        self.chart_box.grid(row=1, column=0, sticky="nsew", pady=(6, 3))
        self.chart_label = ttk.Label(self.chart_box, text="Os gráficos serão exibidos após a análise.",
                                     style="Body.TLabel")
        self.chart_label.place(relx=0.5, rely=0.5, anchor="center")
        self.chart_box.bind("<Configure>", self._schedule_chart)
        cal_label = ttk.Label(tab, textvariable=self.calibration_text, style="Body.TLabel", justify="left")
        cal_label.grid(row=2, column=0, sticky="ew")
        self._wrap_to(cal_label, tab)

    def _wrap_to(self, label, frame):
        frame.bind("<Configure>", lambda event: label.configure(wraplength=max(200, event.width - 32)), add="+")

    def choose_source(self):
        if self.busy:
            return
        file_path = filedialog.askopenfilename(parent=self.root, title="Selecionar planilha",
                                               filetypes=[("Planilhas Excel", ("*.xlsx", "*.xlsm"))])
        if file_path:
            self.set_source(Path(file_path))

    def set_source(self, file_path):
        if not file_path.is_file() or file_path.suffix.lower() not in {".xlsx", ".xlsm"}:
            messagebox.showerror("Planilha inválida", "Selecione um arquivo .xlsx ou .xlsm existente.",
                                 parent=self.root)
            return
        self.source = file_path
        self.file_text.set(str(file_path))
        self._clear()
        self.progress["value"] = 0
        self.run_button.state(["!disabled"])
        self.macro_button.state(["!disabled"])
        self.status.set("Planilha selecionada. Escolha a análise no Python ou a importação do Excel.")
        self.run_button.focus_set()

    def _clear(self):
        self.output = None
        self.export_button.state(["disabled"])
        for var in self.stat_values:
            var.set("—")
        for tree in (self.metric_table, self.year_table):
            tree.delete(*tree.get_children())
        self.summary_text.set("As métricas serão exibidas após a análise.")
        self.audit_text.set("A auditoria será exibida após a análise.")
        self.calibration_text.set("")
        self.chart_image = self.chart_tk = None
        self.chart_label.configure(image="", text="Os gráficos serão exibidos após a análise.")

    def start(self, from_excel=False):
        if self.source is None or self.busy:
            return
        self._clear()
        self.busy = True
        self.choose_button.state(["disabled"])
        self.run_button.state(["disabled"])
        self.macro_button.state(["disabled"])
        self.tabs.select(self.results_tab)
        self.progress["value"] = 0
        self.status.set("Lendo a aba ML_Resultados…" if from_excel else "Preparando a análise…")
        threading.Thread(target=self._run, args=(self.source, from_excel), daemon=True).start()
        self.root.after(70, self._poll)

    def _run(self, source, from_excel=False):
        try:
            if from_excel:
                summary, model = read_excel_results(source)
                self.events.put(("done", (summary, model, None)))
                return
            image_bytes = io.BytesIO()
            summary, model = run_analysis(
                source, image_bytes, lambda percent, msg: self.events.put(("progress", (percent, msg)))
            )
            self.events.put(("done", (summary, model, image_bytes.getvalue())))
        except PermissionError:
            self.events.put(("error", "O arquivo está bloqueado ou sem permissão de leitura. Feche-o no Excel e tente novamente."))
        except (BadZipFile, InvalidFileException):
            self.events.put(("error", "O arquivo precisa ser uma planilha .xlsx ou .xlsm válida."))
        except OSError:
            self.events.put(("error", "Não foi possível ler o arquivo. Verifique se ele ainda está acessível."))
        except ExcelResultsError as error:
            self.events.put(("error", str(error)))
        except ValueError as error:
            message = str(error)
            known_prefixes = ("A planilha precisa", "A estrutura da aba", "O treino (")
            self.events.put(("error", message if message.startswith(known_prefixes) else
                             "Não foi possível analisar os dados. Confira o formato e os campos da planilha."))
        except Exception:
            self.events.put(("error", "A análise encontrou um erro. Verifique a planilha e as dependências do aplicativo."))

    def _poll(self):
        while not self.events.empty():
            event, value = self.events.get_nowait()
            if event == "progress":
                step, message = value
                self.progress["value"] = step
                self.status.set(message)
                continue
            self.busy = False
            self.choose_button.state(["!disabled"])
            self.run_button.state(["!disabled"])
            self.macro_button.state(["!disabled"])
            if event == "done":
                self._display(value)
                self.export_button.state(["!disabled"])
                self.progress["value"] = 100
                self.status.set("Resultados da macro importados. A aba ML_Resultados foi lida do Excel."
                                if value[2] is None else
                                "Análise concluída. Os resultados estão prontos para exportação.")
            else:
                self.progress["value"] = 0
                self.status.set("A análise encontrou um problema. Revise a planilha e tente novamente.")
                messagebox.showerror("Falha na análise", value, parent=self.root)
            return
        self.root.after(70, self._poll)

    def _display(self, result):
        self.output = result
        summary, _, chart_png = result
        audit = summary["auditoria"]
        train, test = audit["treino"], audit["teste"]
        metrics = summary["metricas_teste_temporal"]
        lr = metrics["regressao_logistica"]
        if chart_png is not None:
            with Image.open(io.BytesIO(chart_png)) as chart:
                self.chart_image = chart.copy()
            self._schedule_chart()
        else:
            self.chart_label.configure(text="Use Analisar no Python para gerar as curvas ROC e de calibração.")

        for var, amount in zip(self.stat_values, (train["n"], test["n"], decimal(lr["auroc"]))):
            var.set(str(amount))
        for index, (key, name) in enumerate(MODELS):
            row = metrics[key]
            auc = decimal(row["auroc"])
            if "ic95_auroc" in row:
                lower, upper = (decimal(number) for number in row["ic95_auroc"])
                auc += f"  ({lower} a {upper})"
            self.metric_table.insert("", "end", values=(
                row.get("rotulo", name), auc, percent(row.get("sensibilidade")),
                percent(row.get("especificidade")), decimal(row["brier"])
            ), tags=("main" if index == 0 else "even" if index == 2 else "",))
        origin = "Dados importados de ML_Resultados. " if "origem" in summary else ""
        self.summary_text.set(
            f"{origin}No limiar descritivo de 50%, a regressão logística teve {lr['fn']} falsos negativos "
            f"entre {test['positivos']} registros positivos e {lr['fp']} falsos positivos "
            f"entre {test['n'] - test['positivos']} negativos."
        )

        for index, (year, group) in enumerate(audit["por_ano_de_registro"].items()):
            proportion = group["positivos"] / group["n"] if group["n"] else None
            self.year_table.insert("", "end", values=(
                year, "Teste" if year == "2018" else "Treino", group["n"], group["positivos"], percent(proportion),
            ), tags=("even",) if index % 2 else ())
        exclusions = audit["exclusoes"]
        notes = "\n".join(f"{label}  ·  {exclusions[key]}" for key, label in EXCLUSIONS if key in exclusions)
        details = []
        if "grupos_de_prontuarios_repetidos" in audit:
            details.append(f"Grupos de prontuários repetidos na aba principal  ·  {audit['grupos_de_prontuarios_repetidos']}")
        if "prontuarios_compartilhados_com_sheet1" in audit:
            overlap = audit["prontuarios_compartilhados_com_sheet1"]
            details.append(f"Prontuários também presentes em Sheet1  ·  {overlap}"
                           if overlap is not None else "Aba Sheet1 ausente.")
        self.audit_text.set(
            "\n".join((
                f"Registros na aba principal  ·  {audit['registros_aba_principal']}",
                f"Registros incluídos  ·  {train['n'] + test['n']}",
                *details, notes or "Nenhuma exclusão."
            ))
        )
        cal = summary.get("calibracao_regressao_logistica")
        if cal is not None:
            self.calibration_text.set(
                f"Regressão logística. Probabilidade média prevista {percent(cal['probabilidade_media'])}. "
                f"Proporção observada {percent(cal['prevalencia_observada'])}."
            )

    def _schedule_chart(self, _event=None):
        if self.chart_refresh is not None:
            self.root.after_cancel(self.chart_refresh)
        self.chart_refresh = self.root.after(65, self._render_chart)

    def _render_chart(self):
        self.chart_refresh = None
        if self.chart_image is None or not self.chart_box.winfo_ismapped():
            return
        bounds = (self.chart_box.winfo_width(), self.chart_box.winfo_height())
        if min(bounds) < 10:
            return
        fitted = self.chart_image.copy()
        fitted.thumbnail(bounds, Image.Resampling.LANCZOS)
        self.chart_tk = ImageTk.PhotoImage(fitted, master=self.root)
        self.chart_label.configure(image=self.chart_tk, text="")

    def save(self):
        if self.output is None or self.busy:
            return
        target = filedialog.asksaveasfilename(parent=self.root, title="Exportar resultados agregados",
                                               initialfile="Resultados_Apendicite.zip", defaultextension=".zip",
                                               filetypes=[("Pacote de resultados", "*.zip")])
        if not target:
            return
        if Path(target).suffix.lower() != ".zip":
            messagebox.showerror("Extensão inválida", "Salve os resultados com a extensão .zip.",
                                 parent=self.root)
            return
        try:
            export_results(target, *self.output)
        except (OSError, ValueError):
            messagebox.showerror("Falha na exportação", "Não foi possível gravar o arquivo. Escolha outra pasta ou feche o ZIP se estiver aberto.",
                                 parent=self.root)
            return
        self.status.set(f"Exportação concluída · {Path(target).name}")


def main():
    root = tk.Tk()
    app = Desktop(root)
    if len(sys.argv) > 1:
        app.set_source(Path(sys.argv[1]))
    root.mainloop()


if __name__ == "__main__":
    main()
