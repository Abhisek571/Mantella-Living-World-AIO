Scriptname MLWW_DebtText Hidden
{Mantella Living World - World: the ledger's rows in words (MLWW_Debts): the facts both people know, the player's notebook and
the sums in message boxes. Facts say what happened, never how anyone takes it.}

; A fact line is cut at 300 characters by the Hub.
int Function MAX_LENGTH() global
	Return 280
EndFunction

; "1,250 gold"
string Function Sum(int aiGold) global
	string digits = aiGold as string
	string out = ""
	int at = StringUtil.GetLength(digits)
	While at > 3
		out = "," + StringUtil.Substring(digits, at - 3, 3) + out
		at -= 3
	EndWhile
	Return StringUtil.Substring(digits, 0, at) + out + " gold"
EndFunction

string Function Days(int aiDays) global
	If aiDays == 1
		Return "1 day"
	EndIf
	Return aiDays + " days"
EndFunction

; Whole days from now until afDay, rounded up; below 0 it has passed.
int Function DaysUntil(float afDay) global
	Return Math.Ceiling(afDay - Utility.GetCurrentGameTime())
EndFunction

; " for the horse" of a typed debt between the player and akNpc, "" when it was a plain loan.
string Function For(Actor akNpc) global
	Return ForWhat(StorageUtil.GetStringValue(akNpc, "MLWW_LoanWhy"))
EndFunction

string Function ForWhat(string asWhy) global
	If asWhy == ""
		Return ""
	EndIf
	Return " for " + asWhy
EndFunction

; ---------------------------------------------------------------------------
; One row
; ---------------------------------------------------------------------------

string Function Row(int aiRow) global
	If MLWW_Debts.Is(aiRow, "owe")
		Return Debt(aiRow)
	ElseIf MLWW_Debts.Is(aiRow, "loan")
		Return ""  ; MLWW_Loans has its own line
	EndIf
	Return Contract(aiRow)
EndFunction

string Function Debt(int aiRow) global
	string who = MLWW_Debts.Text(aiRow, "who_name")
	string whom = MLWW_Debts.Text(aiRow, "whom_name")
	string why = ForWhat(MLWW_Debts.Text(aiRow, "why"))
	string ending = MLWW_Debts.Text(aiRow, "state")
	string whole = Sum(MLWW_Debts.Number(aiRow, "amount"))
	If ending == "paid"
		Return who + " paid " + whom + " back the " + whole + " owed" + why
	ElseIf ending == "paid_by_player"
		Return MLWW_Util.PlayerName() + " paid off the " + whole + " " + who + " owed " + whom + why
	ElseIf ending == "taken"
		Return MLWW_Util.PlayerName() + " took over the debt " + who + " had with " + whom + why
	EndIf
	string line = who + " owes " + whom + " " + Sum(MLWW_Debts.Left(aiRow)) + why
	If MLWW_Debts.Number(aiRow, "paid") > 0
		line += " (" + Sum(MLWW_Debts.Number(aiRow, "paid")) + " of it is paid)"
	EndIf
	line += ", " + DueText(MLWW_Debts.Day(aiRow, "due"))
	If MLWW_Debts.Number(aiRow, "letter") == 1
		line += ", " + who + " got a letter about it"
	EndIf
	int visits = MLWW_Debts.Number(aiRow, "visits")
	If visits > 0
		line += ", collectors came " + MLWW_Facts.Times(visits)
	EndIf
	Return line
EndFunction

string Function DueText(float afDue) global
	int left = DaysUntil(afDue)
	If left > 0
		Return "due in " + Days(left)
	ElseIf left == 0
		Return "due now"
	EndIf
	Return Days(-left) + " late"
EndFunction

string Function Contract(int aiRow) global
	string who = MLWW_Debts.Text(aiRow, "who_name")
	string whom = MLWW_Debts.Text(aiRow, "whom_name")
	string pay = Sum(MLWW_Debts.Number(aiRow, "amount")) + PayTime(MLWW_Debts.Number(aiRow, "first") == 1)
	string ending = MLWW_Debts.Text(aiRow, "state")
	If MLWW_Debts.Is(aiRow, "follow")
		string deal = "Agreed: " + who + " follows " + whom + " for " + Days(MLWW_Debts.Number(aiRow, "days")) + " for " + pay
		string served = Days(MLWW_Debts.Number(aiRow, "served"))
		If ending == "done"
			Return deal + "; the days are served"
		ElseIf ending == "left"
			Return deal + "; " + who + " left after " + served
		ElseIf ending == "dismissed"
			Return deal + "; " + whom + " ended it after " + served
		EndIf
		Return deal
	EndIf
	string task = "Agreed: " + who + " does a job for " + whom + " for " + pay + ": " + MLWW_Debts.Text(aiRow, "why")
	If ending == "done"
		Return task + "; it was done"
	ElseIf ending == "not_done"
		Return task + "; it was not done"
	EndIf
	Return task + "; " + DueText(MLWW_Debts.Day(aiRow, "due"))
EndFunction

string Function PayTime(bool abFirst) global
	If abFirst
		Return ", paid in advance"
	EndIf
	Return ", paid at the end"
EndFunction

; ---------------------------------------------------------------------------
; What one NPC knows
; ---------------------------------------------------------------------------

string Function Debts(Actor akNpc) global
	Return Join(akNpc, true)
EndFunction

string Function Contracts(Actor akNpc) global
	Return Join(akNpc, false)
EndFunction

; The same for somebody without a file of their own.
string Function Lines(Actor akNpc) global
	string debts = Debts(akNpc)
	string contracts = Contracts(akNpc)
	If debts != "" && contracts != ""
		Return debts + ". " + contracts
	EndIf
	Return debts + contracts
EndFunction

; Their rows as one line, the newest first, as many as fit.
string Function Join(Actor akNpc, bool abDebts) global
	string out = ""
	int i = MLWW_Debts.Count()
	While i > 0
		i -= 1
		int row = MLWW_Debts.At(i)
		If MLWW_Debts.Is(row, "owe") == abDebts && (MLWW_Debts.Side(row, "who") == akNpc || MLWW_Debts.Side(row, "whom") == akNpc)
			string line = Row(row)
			If line != "" && out == ""
				out = line
			ElseIf line != "" && StringUtil.GetLength(out) + StringUtil.GetLength(line) + 2 <= MAX_LENGTH()
				out += "; " + line
			EndIf
		EndIf
	EndWhile
	Return out
EndFunction

; ---------------------------------------------------------------------------
; The player's notebook (the loan mod's, when it can show other mods' lines)
; ---------------------------------------------------------------------------

; Written again as a whole whenever something changed.
Function WriteNotebook() global
	If !MLWW_LoanMod.ShowsLines()
		Return
	EndIf
	StorageUtil.StringListClear(None, "SOC_NotebookLines")
	int i = 0
	While i < StorageUtil.FormListCount(None, "MLWW_Borrowers")
		Actor borrower = StorageUtil.FormListGet(None, "MLWW_Borrowers", i) as Actor
		If borrower && !borrower.IsDead() && MLWW_Loans.TheyOwe(borrower) > 0
			AddLine(borrower.GetDisplayName() + " owes you " + Sum(MLWW_Loans.TheyOwe(borrower)) + For(borrower) + ", " + DueText(StorageUtil.GetFloatValue(borrower, "MLWW_LoanDue")))
		EndIf
		i += 1
	EndWhile
	i = 0
	While i < StorageUtil.FormListCount(None, "MLWW_Lenders")
		Actor lender = StorageUtil.FormListGet(None, "MLWW_Lenders", i) as Actor
		If lender && !lender.IsDead() && MLWW_Loans.Own(lender) > 0
			AddLine("You owe " + lender.GetDisplayName() + " " + Sum(MLWW_Loans.Own(lender)) + For(lender) + ", " + DueText(StorageUtil.GetFloatValue(lender, "MLWW_LoanDue")))
		EndIf
		i += 1
	EndWhile
	i = 0
	While i < MLWW_Debts.Count()
		int row = MLWW_Debts.At(i)
		If MLWW_Debts.IsOpen(row)
			AddLine(Row(row))
		EndIf
		i += 1
	EndWhile
	If StorageUtil.StringListCount(None, "SOC_NotebookLines") > 0
		MLWW_LoanMod.GiveNotebook()
	EndIf
EndFunction

Function AddLine(string asLine) global
	If asLine != ""
		StorageUtil.StringListAdd(None, "SOC_NotebookLines", asLine)
	EndIf
EndFunction
