@echo off
setlocal DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"
set "PYLAUNCHER_ALLOW_INSTALL="
set "PYLAUNCHER_ALWAYS_INSTALL="
set "APENDICITE_PY="
set "APENDICITE_TAG="

if not exist "iniciar.py" goto missing_files
if not "%~1"=="" goto explicit_python

if exist ".venv\Scripts\python.exe" (
    set "APENDICITE_PY=.venv\Scripts\python.exe"
    call :check_python
    if not errorlevel 1 goto launch
)

for %%V in (3.15 3.14 3.13 3.12 3.11) do (
    if exist ".venv-%%V\Scripts\python.exe" (
        set "APENDICITE_PY=.venv-%%V\Scripts\python.exe"
        call :check_python
        if not errorlevel 1 goto launch
    )
)

for %%P in (python.exe python3.exe py.exe) do (
    where.exe /q %%P
    if not errorlevel 1 (
        set "APENDICITE_PY=%%P"
        call :check_python
        if not errorlevel 1 goto launch
    )
)

where.exe /q py.exe
if not errorlevel 1 (
    set "APENDICITE_PY=py.exe"
    for %%V in (3.15 3.14 3.13 3.12 3.11) do (
        set "APENDICITE_TAG=-%%V"
        call :check_python
        if not errorlevel 1 goto launch
    )
)

set "APENDICITE_TAG="
for %%D in ("%LocalAppData%\Programs\Python" "%ProgramFiles%") do (
    for %%V in (315 314 313 312 311) do (
        if exist "%%~D\Python%%V\python.exe" (
            set "APENDICITE_PY=%%~D\Python%%V\python.exe"
            call :check_python
            if not errorlevel 1 goto launch
        )
    )
)
goto missing_python

:explicit_python
set "APENDICITE_PY=%~1"
if not exist "%APENDICITE_PY%" (
    echo O caminho informado para python.exe nao existe.
    goto fail
)
call :check_python
if errorlevel 1 goto missing_python

:launch
"%APENDICITE_PY%" %APENDICITE_TAG% -E iniciar.py
if errorlevel 1 goto fail
popd
exit /b 0

:check_python
"%APENDICITE_PY%" %APENDICITE_TAG% -E iniciar.py --verificar 2>nul
exit /b %errorlevel%

:missing_files
echo Extraia todos os arquivos do ZIP antes de abrir o iniciador.
goto fail

:missing_python
echo Nao foi encontrado um Python compativel.
echo O app usa CPython 3.11 a 3.15, 64 bits x64, com Tcl/Tk.
echo No Prompt de Comando, rode python --version e py -0p.
echo Se o Python estiver em outra pasta, informe o caminho do python.exe.

:fail
echo Consulte o LEIA-ME.txt para orientacoes.
pause
popd
exit /b 1
