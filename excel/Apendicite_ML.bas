Attribute VB_Name = "ApendiciteML"
Option Explicit

' Importe este módulo para uma cópia .xlsm da planilha e execute AnalisarApendicite.
Private Const OUTPUT_NAME As String = "ML_Resultados"
Private Const OUTPUT_MARK As String = "Análise de apendicite | Validação temporal"
Private Const FEATURES As Long = 6
Private Const TEST_YEAR As Long = 2018
Private Const TREE_COUNT As Long = 500
Private Const MIN_LEAF As Long = 12
Private Const BOOTSTRAPS As Long = 3000
Private Const SEED As Double = 26112026#
Private running As Boolean

Public Sub AnalisarApendicite()
    If running Then Exit Sub
    running = True
    Dim previousStatus As Variant, failure As String
    On Error GoTo Failed
    previousStatus = Application.StatusBar
    Dim book As Workbook, source As Worksheet, resultSheet As Worksheet
    Set book = ThisWorkbook
    Set source = FindSheet(book, "Form Responses 1")
    If source Is Nothing Then RaiseIssue "A aba Form Responses 1 não foi encontrada neste arquivo."
    Set resultSheet = FindSheet(book, OUTPUT_NAME)
    If Not resultSheet Is Nothing Then
        If IsError(resultSheet.Range("A1").Value2) Then RaiseIssue "Já existe uma aba ML_Resultados com conteúdo próprio."
        If CStr(resultSheet.Range("A1").Value2) <> OUTPUT_MARK Then RaiseIssue "Já existe uma aba ML_Resultados com conteúdo próprio."
    End If
    If book.ReadOnly Then RaiseIssue "Abra uma cópia editável da pasta de trabalho."

    Dim columns As Variant, lastRow As Long, col As Variant, bottom As Long
    columns = Array(1, 4, 5, 7, 9, 11, 13, 15, 20)
    lastRow = 1
    For Each col In columns
        bottom = source.Cells(source.Rows.Count, CLng(col)).End(xlUp).Row
        If bottom > lastRow Then lastRow = bottom
    Next col
    If lastRow < 2 Then RaiseIssue "A aba Form Responses 1 está sem registros."

    Dim data As Variant, report As Variant
    Application.StatusBar = "Apendicite: auditando Form Responses 1..."
    data = source.Range("A1:T" & lastRow).Value2
    report = RunAnalysis(data, book.Date1904, True)

    Application.StatusBar = "Apendicite: escrevendo os resultados..."
    If resultSheet Is Nothing Then
        Set resultSheet = book.Worksheets.Add(After:=book.Worksheets(book.Worksheets.Count))
        resultSheet.Name = OUTPUT_NAME
    End If
    WriteReport resultSheet, report
    resultSheet.Activate
    GoTo Finished

Failed:
    failure = Err.Description
Finished:
    On Error Resume Next
    Application.StatusBar = previousStatus
    running = False
    On Error GoTo 0
    If Len(failure) > 0 Then MsgBox failure, vbExclamation, "Análise de apendicite"
End Sub

Private Function FindSheet(ByVal book As Workbook, ByVal sheetName As String) As Worksheet
    Dim sheet As Worksheet
    For Each sheet In book.Worksheets
        If StrComp(sheet.Name, sheetName, vbTextCompare) = 0 Then
            Set FindSheet = sheet
            Exit Function
        End If
    Next sheet
End Function

Private Sub RaiseIssue(ByVal message As String)
    Err.Raise vbObjectError + 1740, "ApendiciteML", message
End Sub

Private Function ClinicalText(ByVal value As Variant) As String
    If IsError(value) Or IsNull(value) Then Exit Function
    Dim s As String
    s = LCase$(Trim$(CStr(value)))
    s = Replace(s, "ã", "a")
    s = Replace(s, "á", "a")
    s = Replace(s, "â", "a")
    s = Replace(s, "ç", "c")
    s = Replace(s, "é", "e")
    s = Replace(s, "í", "i")
    s = Replace(s, "ó", "o")
    s = Replace(s, "ú", "u")
    ClinicalText = s
End Function

Private Function IsNumber(ByVal value As Variant) As Boolean
    Select Case VarType(value)
        Case vbByte, vbInteger, vbLong, vbSingle, vbDouble, vbCurrency, vbDecimal
            IsNumber = True
    End Select
End Function

Private Function BinaryOutcome(ByVal value As Variant) As Long
    Select Case ClinicalText(value)
        Case "sim": BinaryOutcome = 1
        Case "nao": BinaryOutcome = 0
        Case Else: BinaryOutcome = -1
    End Select
End Function

Private Function PatientId(ByVal value As Variant) As String
    Dim s As String, i As Long, character As String, slash As Long
    s = Replace(ClinicalText(value), " ", "")
    s = Replace(Replace(Replace(s, vbTab, ""), vbCr, ""), vbLf, "")
    s = Replace(s, ChrW(160), "")
    i = InStr(1, s, ".", vbBinaryCompare)
    If i > 0 And i < Len(s) Then
        If Len(Replace(Mid$(s, i + 1), "0", "")) = 0 Then s = Left$(s, i - 1)
    End If
    For i = 1 To Len(s)
        character = Mid$(s, i, 1)
        If character = "/" Then
            If i = 1 Or i = Len(s) Or slash > 0 Then Exit Function
            slash = i
        ElseIf character < "0" Or character > "9" Then
            Exit Function
        End If
    Next i
    PatientId = s
End Function

Private Function CompactId(ByVal key As String) As String
    Dim slash As Long, base As String, suffix As String
    slash = InStr(1, key, "/", vbBinaryCompare)
    base = key
    If slash > 0 Then
        base = Left$(key, slash - 1)
        suffix = Mid$(key, slash + 1)
    End If
    Do While Left$(base, 1) = "0"
        base = Mid$(base, 2)
    Loop
    CompactId = base & suffix
End Function

Private Function DifferentFormats(ByVal a As String, ByVal b As String, _
                                  ByVal ca As String, ByVal cb As String) As Boolean
    If ca = cb Then
        DifferentFormats = True
    Else
        DifferentFormats = (Left$(a, Len(b) + 1) = b & "/") Or (Left$(b, Len(a) + 1) = a & "/")
    End If
End Function

Private Function ReadPredictors(ByRef data As Variant, ByVal row As Long, _
                                ByRef x() As Double, ByVal i As Long) As Boolean
    If Not IsNumber(data(row, 5)) Or Not IsNumber(data(row, 13)) Or Not IsNumber(data(row, 15)) Then Exit Function
    If CDbl(data(row, 5)) < 0 Or CDbl(data(row, 13)) <= 0 Or CDbl(data(row, 15)) <= 0 Then Exit Function

    Dim sex As String, migration As Long, blumberg As Long
    sex = ClinicalText(data(row, 7))
    If sex <> "feminino" And sex <> "masculino" Then Exit Function
    migration = BinaryOutcome(data(row, 9))
    blumberg = BinaryOutcome(data(row, 11))
    If migration < 0 Or blumberg < 0 Then Exit Function

    x(i, 1) = CDbl(data(row, 5))
    x(i, 2) = 0
    If sex = "masculino" Then x(i, 2) = 1
    x(i, 3) = migration
    x(i, 4) = blumberg
    x(i, 5) = CDbl(data(row, 13))
    x(i, 6) = CDbl(data(row, 15))
    ReadPredictors = True
End Function

Private Function HasRecord(ByRef data As Variant, ByVal row As Long) As Boolean
    Dim col As Variant
    For Each col In Array(1, 4, 5, 7, 9, 11, 13, 15, 20)
        If Not IsEmpty(data(row, CLng(col))) Then
            HasRecord = True
            Exit Function
        End If
    Next col
End Function

Private Function RunAnalysis(ByRef data As Variant, ByVal date1904 As Boolean, _
                             ByVal showProgress As Boolean) As Variant
    Dim headerColumns As Variant, headers As Variant, k As Long, header As String
    headerColumns = Array(1, 4, 5, 7, 9, 11, 13, 15, 20)
    headers = Array("timestamp", "prontuario (local)", "idade", "sexo", "migracao da dor", _
                    "blumberg", "dias com sintomas", "leucograma", "desfecho sim/nao")
    For k = LBound(headers) To UBound(headers)
        header = ClinicalText(data(1, CLng(headerColumns(k))))
        If Left$(header, Len(CStr(headers(k)))) <> CStr(headers(k)) Then
            RaiseIssue "Confira os cabeçalhos da aba Form Responses 1. A coluna " & headerColumns(k) & " mudou."
        End If
    Next k

    Dim capacity As Long: capacity = UBound(data, 1) - 1
    Dim x() As Double, y() As Long, timestamp() As Double, years() As Long
    Dim keys() As String, compact() As String, conflict() As Boolean, duplicate() As Boolean
    ReDim x(1 To capacity, 1 To FEATURES)
    ReDim y(1 To capacity)
    ReDim timestamp(1 To capacity)
    ReDim years(1 To capacity)
    ReDim keys(1 To capacity)
    ReDim compact(1 To capacity)
    ReDim conflict(1 To capacity)
    ReDim duplicate(1 To capacity)

    Dim epoch As Date, row As Long, total As Long, coded As Long, positive As Long
    Dim excluded(1 To 7) As Long, n As Long, i As Long, j As Long
    Dim label As Long, key As String, actualYear As Long, serial As Double
    epoch = DateSerial(1899, 12, 30)
    If date1904 Then epoch = DateSerial(1904, 1, 1)
    For row = 2 To UBound(data, 1)
        If HasRecord(data, row) Then
            total = total + 1
            label = BinaryOutcome(data(row, 20))
            key = PatientId(data(row, 4))
            i = n + 1
            If label >= 0 Then
                coded = coded + 1
                positive = positive + label
            End If
            If label < 0 Then
                excluded(1) = excluded(1) + 1
            ElseIf Len(key) = 0 Then
                excluded(2) = excluded(2) + 1
            ElseIf Not ReadPredictors(data, row, x, i) Then
                excluded(3) = excluded(3) + 1
            ElseIf Not IsNumber(data(row, 1)) Then
                excluded(4) = excluded(4) + 1
            Else
                serial = CDbl(data(row, 1))
                If serial < 1 Or serial >= 2950000# Then
                    excluded(4) = excluded(4) + 1
                Else
                    actualYear = Year(DateAdd("d", CLng(Fix(serial)), epoch))
                    If actualYear < 2015 Or actualYear > TEST_YEAR Then
                        excluded(5) = excluded(5) + 1
                    Else
                        n = i
                        keys(i) = key
                        compact(i) = CompactId(key)
                        timestamp(i) = serial
                        years(i) = actualYear
                        y(i) = label
                    End If
                End If
            End If
        End If
    Next row

    Dim same As Boolean
    For i = 1 To n
        For j = i + 1 To n
            If keys(i) = keys(j) Then
                same = (y(i) = y(j))
                For k = 1 To FEATURES
                    If x(i, k) <> x(j, k) Then same = False
                Next k
                If Not same Then
                    conflict(i) = True
                    conflict(j) = True
                ElseIf timestamp(i) <= timestamp(j) Then
                    duplicate(j) = True
                Else
                    duplicate(i) = True
                End If
            ElseIf DifferentFormats(keys(i), keys(j), compact(i), compact(j)) Then
                conflict(i) = True
                conflict(j) = True
            End If
        Next j
    Next i
    ' Propaga conflitos de formato para todos os registros com o mesmo prontuário.
    For i = 1 To n
        If conflict(i) Then
            For j = 1 To n
                If keys(i) = keys(j) Then conflict(j) = True
            Next j
        End If
    Next i

    Dim train() As Long, holdout() As Long, nt As Long, nv As Long, pt As Long, pv As Long
    Dim countByYear(2015 To 2018) As Long, posByYear(2015 To 2018) As Long
    ReDim train(1 To capacity)
    ReDim holdout(1 To capacity)
    For i = 1 To n
        If conflict(i) Then
            excluded(6) = excluded(6) + 1
        ElseIf duplicate(i) Then
            excluded(7) = excluded(7) + 1
        Else
            actualYear = years(i)
            countByYear(actualYear) = countByYear(actualYear) + 1
            posByYear(actualYear) = posByYear(actualYear) + y(i)
            If actualYear = TEST_YEAR Then
                nv = nv + 1
                holdout(nv) = i
                pv = pv + y(i)
            Else
                nt = nt + 1
                train(nt) = i
                pt = pt + y(i)
            End If
        End If
    Next i
    If pt = 0 Or pt = nt Or pv = 0 Or pv = nv Then
        RaiseIssue "O treino (2015 a 2017) e o teste (2018) precisam conter desfechos sim e não."
    End If

    Dim logistic() As Double, forest() As Double, reference() As Double, coefficients() As Double
    Dim scaledMean() As Double, scaledSd() As Double, scores(1 To 3, 1 To 9) As Double
    ReDim logistic(1 To nv)
    ReDim forest(1 To nv)
    ReDim reference(1 To nv)
    If showProgress Then Application.StatusBar = "Apendicite: treinando a regressão logística..."
    FitLogistic x, y, train, nt, holdout, nv, logistic, coefficients, scaledMean, scaledSd
    If showProgress Then Application.StatusBar = "Apendicite: treinando o Random Forest..."
    FitForest x, y, train, nt, holdout, nv, forest, showProgress
    For i = 1 To nv
        reference(i) = pt / nt
    Next i
    If showProgress Then Application.StatusBar = "Apendicite: avaliando os registros de 2018..."
    TestModels y, holdout, nv, logistic, forest, reference, scores

    Dim report(1 To 37, 1 To 10) As Variant
    report(1, 1) = OUTPUT_MARK
    report(2, 1) = "Pesquisa retrospectiva. Validação externa pendente."
    report(3, 1) = "Treino 2015–2017": report(3, 2) = nt
    report(3, 4) = "Teste 2018": report(3, 5) = nv
    report(4, 1) = "Base Form Responses 1. Desfecho registrado no campo Desfecho Sim/Não."
    report(6, 1) = "Modelo": report(6, 2) = "AUC"
    report(6, 3) = "IC95% inf.": report(6, 4) = "IC95% sup."
    report(6, 5) = "Sensib.": report(6, 6) = "Espec.": report(6, 7) = "Brier"
    report(6, 8) = "VP": report(6, 9) = "FN": report(6, 10) = "FP"
    report(7, 1) = "Regressão logística L2"
    report(8, 1) = "Random Forest (VBA)"
    report(9, 1) = "Referência constante"
    For i = 1 To 3
        For k = 1 To 9
            If i < 3 Or k = 1 Or k = 6 Then report(i + 6, k + 1) = scores(i, k)
        Next k
    Next i
    report(11, 1) = "Limiar descritivo de 50%. IC95% da AUC por 3.000 reamostragens estratificadas do teste."
    report(12, 1) = "A floresta em VBA usa outro gerador aleatório. A AUC pode diferir da versão Python."
    report(14, 1) = "Auditoria da base"
    report(15, 1) = "Registros da aba principal": report(15, 2) = total
    report(16, 1) = "Com desfecho binário": report(16, 2) = coded
    report(17, 1) = "Com desfecho sim": report(17, 2) = positive
    report(18, 1) = "Sem desfecho binário": report(18, 2) = excluded(1)
    report(19, 1) = "Sem prontuário válido": report(19, 2) = excluded(2)
    report(20, 1) = "Preditores inválidos/ausentes": report(20, 2) = excluded(3)
    report(21, 1) = "Sem data utilizável": report(21, 2) = excluded(4)
    report(22, 1) = "Ano fora do período": report(22, 2) = excluded(5)
    report(23, 1) = "Prontuário com conflito": report(23, 2) = excluded(6)
    report(24, 1) = "Repetição idêntica": report(24, 2) = excluded(7)
    report(25, 1) = "Incluídos": report(25, 2) = nt + nv
    report(15, 4) = "Ano": report(15, 5) = "Uso"
    report(15, 6) = "Registros": report(15, 7) = "Positivos"
    For actualYear = 2015 To 2018
        row = actualYear - 1999
        report(row, 4) = actualYear
        report(row, 5) = "Treino"
        If actualYear = TEST_YEAR Then report(row, 5) = "Teste"
        report(row, 6) = countByYear(actualYear)
        report(row, 7) = posByYear(actualYear)
    Next actualYear
    report(27, 1) = "Regressão logística ajustada no treino"
    report(28, 1) = "Variável": report(28, 2) = "Média": report(28, 3) = "Escala": report(28, 4) = "Coeficiente"
    report(29, 1) = "Intercepto": report(29, 4) = coefficients(0)
    Dim featureNames As Variant: featureNames = Array("Idade", "Sexo masculino", "Migração da dor", _
                                                      "Blumberg", "Log dos dias", "Log dos leucócitos")
    For k = 1 To FEATURES
        report(k + 29, 1) = featureNames(k - 1)
        report(k + 29, 2) = scaledMean(k)
        report(k + 29, 3) = scaledSd(k)
        report(k + 29, 4) = coefficients(k)
    Next k
    report(37, 1) = "Modelo exploratório de pesquisa. O desempenho foi avaliado no conjunto histórico de 2018."
    RunAnalysis = report
End Function

Private Function Probability(ByVal v As Double) As Double
    If v >= 0 Then
        Probability = 1# / (1# + Exp(-v))
    Else
        Dim e As Double: e = Exp(v)
        Probability = e / (1# + e)
    End If
End Function

Private Function LogLoss(ByVal v As Double, ByVal outcome As Long) As Double
    If v >= 0 Then
        LogLoss = Log(1# + Exp(-v)) + (1 - outcome) * v
    Else
        LogLoss = Log(1# + Exp(v)) - outcome * v
    End If
End Function

Private Function LinearScore(ByRef scaled() As Double, ByVal i As Long, ByRef beta() As Double) As Double
    Dim k As Long
    For k = 0 To FEATURES
        LinearScore = LinearScore + scaled(i, k) * beta(k)
    Next k
End Function

Private Function Objective(ByRef z() As Double, ByRef y() As Long, ByRef train() As Long, _
                           ByVal nt As Long, ByRef beta() As Double) As Double
    Dim i As Long, k As Long
    For i = 1 To nt
        Objective = Objective + LogLoss(LinearScore(z, i, beta), y(train(i)))
    Next i
    For k = 1 To FEATURES
        Objective = Objective + 0.5 * beta(k) * beta(k)
    Next k
End Function

Private Sub SolveNewtonStep(ByRef h() As Double, ByRef g() As Double, ByRef delta() As Double)
    Dim i As Long, j As Long, k As Long, pivot As Long
    Dim factor As Double, temporary As Double
    For k = 0 To FEATURES
        pivot = k
        For i = k + 1 To FEATURES
            If Abs(h(i, k)) > Abs(h(pivot, k)) Then pivot = i
        Next i
        If Abs(h(pivot, k)) < 0.000000000001 Then RaiseIssue "A matriz da regressão ficou singular."
        If pivot <> k Then
            For j = k To FEATURES
                temporary = h(k, j): h(k, j) = h(pivot, j): h(pivot, j) = temporary
            Next j
            temporary = g(k): g(k) = g(pivot): g(pivot) = temporary
        End If
        For i = k + 1 To FEATURES
            factor = h(i, k) / h(k, k)
            For j = k + 1 To FEATURES
                h(i, j) = h(i, j) - factor * h(k, j)
            Next j
            h(i, k) = 0#
            g(i) = g(i) - factor * g(k)
        Next i
    Next k
    For i = FEATURES To 0 Step -1
        temporary = g(i)
        For j = i + 1 To FEATURES
            temporary = temporary - h(i, j) * delta(j)
        Next j
        delta(i) = temporary / h(i, i)
    Next i
End Sub

Private Sub FitLogistic(ByRef x() As Double, ByRef y() As Long, ByRef train() As Long, ByVal nt As Long, _
                        ByRef holdout() As Long, ByVal nv As Long, ByRef predictions() As Double, _
                        ByRef beta() As Double, ByRef means() As Double, ByRef scales() As Double)
    Dim z() As Double, h() As Double, g() As Double, delta() As Double, trial() As Double
    ReDim z(1 To nt, 0 To FEATURES)
    ReDim beta(0 To FEATURES)
    ReDim means(1 To FEATURES)
    ReDim scales(1 To FEATURES)
    ReDim delta(0 To FEATURES)
    ReDim trial(0 To FEATURES)

    Dim i As Long, k As Long, j As Long, attempt As Long, iteration As Long
    Dim value As Double, p As Double, weight As Double, residual As Double
    Dim currentLoss As Double, stepSize As Double, maxDelta As Double, v As Double
    For i = 1 To nt
        z(i, 0) = 1#
        For k = 1 To FEATURES
            value = x(train(i), k)
            If k >= 5 Then value = Log(value)
            z(i, k) = value
            means(k) = means(k) + value
        Next k
    Next i
    For k = 1 To FEATURES
        means(k) = means(k) / nt
        For i = 1 To nt
            z(i, k) = z(i, k) - means(k)
            scales(k) = scales(k) + z(i, k) * z(i, k)
        Next i
        scales(k) = Sqr(scales(k) / nt)
        If scales(k) = 0 Then scales(k) = 1#
        For i = 1 To nt
            z(i, k) = z(i, k) / scales(k)
        Next i
    Next k

    ' Minimiza a perda logística com penalização L2 de força 1.
    For iteration = 1 To 60
        ReDim h(0 To FEATURES, 0 To FEATURES)
        ReDim g(0 To FEATURES)
        For i = 1 To nt
            p = Probability(LinearScore(z, i, beta))
            weight = p * (1# - p)
            residual = p - y(train(i))
            For k = 0 To FEATURES
                g(k) = g(k) + z(i, k) * residual
                For j = k To FEATURES
                    h(k, j) = h(k, j) + z(i, k) * z(i, j) * weight
                Next j
            Next k
        Next i
        For k = 1 To FEATURES
            h(k, k) = h(k, k) + 1#
            g(k) = g(k) + beta(k)
            For j = 0 To k - 1
                h(k, j) = h(j, k)
            Next j
        Next k
        SolveNewtonStep h, g, delta
        maxDelta = 0#
        For k = 0 To FEATURES
            If Abs(delta(k)) > maxDelta Then maxDelta = Abs(delta(k))
        Next k
        If maxDelta < 0.00000001 Then Exit For
        currentLoss = Objective(z, y, train, nt, beta)
        stepSize = 1#
        For attempt = 1 To 24
            For k = 0 To FEATURES
                trial(k) = beta(k) - stepSize * delta(k)
            Next k
            If Objective(z, y, train, nt, trial) <= currentLoss + 0.00000000001 Then Exit For
            stepSize = stepSize / 2#
        Next attempt
        If attempt > 24 Then RaiseIssue "A regressão logística não encontrou um passo estável."
        For k = 0 To FEATURES
            beta(k) = trial(k)
        Next k
    Next iteration
    If iteration > 60 Then RaiseIssue "A regressão logística não convergiu."

    For i = 1 To nv
        v = beta(0)
        For k = 1 To FEATURES
            value = x(holdout(i), k)
            If k >= 5 Then value = Log(value)
            v = v + beta(k) * (value - means(k)) / scales(k)
        Next k
        predictions(i) = Probability(v)
    Next i
End Sub

Private Function RandomIndex(ByRef state As Double, ByVal size As Long) As Long
    ' Park-Miller com operações exatas em Double para evitar estouro de Long.
    state = state * 16807#
    state = state - 2147483647# * Fix(state / 2147483647#)
    RandomIndex = 1 + CLng(Fix(size * state / 2147483647#))
End Function

Private Sub SortOrder(ByRef values() As Double, ByVal n As Long, ByRef sortIndex() As Long)
    Dim i As Long, j As Long
    ReDim sortIndex(1 To n)
    For i = 1 To n
        j = i - 1
        Do While j >= 1
            If values(sortIndex(j)) <= values(i) Then Exit Do
            sortIndex(j + 1) = sortIndex(j)
            j = j - 1
        Loop
        sortIndex(j + 1) = i
    Next i
End Sub

Private Sub SearchSplit(ByRef x() As Double, ByRef y() As Long, ByRef train() As Long, ByVal nt As Long, _
                        ByRef weights() As Long, ByRef nodeOf() As Long, ByRef sorted() As Long, _
                        ByVal node As Long, ByVal feature As Long, ByVal total As Long, _
                        ByVal positives As Long, ByVal distinct As Long, ByRef bestFeature As Long, _
                        ByRef bestCut As Double, ByRef bestValue As Double)
    Dim current As Double, prior As Double, value As Double, j As Long, i As Long, seen As Long
    Dim leftCount As Long, leftPos As Long, rightPos As Long, rightCount As Long
    For j = 1 To nt
        i = sorted(j, feature)
        If nodeOf(i) = node Then
            current = x(train(i), feature)
            If current > prior And seen >= MIN_LEAF And distinct - seen >= MIN_LEAF Then
                rightCount = total - leftCount
                rightPos = positives - leftPos
                value = (leftPos ^ 2 + (leftCount - leftPos) ^ 2) / leftCount + _
                        (rightPos ^ 2 + (rightCount - rightPos) ^ 2) / rightCount
                If value > bestValue + 0.00000000001 Then
                    bestValue = value
                    bestFeature = feature
                    bestCut = (current + prior) / 2#
                End If
            End If
            leftCount = leftCount + weights(i)
            leftPos = leftPos + weights(i) * y(train(i))
            seen = seen + 1
            prior = current
        End If
    Next j
End Sub

Private Sub FitForest(ByRef x() As Double, ByRef y() As Long, ByRef train() As Long, ByVal nt As Long, _
                      ByRef holdout() As Long, ByVal nv As Long, ByRef predictions() As Double, _
                      ByVal showProgress As Boolean)
    Dim sorted() As Long, rank() As Long, values() As Double, weights() As Long, nodeOf() As Long
    Dim splits(1 To 15) As Long, cuts(1 To 15) As Double, leaf(1 To 15) As Double, featuresBag(1 To FEATURES) As Long
    ReDim sorted(1 To nt, 1 To FEATURES)
    ReDim values(1 To nt)
    Dim state As Double: state = SEED
    Dim tree As Long, i As Long, k As Long, node As Long, feature As Long, pick As Long
    Dim count As Long, positives As Long, distinct As Long, bestValue As Double
    For k = 1 To FEATURES
        For i = 1 To nt
            values(i) = x(train(i), k)
        Next i
        SortOrder values, nt, rank
        For i = 1 To nt
            sorted(i, k) = rank(i)
        Next i
    Next k

    For tree = 1 To TREE_COUNT
        ReDim weights(1 To nt)
        ReDim nodeOf(1 To nt)
        Erase splits
        For i = 1 To nt
            k = RandomIndex(state, nt)
            weights(k) = weights(k) + 1
        Next i
        For i = 1 To nt
            If weights(i) > 0 Then nodeOf(i) = 1
        Next i
        For node = 1 To 15
            count = 0: positives = 0: distinct = 0
            For i = 1 To nt
                If nodeOf(i) = node Then
                    count = count + weights(i)
                    positives = positives + weights(i) * y(train(i))
                    distinct = distinct + 1
                End If
            Next i
            If count > 0 Then leaf(node) = positives / count
            If node < 8 And distinct >= 2 * MIN_LEAF And positives > 0 And positives < count Then
                For k = 1 To FEATURES
                    featuresBag(k) = k
                Next k
                bestValue = (positives ^ 2 + (count - positives) ^ 2) / count
                For k = 1 To FEATURES
                    pick = k - 1 + RandomIndex(state, FEATURES + 1 - k)
                    feature = featuresBag(pick)
                    featuresBag(pick) = featuresBag(k)
                    SearchSplit x, y, train, nt, weights, nodeOf, sorted, node, feature, count, _
                                positives, distinct, splits(node), cuts(node), bestValue
                    If k >= 2 And splits(node) <> 0 Then Exit For
                Next k
                If splits(node) <> 0 Then
                    For i = 1 To nt
                        If nodeOf(i) = node Then
                            nodeOf(i) = 2 * node
                            If x(train(i), splits(node)) > cuts(node) Then nodeOf(i) = 2 * node + 1
                        End If
                    Next i
                End If
            End If
        Next node
        For i = 1 To nv
            node = 1
            Do While splits(node) <> 0
                If x(holdout(i), splits(node)) <= cuts(node) Then
                    node = 2 * node
                Else
                    node = 2 * node + 1
                End If
            Loop
            predictions(i) = predictions(i) + leaf(node) / TREE_COUNT
        Next i
        If showProgress And tree Mod 100 = 0 Then
            Application.StatusBar = "Apendicite: Random Forest " & tree & "/" & TREE_COUNT
            DoEvents
        End If
    Next tree
End Sub

Private Function AucRanked(ByRef predictions() As Double, ByRef rank() As Long, ByRef outcome() As Long, _
                           ByRef weights() As Long, ByVal n As Long) As Double
    Dim j As Long, k As Long, i As Long, p As Long, q As Long
    Dim accumulated As Double, countPos As Long, countNeg As Long
    j = 1
    Do While j <= n
        p = 0: q = 0
        k = j
        Do While k <= n
            i = rank(k)
            If predictions(i) <> predictions(rank(j)) Then Exit Do
            If outcome(i) = 1 Then
                p = p + weights(i)
            Else
                q = q + weights(i)
            End If
            k = k + 1
        Loop
        accumulated = accumulated + p * (countNeg + q / 2#)
        countNeg = countNeg + q
        countPos = countPos + p
        j = k
    Loop
    AucRanked = accumulated / (CDbl(countPos) * countNeg)
End Function

Private Function PercentileSorted(ByRef values() As Double, ByRef order() As Long, _
                                  ByVal n As Long, ByVal p As Double) As Double
    Dim j As Long, v As Double
    v = 1# + (n - 1#) * p
    j = CLng(Fix(v))
    PercentileSorted = values(order(j)) + (v - j) * (values(order(j + 1)) - values(order(j)))
End Function

Private Sub ScoreOne(ByRef p() As Double, ByRef outcome() As Long, ByVal n As Long, _
                     ByVal row As Long, ByRef metrics() As Double)
    Dim i As Long, tp As Long, tn As Long, fp As Long, fn As Long
    For i = 1 To n
        metrics(row, 6) = metrics(row, 6) + (outcome(i) - p(i)) ^ 2 / n
        If p(i) >= 0.5 Then
            If outcome(i) = 1 Then tp = tp + 1 Else fp = fp + 1
        Else
            If outcome(i) = 1 Then fn = fn + 1 Else tn = tn + 1
        End If
    Next i
    metrics(row, 4) = tp / (tp + fn)
    metrics(row, 5) = tn / (tn + fp)
    metrics(row, 7) = tp: metrics(row, 8) = fn: metrics(row, 9) = fp
End Sub

Private Sub TestModels(ByRef y() As Long, ByRef holdout() As Long, ByVal n As Long, _
                       ByRef logistic() As Double, ByRef forest() As Double, ByRef reference() As Double, _
                       ByRef metrics() As Double)
    Dim bootL() As Double, bootF() As Double, rankL() As Long, rankF() As Long, sortedBoot() As Long
    Dim outcome() As Long, positives() As Long, negatives() As Long, weight() As Long
    Dim i As Long, np As Long, nn As Long, idx As Long, iteration As Long, state As Double
    state = SEED + 1#
    ReDim bootL(1 To BOOTSTRAPS)
    ReDim bootF(1 To BOOTSTRAPS)
    ReDim outcome(1 To n)
    ReDim positives(1 To n)
    ReDim negatives(1 To n)
    ReDim weight(1 To n)
    For i = 1 To n
        outcome(i) = y(holdout(i))
        weight(i) = 1
        If outcome(i) = 1 Then
            np = np + 1: positives(np) = i
        Else
            nn = nn + 1: negatives(nn) = i
        End If
    Next i
    SortOrder logistic, n, rankL
    SortOrder forest, n, rankF
    metrics(1, 1) = AucRanked(logistic, rankL, outcome, weight, n)
    metrics(2, 1) = AucRanked(forest, rankF, outcome, weight, n)
    metrics(3, 1) = 0.5
    ScoreOne logistic, outcome, n, 1, metrics
    ScoreOne forest, outcome, n, 2, metrics
    ScoreOne reference, outcome, n, 3, metrics
    ' Bootstrap estratificado da amostra de 2018, com os modelos ajustados fixos.
    For iteration = 1 To BOOTSTRAPS
        ReDim weight(1 To n)
        For i = 1 To np
            idx = positives(RandomIndex(state, np))
            weight(idx) = weight(idx) + 1
        Next i
        For i = 1 To nn
            idx = negatives(RandomIndex(state, nn))
            weight(idx) = weight(idx) + 1
        Next i
        bootL(iteration) = AucRanked(logistic, rankL, outcome, weight, n)
        bootF(iteration) = AucRanked(forest, rankF, outcome, weight, n)
    Next iteration
    SortOrder bootL, BOOTSTRAPS, sortedBoot
    metrics(1, 2) = PercentileSorted(bootL, sortedBoot, BOOTSTRAPS, 0.025)
    metrics(1, 3) = PercentileSorted(bootL, sortedBoot, BOOTSTRAPS, 0.975)
    SortOrder bootF, BOOTSTRAPS, sortedBoot
    metrics(2, 2) = PercentileSorted(bootF, sortedBoot, BOOTSTRAPS, 0.025)
    metrics(2, 3) = PercentileSorted(bootF, sortedBoot, BOOTSTRAPS, 0.975)
End Sub

Private Sub WriteReport(ByVal resultSheet As Worksheet, ByRef report As Variant)
    With resultSheet
        .Range("A1:J37").Value2 = report
        .Range("A1:J37").Font.Name = "Calibri"
        .Range("A1:J37").Font.Size = 11
        .Columns("A").ColumnWidth = 33
        .Columns("B:J").ColumnWidth = 12
        .Range("A1:J1").Font.Size = 15
        .Range("A1:J1").Font.Bold = True
        .Range("A1:J1").Interior.Color = RGB(229, 242, 238)
        .Range("A6:J6,A14:J14,D15:G15,A27:J28").Interior.Color = RGB(231, 239, 244)
        .Range("A6:J6,A14:J14,D15:G15,A27:J28,A3:E3,A25:B25").Font.Bold = True
        .Range("B7:D9,G7:G9").NumberFormat = "0.000"
        .Range("E7:F9").NumberFormat = "0.0%"
        .Range("B29:D35").NumberFormat = "0.000000"
        .Range("A1:J37").VerticalAlignment = xlCenter
        .Range("A1:J37").Rows.RowHeight = 18
        .Range("A1:J1").Rows.RowHeight = 25
    End With
End Sub
