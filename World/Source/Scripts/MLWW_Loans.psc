Scriptname MLWW_Loans Hidden
{Mantella Living World - World: loans and debts made by talk (the Trade action's give_gold / ask_gold with loan_days).
On the NPC (StorageUtil, so it belongs to the save): MLWW_LoanOwed, gold the player owes them (below 0: gold they owe
the player), MLWW_LoanDay (the day lent), MLWW_LoanDue (the day it is due) and MLWW_LoanAsks (times an overdue lender
came to ask). Lenders the player owes are listed on None under MLWW_Lenders. Repayment is an ordinary give_gold or
ask_gold that clears the debt first. An overdue lender becomes a reason for World's initiative (they walk up when both
are in the same place), once a game day and at most MAX_ASKS times; Initiative's own pacing applies.}

int Function MAX_ASKS() global
	Return 3
EndFunction

; Gold the player owes akNpc (below 0: akNpc owes the player). A loan kept by the loan mod (MLWW_LoanMod) comes first.
int Function Owed(Actor akNpc) global
	int owed = MLWW_LoanMod.Owed(akNpc)
	If owed > 0
		Return owed
	EndIf
	Return StorageUtil.GetIntValue(akNpc, "MLWW_LoanOwed")
EndFunction

; A new loan: aiPlayerOwes gold the player now owes akNpc (below 0: lent to them), due in aiDays. Adds to an open loan
; the same way round; the due day is the later one. The loan mod, when installed, keeps what the player borrows, with
; aiRate percent interest.
Function Lend(Actor akNpc, int aiPlayerOwes, int aiDays, int aiRate = 0) global
	float now = Utility.GetCurrentGameTime()
	int owed = Owed(akNpc)
	If aiPlayerOwes > 0 && owed == 0 && MLWW_LoanMod.On() && MLWW_LoanMod.Make(akNpc, aiPlayerOwes, aiRate, aiDays)
		Return
	EndIf
	If owed == 0 || (owed > 0) != (aiPlayerOwes > 0)
		StorageUtil.SetFloatValue(akNpc, "MLWW_LoanDay", now)
		StorageUtil.SetIntValue(akNpc, "MLWW_LoanDayInt", now as int)  ; the fact's day (MLWW_Facts dates by whole days)
		StorageUtil.SetFloatValue(akNpc, "MLWW_LoanDue", now + aiDays)
		StorageUtil.SetIntValue(akNpc, "MLWW_LoanAsks", 0)
	ElseIf now + aiDays > StorageUtil.GetFloatValue(akNpc, "MLWW_LoanDue")
		StorageUtil.SetFloatValue(akNpc, "MLWW_LoanDue", now + aiDays)
	EndIf
	SetOwed(akNpc, owed + aiPlayerOwes)
EndFunction

; Gold that moved between the player and akNpc outside a loan: aiToNpc above 0 the player paid them, below 0 they paid
; the player. It pays off a debt the right way round first. Returns the clause for the result line, "" when no debt.
string Function Repay(Actor akNpc, int aiToNpc) global
	int owed = Owed(akNpc)
	If owed == 0 || (owed > 0) != (aiToNpc > 0)
		Return ""
	EndIf
	int paid = aiToNpc
	If Math.Abs(paid) > Math.Abs(owed)
		paid = owed
	EndIf
	If MLWW_LoanMod.Owed(akNpc) > 0
		MLWW_LoanMod.Pay(akNpc, paid)
	Else
		SetOwed(akNpc, owed - paid)
	EndIf
	int left = Math.Abs(owed - paid) as int
	string who = "the player's"
	If owed < 0
		who = akNpc.GetDisplayName() + "'s"
	EndIf
	If left == 0
		Return "; that repays " + who + " loan in full"
	EndIf
	Return "; that repays " + (Math.Abs(paid) as int) + " gold of " + who + " loan, " + left + " gold still unpaid"
EndFunction

; aiDays more to repay what the player owes; the loan mod adds its interest for it. False when nothing is owed.
bool Function MoreTime(Actor akNpc, int aiDays, int aiRate = 0, int aiTotal = 0) global
	If MLWW_LoanMod.Owed(akNpc) > 0
		Return MLWW_LoanMod.MoreTime(akNpc, aiDays, aiRate, aiTotal)
	ElseIf Owed(akNpc) <= 0
		Return false
	EndIf
	float from = Utility.GetCurrentGameTime()
	If StorageUtil.GetFloatValue(akNpc, "MLWW_LoanDue") > from
		from = StorageUtil.GetFloatValue(akNpc, "MLWW_LoanDue")
	EndIf
	StorageUtil.SetFloatValue(akNpc, "MLWW_LoanDue", from + aiDays)
	StorageUtil.SetIntValue(akNpc, "MLWW_LoanAsks", 0)
	Return true
EndFunction

Function SetOwed(Actor akNpc, int aiOwed) global
	If aiOwed == 0
		StorageUtil.UnsetIntValue(akNpc, "MLWW_LoanOwed")
		StorageUtil.UnsetFloatValue(akNpc, "MLWW_LoanDay")
		StorageUtil.UnsetIntValue(akNpc, "MLWW_LoanDayInt")
		StorageUtil.UnsetFloatValue(akNpc, "MLWW_LoanDue")
		StorageUtil.UnsetIntValue(akNpc, "MLWW_LoanAsks")
	Else
		StorageUtil.SetIntValue(akNpc, "MLWW_LoanOwed", aiOwed)
	EndIf
	If aiOwed > 0
		StorageUtil.FormListAdd(None, "MLWW_Lenders", akNpc, false)
	Else
		StorageUtil.FormListRemove(None, "MLWW_Lenders", akNpc, true)
	EndIf
EndFunction

bool Function Overdue(Actor akNpc) global
	Return Owed(akNpc) != 0 && Utility.GetCurrentGameTime() > StorageUtil.GetFloatValue(akNpc, "MLWW_LoanDue")
EndFunction

; The open loan as one exact line ("" when none): who lent what, when it is due and whether that day has passed.
string Function Text(Actor akNpc, string asPlayer) global
	If MLWW_LoanMod.Owed(akNpc) > 0
		Return MLWW_LoanMod.Text(akNpc, asPlayer)
	EndIf
	int owed = Owed(akNpc)
	If owed == 0
		Return ""
	EndIf
	int days = (StorageUtil.GetFloatValue(akNpc, "MLWW_LoanDue") - StorageUtil.GetFloatValue(akNpc, "MLWW_LoanDay")) as int
	string line = asPlayer + " borrowed gold from them, " + owed + " gold unpaid"
	If owed < 0
		line = "They borrowed gold from " + asPlayer + ", " + (-owed) + " gold unpaid"
	EndIf
	line += ", to be repaid within " + days + " days of the loan"
	If Overdue(akNpc)
		line += "; the repayment day has passed"
	EndIf
	Return line
EndFunction

; Overdue lenders get a reason to walk up (World's initiative), once a game day and at most MAX_ASKS times each.
; Switch loan_collect (world_settings.json, missing = on): off stops only the walk-up; the debt stays a fact.
Function CheckDebts(MLWW_Initiative akInitiative) global
	If !MLWW_Util.SettingOn("loan_collect")
		Return
	EndIf
	int today = Utility.GetCurrentGameTime() as int
	If StorageUtil.GetIntValue(None, "MLWW_LoanCheckDay", -1) == today
		Return
	EndIf
	StorageUtil.SetIntValue(None, "MLWW_LoanCheckDay", today)
	string player = MLWW_Util.PlayerName()
	int i = StorageUtil.FormListCount(None, "MLWW_Lenders")
	While i > 0
		i -= 1
		Actor lender = StorageUtil.FormListGet(None, "MLWW_Lenders", i) as Actor
		int asks = StorageUtil.GetIntValue(lender, "MLWW_LoanAsks")
		If lender && !lender.IsDead() && Owed(lender) > 0 && Overdue(lender) && asks < MAX_ASKS()
			StorageUtil.SetIntValue(lender, "MLWW_LoanAsks", asks + 1)
			akInitiative.WantToTell(lender, "wants back the " + Owed(lender) + " gold " + player + " borrowed; the repayment day has passed")
		EndIf
	EndWhile
EndFunction
