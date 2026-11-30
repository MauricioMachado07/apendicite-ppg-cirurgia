"""Inicialização do app com um ambiente virtual local."""

import platform
import struct
import subprocess
import sys
import sysconfig
from pathlib import Path


PROJECT = Path(__file__).resolve().parent
VERSION = sys.version_info[:2]
SUPPORTED = (3, 11) <= VERSION <= (3, 15)
IN_VENV = sys.prefix != sys.base_prefix


def python_problem():
    if platform.python_implementation() != "CPython" or not SUPPORTED:
        return "a versão compatível é CPython 3.11 a 3.15."
    if struct.calcsize("P") != 8 or (sys.platform == "win32" and sysconfig.get_platform() != "win-amd64"):
        return "a instalação precisa ser de 64 bits x64 no Windows."
    try:
        import tkinter
    except (ImportError, OSError) as error:
        return f"Tcl/Tk indisponível ({error}). Repare a instalação e habilite Tcl/Tk."
    try:
        tkinter.Tcl()
    except tkinter.TclError as error:
        return f"Tcl/Tk indisponível ({error}). Repare a instalação e habilite Tcl/Tk."
    if not IN_VENV:
        try:
            import ensurepip
            import venv
        except ImportError:
            return "venv ou ensurepip está indisponível nesta instalação."
    return None


def run(*command):
    return subprocess.run(command, cwd=PROJECT, check=True)


def select_environment():
    current = Path(sys.prefix).resolve()
    version = f"{VERSION[0]}.{VERSION[1]}"
    app_env_names = (".venv", f".venv-{version}")
    if IN_VENV and current.parent == PROJECT and current.name in app_env_names:
        return Path(sys.executable)

    local = PROJECT / app_env_names[1]
    executable = local / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    if executable.is_file():
        probe = subprocess.run(
            [executable, "-E", PROJECT / "iniciar.py", "--verificar", version], cwd=PROJECT, check=False
        )
        if probe.returncode == 0:
            return executable
    print(f"Preparando o ambiente local em {local.name}...", flush=True)
    run(sys.executable, "-E", "-m", "venv", local)
    return executable


def install_requirements(executable, requirements):
    expected = [
        line.strip() for line in requirements.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    probe = """
import sys
from importlib.metadata import PackageNotFoundError, version

try:
    installed = all(version(name) == wanted for name, wanted in (
        arg.split("==", 1) for arg in sys.argv[1:]
    ))
except PackageNotFoundError:
    installed = False
sys.exit(not installed)
"""
    installed = subprocess.run([executable, "-E", "-c", probe, *expected], cwd=PROJECT, check=False)
    if installed.returncode == 0:
        return
    pip = subprocess.run([executable, "-E", "-m", "pip", "--version"], cwd=PROJECT, check=False)
    if pip.returncode:
        run(executable, "-E", "-m", "ensurepip", "--upgrade")
    print("Instalando as dependências do app. Esta etapa precisa de internet.", flush=True)
    run(executable, "-E", "-m", "pip", "install", "--disable-pip-version-check",
        "--only-binary=:all:", "-r", requirements)


def main():
    problem = python_problem()
    if problem:
        print(f"Python {platform.python_version()} ({sys.executable}): {problem}", flush=True)
        return 20
    if sys.argv[1:2] == ["--verificar"]:
        return 0 if len(sys.argv) == 2 or sys.argv[2:] == [f"{VERSION[0]}.{VERSION[1]}"] else 20
    requirements = PROJECT / ("requirements-py315.txt" if VERSION == (3, 15) else "requirements.txt")
    if not requirements.is_file() or not all(
        (PROJECT / name).is_file() for name in ("app.py", "analisar_apendicite.py", "resultados_excel.py")
    ):
        print("Arquivos do app ausentes. Extraia o ZIP completo em uma pasta com permissão de escrita.")
        return 1
    print(f"Usando Python {platform.python_version()} ({sys.executable}).", flush=True)
    try:
        executable = select_environment()
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"Falha ao preparar o ambiente virtual. Verifique a permissão de escrita. Detalhe: {error}", flush=True)
        return 1
    try:
        install_requirements(executable, requirements)
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"Falha ao instalar as dependências. Confira a mensagem do pip acima. Detalhe: {error}", flush=True)
        return 1
    try:
        run(executable, "-E", PROJECT / "app.py")
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"Falha ao abrir a janela do app. Confira a mensagem acima. Detalhe: {error}", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
