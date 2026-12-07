# Calculadora de apendicite

Protótipo de pesquisa do projeto do PPG em Cirurgia. O cálculo usa JavaScript
no navegador e inclui a regressão logística L2 e o CatBoost experimental,
ajustados em Python.
Use casos fictícios nesta versão. A avaliação foi interna, com separação temporal.

## Código-fonte

| Componente | Onde encontrar |
| --- | --- |
| Treinamento e avaliação em Python | [python/analise](python/analise/) |
| Aplicativo desktop em Python | [python/desktop](python/desktop/) |
| Macro de análise em VBA para Excel | [excel](excel/) |

Para reproduzir a análise, use uma cópia autorizada da planilha no seu
computador. Os scripts geram os resultados na pasta escolhida durante a execução.

## Métodos e resultados

A documentação reúne as duas rodadas de avaliação, as sete métricas do teste temporal, as matrizes de confusão e os materiais para reprodução.

[Consultar métodos, fontes e resultados](METODOS_E_RESULTADOS.md)

## GitHub Pages

No repositório escolhido para o projeto, coloque os arquivos do ZIP na raiz
da branch `main`. Em **Settings → Pages**, selecione **Deploy from a branch**,
`main` e `/ (root)`. O link indicado pelo GitHub abre no navegador do celular.
Para verificar o formulário, use **Carregar caso fictício** e **Calcular
probabilidade**.

A distribuição contém a interface e os parâmetros agregados do modelo.
A planilha do estudo e os registros individuais ficam fora do repositório.
A página executa a estimativa no navegador, em memória durante a sessão.
