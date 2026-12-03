Scriptname MLWW_Loans Hidden
{Mantella Living World - World: what the player and one NPC owe each other: loans made by talk (the Trade action's give_gold /
ask_gold with loan_days), typed debts and contract pay (MLWW_Ledger).
On the NPC (StorageUtil, so it belongs to the save): MLWW_LoanOwed, gold the player owes them (below 0: gold they owe the
player), MLWW_LoanDay (the day lent), MLWW_LoanDue (the day it is due), MLWW_LoanAsks (letters sent for it) and
MLWW_LoanLetterDue (the due day the last letter was for) and MLWW_LoanWhy (what a typed debt is for). Listed on None:
MLWW_Lenders (the player owes them) and MLWW_Borrowers (they owe the player). What the player borrows with the loan mod
installed is kept there (MLWW_LoanMod); both can be open at once, then what is owed is the sum. Repayment is an ordinary
give_gold or ask_gold that clears the debt first. An overdue lender writes a letter (MLWW_Ledger).}

int Function MOST() global
	Return 1000000000
EndFunction

; Gold kept here: above 0 the player owes akNpc, below 0 akNpc owes the player.
int Function Own(Actor akNpc) global
	Return StorageUtil.GetIntValue(akNpc, "MLWW_LoanOwed")
EndFunction

; Gold the player owes akNpc (below 0: akNpc owes the player).
int Function Owed(Actor akNpc) global
	int own = Own(akNpc)
	int inLoanMod = MLWW_LoanMod.Owed(akNpc)
	If inLoanMod > 0 && own > 0
		Return Sum(inLoanMod, own)
	ElseIf inLoanMod > 0
		Return inLoanMod
	EndIf
	Return own
EndFunction

; Gold akNpc owes the player, also while the player owes them a loan of the loan mod.
int Function TheyOwe(Actor akNpc) global
	int own = Own(akNpc)
	If own < 0
		Return -own
	EndIf
	Return 0
EndFunction

; Added up without running over what the game can hold.
int Function Sum(int aiOne, int aiOther) global
	float total = (aiOne as float) + aiOther
	If total > MOST()
		Return MOST()
	ElseIf total < -MOST()
		Return -MOST()
	EndIf
	Return aiOne + aiOther
EndFunction

int Function Smaller(int aiOne, int aiOther) global
	If aiOne < aiOther
		Return aiOne
	EndIf
	Return aiOther
EndFunction

; A new debt: aiPlayerOwes gold the player now owes akNpc (below 0: akNpc owes the player), due in aiDays. First it is set off
; against what is owed the other way round; the rest adds to an open debt, the due day is the later one. The loan mod, when
; installed, keeps what the player borrows, with aiRate percent interest. asWhy: what it is for. No gold moves here.
Function Lend(Actor akNpc, int aiPlayerOwes, int aiDays, int aiRate = 0, string asWhy = "") global
	int rest = aiPlayerOwes
	If rest < 0
		int inLoanMod = MLWW_LoanMod.Owed(akNpc)
		If inLoanMod > 0
			int settled = Smaller(-rest, inLoanMod)
			MLWW_LoanMod.Pay(akNpc, settled)
			rest += settled
		EndIf
		If rest < 0 && Own(akNpc) > 0
			int offset = Smaller(-rest, Own(akNpc))
			SetOwed(akNpc, Own(akNpc) - offset)
			rest += offset
		EndIf
	ElseIf TheyOwe(akNpc) > 0
		int set = Smaller(rest, TheyOwe(akNpc))
		SetOwed(akNpc, Own(akNpc) + set)
		rest -= set
	EndIf
	If rest == 0 || (rest > 0 && MLWW_LoanMod.On() && MLWW_LoanMod.Owed(akNpc) <= 0 && MLWW_LoanMod.Make(akNpc, rest, aiRate, aiDays))
		Return
	EndIf
	float now = Utility.GetCurrentGameTime()
	int own = Own(akNpc)
	If own == 0
		StorageUtil.SetFloatValue(akNpc, "MLWW_LoanDay", now)
		StorageUtil.SetIntValue(akNpc, "MLWW_LoanDayInt", now as int)  ; the fact's day (MLWW_Facts dates by whole days)
		StorageUtil.SetFloatValue(akNpc, "MLWW_LoanDue", now + aiDays)
		StorageUtil.SetIntValue(akNpc, "MLWW_LoanAsks", 0)
		StorageUtil.UnsetStringValue(akNpc, "MLWW_LoanWhy")
	ElseIf now + aiDays > StorageUtil.GetFloatValue(akNpc, "MLWW_LoanDue")
		StorageUtil.SetFloatValue(akNpc, "MLWW_LoanDue", now + aiDays)
	EndIf
	If asWhy != ""
		StorageUtil.SetStringValue(akNpc, "MLWW_LoanWhy", asWhy)
	EndIf
	SetOwed(akNpc, Sum(own, rest))
EndFunction

; Gold that moved between the player and akNpc outside a loan: aiToNpc above 0 the player paid them, below 0 they paid
; the player. It pays off a debt the right way round first (the loan mod's before ours). Returns the clause for the result
; line, "" when no debt.
string Function Repay(Actor akNpc, int aiToNpc) global
	int owed = Owed(akNpc)
	int given = aiToNpc
	string who = "the player's"
	If aiToNpc < 0
		owed = TheyOwe(akNpc)
		given = -aiToNpc
		who = akNpc.GetDisplayName() + "'s"
	EndIf
	If owed <= 0 || given <= 0
		Return ""
	EndIf
	int paid = Smaller(given, owed)
	If aiToNpc < 0
		SetOwed(akNpc, Own(akNpc) + paid)
	Else
		int rest = paid
		int inLoanMod = MLWW_LoanMod.Owed(akNpc)
		If inLoanMod > 0
			int first = Smaller(rest, inLoanMod)
			MLWW_LoanMod.Pay(akNpc, first)
			rest -= first
		EndIf
		If rest > 0
			SetOwed(akNpc, Own(akNpc) - rest)
		EndIf
	EndIf
	If paid == owed
		Return "; that repays " + who + " loan in full"
	EndIf
	Return "; that repays " + paid + " gold of " + who + " loan, " + (owed - paid) + " gold still unpaid"
EndFunction

; aiDays more to repay what the player owes; the loan mod adds its interest for it. False when nothing is owed.
bool Function MoreTime(Actor akNpc, int aiDays, int aiRate = 0, int aiTotal = 0) global
	bool given = false
	If MLWW_LoanMod.Owed(akNpc) > 0
		given = MLWW_LoanMod.MoreTime(akNpc, aiDays, aiRate, aiTotal)
	EndIf
	If Own(akNpc) <= 0
		Return given
	EndIf
	float from = Utility.GetCurrentGameTime()
	If StorageUtil.GetFloatValue(akNpc, "MLWW_LoanDue") > from
		from = StorageUtil.GetFloatValue(akNpc, "MLWW_LoanDue")
	EndIf
	StorageUtil.SetFloatValue(akNpc, "MLWW_LoanDue", from + aiDays)
	Return true
EndFunction

; Below 0: they owe the player. The lists, the ledger's clock and the notebook follow.
Function SetOwed(Actor akNpc, int aiOwed) global
	If aiOwed == 0
		StorageUtil.UnsetIntValue(akNpc, "MLWW_LoanOwed")
		StorageUtil.UnsetFloatValue(akNpc, "MLWW_LoanDay")
		StorageUtil.UnsetIntValue(akNpc, "MLWW_LoanDayInt")
		StorageUtil.UnsetFloatValue(akNpc, "MLWW_LoanDue")
		StorageUtil.UnsetIntValue(akNpc, "MLWW_LoanAsks")
		StorageUtil.UnsetFloatValue(akNpc, "MLWW_LoanLetterDue")
		StorageUtil.UnsetStringValue(akNpc, "MLWW_LoanWhy")
	Else
		StorageUtil.SetIntValue(akNpc, "MLWW_LoanOwed", aiOwed)
	EndIf
	Listed("MLWW_Lenders", akNpc, aiOwed > 0)
	Listed("MLWW_Borrowers", akNpc, aiOwed < 0)
	MLWW_DebtText.WriteNotebook()
	MLWW_Ledger.WakeUp()
EndFunction

Function Listed(string asList, Actor akNpc, bool abOn) global
	If abOn
		StorageUtil.FormListAdd(None, asList, akNpc, false)
	Else
		StorageUtil.FormListRemove(None, asList, akNpc, true)
	EndIf
EndFunction

; The debt kept here has passed its day (the loan mod looks after its own).
bool Function Overdue(Actor akNpc) global
	Return Own(akNpc) != 0 && Utility.GetCurrentGameTime() > StorageUtil.GetFloatValue(akNpc, "MLWW_LoanDue")
EndFunction

; The open debts as one exact line ("" when none): who has a debt with whom, how much, when it is due and whether that day has passed.
string Function Text(Actor akNpc, string asPlayer) global
	string line = OwnText(akNpc, asPlayer)
	If MLWW_LoanMod.Owed(akNpc) <= 0
		Return line
	ElseIf line == ""
		Return MLWW_LoanMod.Text(akNpc, asPlayer)
	EndIf
	Return line + "; also " + MLWW_LoanMod.Text(akNpc, asPlayer)
EndFunction

string Function OwnText(Actor akNpc, string asPlayer) global
	int owed = Own(akNpc)
	If owed == 0
		Return ""
	EndIf
	int days = Math.Floor(StorageUtil.GetFloatValue(akNpc, "MLWW_LoanDue") - StorageUtil.GetFloatValue(akNpc, "MLWW_LoanDay") + 0.5)
	string line = asPlayer + " has a debt to them" + MLWW_DebtText.For(akNpc) + ", " + owed + " gold unpaid"
	If owed < 0
		line = "They have a debt to " + asPlayer + MLWW_DebtText.For(akNpc) + ", " + (-owed) + " gold unpaid"
	EndIf
	line += ", to be repaid within " + days + " days"
	If Overdue(akNpc)
		line += "; the repayment day has passed"
	EndIf
	Return line
EndFunction
