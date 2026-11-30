# Treinamento e avaliação em Python

O script lê a aba `Form Responses 1` da planilha do estudo. Ajusta uma
regressão logística e um Random Forest com registros de 2015 a 2017
e avalia os modelos nos registros de 2018.

Abra um terminal nesta pasta e execute os comandos com Python 3.12.

```sh
python -m pip install -r requirements.txt
python analisar_apendicite.py "planilha.xlsx" --saida resultados --grafico
```

Substitua `planilha.xlsx` pelo caminho da sua cópia autorizada. O script gera
`modelo_logistico.json` com os coeficientes e as transformações do modelo,
`resultados_agregados.json` com as métricas do teste e `validacao.png` com
as curvas ROC e de calibração. Os resultados ficam na pasta `resultados`.

A análise é retrospectiva. A validação externa permanece pendente.
