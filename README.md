# Calculadora de apendicite

Protótipo de pesquisa do projeto do PPG em Cirurgia. O cálculo usa JavaScript
no navegador e reproduz a regressão logística L2 ajustada em Python.
Use casos fictícios nesta versão. A avaliação foi interna, com separação temporal.

## Código-fonte

| Componente | Onde encontrar |
| --- | --- |
| Treinamento e avaliação em Python | [python/analise](python/analise/) |
| Aplicativo desktop em Python | [python/desktop](python/desktop/) |
| Macro de análise em VBA para Excel | [excel](excel/) |

Para reproduzir a análise, use uma cópia autorizada da planilha no seu
computador. Os scripts geram os resultados na pasta escolhida durante a execução.

## Validação temporal dos cinco modelos

A rodada com GridSearchCV usa cinco folds estratificados e agrupados por prontuário nos 253 registros de 2015–2017. Na seção **GridSearchCV e teste temporal dos cinco modelos**, o app apresenta as sete métricas e as matrizes para os 178 registros de 2018, com limiar de 0,50 para as classificações.

[Notebook de reprodução](python/analise/validacao_2015_2018/Appendix_GridSearch_5_Modelos.ipynb)

## GitHub Pages

No repositório escolhido para o projeto, coloque os arquivos do ZIP na raiz
da branch `main`. Em **Settings → Pages**, selecione **Deploy from a branch**,
`main` e `/ (root)`. O link indicado pelo GitHub abre no navegador do celular.
Para verificar o formulário, use **Carregar caso fictício** e **Calcular
probabilidade**.

A distribuição contém a interface e os parâmetros agregados do modelo.
A planilha do estudo e os registros individuais ficam fora do repositório.
A página executa a estimativa no navegador, em memória durante a sessão.

## Modelo

- Treino com 253 registros de 2015 a 2017.
- Teste temporal com 178 registros de 2018 e AUC 0,793.
- A aba Teste 126 casos contém medições de proteínas. A sua inclusão depende
  de definir presença e ausência por marcador e reavaliar o modelo com esses dados.
