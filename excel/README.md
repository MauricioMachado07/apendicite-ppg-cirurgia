# Macro de análise para Excel

O módulo [Apendicite_ML.bas](Apendicite_ML.bas) lê a aba `Form Responses 1`.
Ele treina os modelos com os registros de 2015 a 2017 e usa os registros de
2018 para avaliá-los. As métricas agregadas e os coeficientes são gravados na
aba `ML_Resultados`.

1. Salve uma cópia autorizada da planilha como pasta de trabalho habilitada
   para macro (`.xlsm`) e abra a cópia no Excel para Windows.
2. Pressione **Alt+F11** para abrir o Editor do Visual Basic. Com a pasta de
   trabalho da pesquisa selecionada, use **Arquivo → Importar arquivo** e
   selecione `Apendicite_ML.bas`.
3. Volte ao Excel, pressione **Alt+F8**, selecione `AnalisarApendicite` e
   clique em **Executar**. Confira a aba `ML_Resultados` e salve a cópia para
   importar essa aba no [app desktop](../python/desktop/).

A análise é retrospectiva. A validação externa permanece pendente.
