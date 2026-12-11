# Appendix — Métodos e resultados

## Métodos, fontes e limitações

### Modelo treinado na planilha

A regressão logística L2 do app (C = 0,010) foi treinada com 431 registros de 2015 a 2018. Uma versão ajustada apenas com 2015 a 2017 teve AUC de 0,805. Esse número vem do teste em 178 registros de 2018. A versão final precisa de avaliação em outra amostra. O modelo estima a classe positiva registrada na planilha, cuja definição clínica está em revisão.

O cálculo usa idade, sexo registrado, dias com sintomas, migração da dor, Blumberg e leucócitos do primeiro hemograma. A interface aceita as faixas observadas na base e aplica as mesmas transformações e os mesmos coeficientes do modelo em Python.

### Comparação experimental

Os cinco folds externos incluíram 431 casos elegíveis de 2015 a 2018. O ajuste de cada modelo ocorreu dentro dos folds de treino. No teste temporal, o ajuste usou 2015 a 2017 e a avaliação usou 2018. As duas avaliações compartilham registros.

**AUC ROC por modelo**

| Modelo | Ajustes | Média nos 5 folds | Teste de 2018 |
| --- | --- | --- | --- |
| Regressão logística | 8 | 0,834 | 0,805 |
| Rede neural (MLP) | 48 | 0,828 | 0,808 |
| CatBoost | 44 | 0,825 | 0,754 |
| XGBoost | 44 | 0,831 | 0,768 |
| Random Forest | 50 | 0,835 | 0,785 |

[Matrizes dos cinco folds](Matrizes_5_Folds.jpeg) · [Matrizes do teste de 2018](Matrizes_2018.jpeg)

### Proteínas em estudo

A aba *Teste 126 casos* registra concentrações de granzimas A e B, elafina, procalcitonina, orosomucoide, S100A12 e LRG1, com medições que variam por marcador. Para usar presença ou ausência no cálculo, será preciso definir esse critério para cada medida e treinar e avaliar um modelo com esses dados.

[Avaliação de modelos clínicos](https://pubmed.ncbi.nlm.nih.gov/38191193/) · [TRIPOD+AI](https://www.bmj.com/content/385/bmj-2023-078378)

### Modelo probabilístico do projeto

Baseado em *Apendicite, método probabilístico e marcadores: uma nova proposta* (2016, slides 34 e 49–53) e em *Appendix Valida Real Deal.xlsx* (abas “LR numbers” e “Form Responses 1”). A planilha usa 34% como probabilidade pré-teste fixa, com base na série histórica de 126 casos apresentada no projeto.

As chances pré-teste (p ÷ (1 − p)) são multiplicadas pelas seis razões de verossimilhança (LR). A probabilidade pós-teste resulta de chances pós-teste ÷ (1 + chances pós-teste). A multiplicação pressupõe independência condicional dos achados.

O protótipo usa os parâmetros da aba “LR numbers”. Alguns valores de idade e leucócitos usados nas linhas históricas divergem dessa aba. A tabela não define uma LR para exatamente 3.570 leucócitos/mm³ e o cálculo é bloqueado nesse caso. Os limites de 31% e 90% são referências históricas do modelo clínico, aplicadas antes do arredondamento.

### Escore de Alvarado

A planilha registra o total de Alvarado na aba “Teste 126 casos”. Aqui, o escore de 0 a 10 é reconstituído a partir de oito critérios individuais para fins de comparação. Cortes usados no formulário: temperatura oral ≥ 37,3 °C, leucócitos ≥ 10.000/mm³ e neutrófilos ≥ 75%.

[Alvarado, 1986](https://pubmed.ncbi.nlm.nih.gov/3963537/) · [Alberta Health Services, tabela 1](https://publicshare.albertahealthservices.ca/teams/policydocuments/1/klink-ckv-appendicitis-adult-emergency-department.pdf) · [Diretriz WSES, edição 2025](https://pubmed.ncbi.nlm.nih.gov/41604201/)

## GridSearchCV e teste temporal dos cinco modelos

A busca avaliou 185 configurações em 253 registros de 2015 a 2017. O `StratifiedGroupKFold` usou cinco folds, com os registros do mesmo prontuário no mesmo grupo. O `GridSearchCV` selecionou cada configuração pela AUC-ROC média desses folds. Os 178 registros de 2018 ficaram reservados para o teste temporal desta rodada.

No Random Forest, foram testadas 108 combinações de número de árvores, profundidade máxima, mínimo de amostras por folha e por divisão, e os critérios Gini e entropia. As grades dos outros modelos usaram parâmetros próprios de cada algoritmo.

As métricas de classificação usam limiar de 0,50. A AUC-ROC e o Brier Score usam as probabilidades. A AUC média dos folds serviu à seleção dos hiperparâmetros.

**Resultados da validação temporal de 2018**

| Modelo | Configurações | AUC média nos folds | Acurácia | Precisão | Sensibilidade | Especificidade | F1 | AUC-ROC | Brier Score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Regressão logística | 5 | 0,8508 | 0,7360 | 0,7063 | 0,8990 | 0,5316 | 0,7911 | 0,8050 | 0,1950 |
| Rede neural (MLP) | 24 | 0,8499 | 0,7303 | 0,7008 | 0,8990 | 0,5190 | 0,7876 | 0,8059 | 0,2019 |
| CatBoost | 24 | 0,8485 | 0,7191 | 0,7168 | 0,8182 | 0,5949 | 0,7642 | 0,7847 | 0,1884 |
| XGBoost | 24 | 0,8400 | 0,6966 | 0,7143 | 0,7576 | 0,6203 | 0,7353 | 0,7639 | 0,1969 |
| Random Forest | 108 | 0,8526 | 0,7416 | 0,7304 | 0,8485 | 0,6076 | 0,7850 | 0,7984 | 0,1881 |

**Contagens das matrizes de confusão de 2018**

| Modelo | Verdadeiros negativos | Falsos positivos | Falsos negativos | Verdadeiros positivos |
| --- | --- | --- | --- | --- |
| Regressão logística | 42 | 37 | 10 | 89 |
| Rede neural (MLP) | 41 | 38 | 10 | 89 |
| CatBoost | 47 | 32 | 18 | 81 |
| XGBoost | 49 | 30 | 24 | 75 |
| Random Forest | 48 | 31 | 15 | 84 |

[Baixar notebook de reprodução](python/analise/validacao_2015_2018/Appendix_GridSearch_5_Modelos.ipynb)

### CatBoost experimental no app

O app aplica o CatBoost ajustado nos 253 registros de 2015 a 2017, com 100 árvores, profundidade 2, taxa de aprendizado 0,03 e regularização L2 igual a 1. O JavaScript aplica o logaritmo natural a dias de sintomas e leucócitos, usa os mesmos seis preditores do treino e executa as árvores exportadas do CatBoost 1.2.10.

No app, o resultado do CatBoost é exibido como probabilidade estimada em porcentagem.

Na análise exploratória, o corte fixo de 0,3833142351399917 foi derivado nos folds de desenvolvimento para a meta de sensibilidade de 91%. O candidato foi escolhido após uma comparação exploratória em 2018. Nesse corte, o teste temporal teve 34 verdadeiros negativos, 45 falsos positivos, 6 falsos negativos e 93 verdadeiros positivos. A avaliação do corte em uma amostra independente está pendente.
