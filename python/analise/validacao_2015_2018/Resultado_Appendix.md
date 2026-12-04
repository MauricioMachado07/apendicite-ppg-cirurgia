# Appendix — comparação ampliada dos modelos

A coorte inclui os registros da aba “Form Responses 1” de 2015 a 2018 com desfecho binário e seis preditores válidos. Dos 464 registros datados nesse período, 33 estavam sem desfecho registrado. Foram incluídos 113 casos de 2015, 97 de 2016, 43 de 2017 e 178 de 2018. A aba “LR numbers” fornece parâmetros do escore. “Sheet1” sobrepõe prontuários e usa um campo de desfecho em texto. “Teste 126 casos” reúne uma série histórica e medições de proteínas. As duas abas de casos exigiriam harmonização do desfecho e revisão de duplicidades para entrar na mesma coorte.

As estimativas abaixo usam validação cruzada estratificada e agrupada por prontuário em cinco folds externos, com quatro folds internos para ajuste. A conferência temporal usa ajuste em cinco folds de 2015–2017 e teste em 2018. Essas duas avaliações compartilham registros. Cada matriz usa 0,50 como limiar exploratório.

Foram testadas 194 configurações distintas entre os cinco modelos. A busca combina as grades originais com uma amostra adicional de hiperparâmetros. A rede usa o otimizador L-BFGS. Houve 89 avisos de limite de iterações nos ajustes da rede neural.

| Modelo | Ajustes | AUC média nos 5 folds | AUC em 2018 | Brier em 2018 |
|---|---:|---:|---:|---:|
| Regressão logística | 8 | 0,834 | 0,805 | 0,195 |
| Rede neural (MLP) | 48 | 0,828 | 0,808 | 0,246 |
| CatBoost | 44 | 0,825 | 0,754 | 0,201 |
| XGBoost | 44 | 0,831 | 0,768 | 0,195 |
| Random Forest | 50 | 0,835 | 0,785 | 0,189 |

No teste temporal, a rede neural obteve a maior AUC e classificou os 178 casos como positivos a 0,50. As diferenças de AUC entre os líderes são pequenas e descritivas.

O escore Appendix abre por padrão. A regressão logística permanece como opção experimental do app, com C = 0,01 selecionado em cinco folds e treino final em todos os 431 casos elegíveis de 2015 a 2018. A avaliação temporal da tabela corresponde ao ajuste anterior ao treino final. O modelo final precisa de nova avaliação. O alvo é o desfecho positivo registrado na planilha.

A versão local foi preparada a partir dos arquivos da raiz do repositório GitHub.
