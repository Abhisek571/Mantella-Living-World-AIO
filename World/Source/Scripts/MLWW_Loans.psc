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
	AddDebt(akNpc, aiPlayerOwes, aiDays, aiRate, asWhy)
	TrimAhead(akNpc, aiPlayerOwes < 0)
EndFunction

Function AddDebt(Actor akNpc, int aiPlayerOwes, int aiDays, int aiRate, string asWhy) global
	int rest = aiPlayerOwes
	If rest < 0
		int inLoanMod = MLWW_LoanMod.Owed(akNpc)
		If inLoanMod > 0
			int settled = Smaller(-rest, inLoanMod)
			MLWW_LoanMod.Pay(akNpc, settled)
			SetOffInLoanMod(akNpc, settled)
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
		NewTerms(akNpc, aiDays)
	ElseIf now + aiDays > StorageUtil.GetFloatValue(akNpc, "MLWW_LoanDue")
		StorageUtil.SetFloatValue(akNpc, "MLWW_LoanDue", now + aiDays)
	EndIf
	If asWhy != ""
		StorageUtil.SetStringValue(akNpc, "MLWW_LoanWhy", asWhy)
	EndIf
	SetOwed(akNpc, Sum(own, rest))
EndFunction

; A debt that begins today.
Function NewTerms(Actor akNpc, int aiDays) global
	float now = Utility.GetCurrentGameTime()
	StorageUtil.SetFloatValue(akNpc, "MLWW_LoanDay", now)
	StorageUtil.SetIntValue(akNpc, "MLWW_LoanDayInt", now as int)  ; the fact's day (MLWW_Facts dates by whole days)
	StorageUtil.SetFloatValue(akNpc, "MLWW_LoanDue", now + aiDays)
	StorageUtil.SetIntValue(akNpc, "MLWW_LoanAsks", 0)
	StorageUtil.UnsetStringValue(akNpc, "MLWW_LoanWhy")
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
	int left = owed - paid
	If aiToNpc < 0
		SetOwed(akNpc, Own(akNpc) + paid)
		NotePaid(akNpc, false, false, paid)
	Else
		int rest = PayLoanMod(akNpc, PayLoanMod(akNpc, given))  ; twice: the first one can add interest that was due
		NotePaid(akNpc, true, true, given - rest)
		int own = Smaller(rest, Own(akNpc))
		If own > 0
			SetOwed(akNpc, Own(akNpc) - own)
			NotePaid(akNpc, true, false, own)
			rest -= own
		EndIf
		paid = given - rest
		left = Owed(akNpc)
	EndIf
	If left <= 0
		Return "; that repays " + who + " loan in full"
	EndIf
	Return "; that repays " + paid + " gold of " + who + " loan, " + left + " gold still unpaid"
EndFunction

; Pays as much of aiGold as the loan mod says is owed now. Returns what is left of it.
int Function PayLoanMod(Actor akNpc, int aiGold) global
	int pays = Smaller(aiGold, MLWW_LoanMod.Owed(akNpc))
	If pays <= 0
		Return aiGold
	EndIf
	MLWW_LoanMod.Pay(akNpc, pays)
	Return aiGold - pays
EndFunction

; ---------------------------------------------------------------------------
; Taking back one typed debt among others
; ---------------------------------------------------------------------------

; The debt of aiRow (kind loan), as Lend; the row remembers what TakeBack needs: open, what nobody paid of it yet; ahead, debt
; the same way round that no row knows and that payments clear before this one; in_mod, the loan mod keeps it; offset, what of it was set off against a
; debt the other way round while it is there; and the reason and due day before it.
Function LendTyped(int aiRow, Actor akNpc, int aiPlayerOwes, int aiDays, string asWhy) global
	int ownBefore = Own(akNpc)
	bool modEmpty = MLWW_LoanMod.Owed(akNpc) <= 0
	int older = Untyped(akNpc, aiPlayerOwes > 0, ownBefore)
	older -= Smaller(older, TypedSum(akNpc, aiPlayerOwes > 0, "ahead"))
	string whyBefore = StorageUtil.GetStringValue(akNpc, "MLWW_LoanWhy")
	float dueBefore = StorageUtil.GetFloatValue(akNpc, "MLWW_LoanDue")
	AddDebt(akNpc, aiPlayerOwes, aiDays, 0, asWhy)
	If aiPlayerOwes > 0 && modEmpty && MLWW_LoanMod.Owed(akNpc) > 0
		MLWW_Debts.SetNumber(aiRow, "in_mod", 1)
		If ownBefore < 0
			MLWW_Debts.SetNumber(aiRow, "offset", -ownBefore)
		EndIf
	ElseIf ownBefore != 0 && (ownBefore > 0) == (aiPlayerOwes > 0)
		MLWW_Debts.SetText(aiRow, "why_before", whyBefore)
		MLWW_Debts.SetDay(aiRow, "due_before", dueBefore)
	EndIf
	If MLWW_Debts.Number(aiRow, "in_mod") != 1
		MLWW_Debts.SetNumber(aiRow, "ahead", older)
	EndIf
	MLWW_Debts.SetDay(aiRow, "due_with", StorageUtil.GetFloatValue(akNpc, "MLWW_LoanDue"))
	MLWW_Debts.SetNumber(aiRow, "open", Math.Abs(aiPlayerOwes) as int)
	MLWW_Debts.SetNumber(aiRow, "tracked", 1)  ; last; rows of older versions do not have it
EndFunction

; A typed debt of this kind with akNpc that remembers what is open.
bool Function IsTyped(int aiRow, Actor akNpc, bool abPlayerOwes, bool abInLoanMod) global
	string side = "who"
	If abPlayerOwes
		side = "whom"
	EndIf
	Return MLWW_Debts.Is(aiRow, "loan") && MLWW_Debts.Number(aiRow, "tracked") == 1 && MLWW_Debts.Side(aiRow, side) == akNpc \
			&& (MLWW_Debts.Number(aiRow, "in_mod") == 1) == abInLoanMod
EndFunction

; One value ("open" or "ahead") of all typed debts this way round that are kept here, added up.
int Function TypedSum(Actor akNpc, bool abPlayerOwes, string asField) global
	int total = 0
	int i = 0
	While i < MLWW_Debts.Count()
		int row = MLWW_Debts.At(i)
		If IsTyped(row, akNpc, abPlayerOwes, false)
			total = Sum(total, MLWW_Debts.Number(row, asField))
		EndIf
		i += 1
	EndWhile
	Return total
EndFunction

; Debt this way round that no row knows: aiOwn (as Own) without the typed debts of both ways.
int Function Untyped(Actor akNpc, bool abPlayerOwes, int aiOwn) global
	int thisWay = aiOwn
	If !abPlayerOwes
		thisWay = -aiOwn
	EndIf
	int left = Sum(Sum(thisWay, -TypedSum(akNpc, abPlayerOwes, "open")), TypedSum(akNpc, !abPlayerOwes, "open"))
	If left < 0
		Return 0
	EndIf
	Return left
EndFunction

; Older debt that was set off is no longer ahead of a typed one.
Function TrimAhead(Actor akNpc, bool abPlayerOwes) global
	int left = Untyped(akNpc, abPlayerOwes, Own(akNpc))
	int i = 0
	While i < MLWW_Debts.Count()
		int row = MLWW_Debts.At(i)
		If IsTyped(row, akNpc, abPlayerOwes, false)
			int ahead = Smaller(left, MLWW_Debts.Number(row, "ahead"))
			MLWW_Debts.SetNumber(row, "ahead", ahead)
			left -= ahead
		EndIf
		i += 1
	EndWhile
EndFunction

; aiGold was paid: the oldest debt first.
Function NotePaid(Actor akNpc, bool abPlayerPaid, bool abInLoanMod, int aiGold) global
	int rest = aiGold
	int untyped = 0
	If !abInLoanMod
		int change = aiGold
		If !abPlayerPaid
			change = -aiGold
		EndIf
		untyped = Untyped(akNpc, abPlayerPaid, Sum(Own(akNpc), change))  ; as it was before the payment
	EndIf
	int i = 0
	While rest > 0 && i < MLWW_Debts.Count()
		int row = MLWW_Debts.At(i)
		If IsTyped(row, akNpc, abPlayerPaid, abInLoanMod)
			int toOlder = Smaller(Smaller(rest, untyped), MLWW_Debts.Number(row, "ahead"))
			MLWW_Debts.SetNumber(row, "ahead", MLWW_Debts.Number(row, "ahead") - toOlder)
			int toThis = Smaller(rest - toOlder, MLWW_Debts.Number(row, "open"))
			MLWW_Debts.SetNumber(row, "open", MLWW_Debts.Number(row, "open") - toThis)
			rest -= toOlder + toThis
			untyped -= toOlder
		EndIf
		i += 1
	EndWhile
EndFunction

; What akNpc now owes the player was set off against their loan in the loan mod.
Function SetOffInLoanMod(Actor akNpc, int aiGold) global
	int i = 0
	While i < MLWW_Debts.Count()
		int row = MLWW_Debts.At(i)
		If IsTyped(row, akNpc, true, true)
			MLWW_Debts.SetNumber(row, "offset", MLWW_Debts.Number(row, "offset") + aiGold)
		EndIf
		i += 1
	EndWhile
EndFunction

; The typed debt of aiRow was never made: what is open of it goes, and what it was set off against is owed again. Other debts
; stay as they are, and gold that was paid stays paid.
Function TakeBack(int aiRow, Actor akNpc, bool abPlayerOwes) global
	If MLWW_Debts.Number(aiRow, "tracked") != 1
		int amount = MLWW_Debts.Number(aiRow, "amount")
		If !abPlayerOwes
			amount = -amount
		EndIf
		Repay(akNpc, amount)
		Return
	EndIf
	int gone = MLWW_Debts.Number(aiRow, "open")
	bool inLoanMod = MLWW_Debts.Number(aiRow, "in_mod") == 1
	If inLoanMod
		int unpaid = PayLoanMod(akNpc, gone)
		gone = Smaller(unpaid, MLWW_Debts.Number(aiRow, "offset"))  ; more than that was paid in the loan mod itself
	EndIf
	If gone > 0
		TakeFromOwn(aiRow, akNpc, abPlayerOwes, gone)
	EndIf
	If !inLoanMod
		ForgetInLaterRows(aiRow, akNpc, abPlayerOwes)
	EndIf
EndFunction

Function TakeFromOwn(int aiRow, Actor akNpc, bool abPlayerOwes, int aiGold) global
	int own = Own(akNpc)
	int left = Sum(own, aiGold)
	If abPlayerOwes
		left = Sum(own, -aiGold)
	EndIf
	If left != 0 && (own == 0 || (own > 0) != (left > 0))
		NewTerms(akNpc, MLWW_Debts.Number(aiRow, "days"))  ; owed the other way round again
	ElseIf MLWW_Debts.Number(aiRow, "in_mod") != 1 && MLWW_Debts.Day(aiRow, "due_before") > 0.0
		If StorageUtil.GetStringValue(akNpc, "MLWW_LoanWhy") == MLWW_Debts.Text(aiRow, "why")
			StorageUtil.SetStringValue(akNpc, "MLWW_LoanWhy", MLWW_Debts.Text(aiRow, "why_before"))
		EndIf
		If StorageUtil.GetFloatValue(akNpc, "MLWW_LoanDue") == MLWW_Debts.Day(aiRow, "due_with")
			StorageUtil.SetFloatValue(akNpc, "MLWW_LoanDue", MLWW_Debts.Day(aiRow, "due_before"))
		EndIf
	EndIf
	SetOwed(akNpc, left)
EndFunction

; Debts typed after it no longer go back to its reason and day.
Function ForgetInLaterRows(int aiRow, Actor akNpc, bool abPlayerOwes) global
	int i = 0
	While i < MLWW_Debts.Count()
		int row = MLWW_Debts.At(i)
		If row > aiRow && IsTyped(row, akNpc, abPlayerOwes, false)
			If MLWW_Debts.Text(row, "why_before") == MLWW_Debts.Text(aiRow, "why")
				MLWW_Debts.SetText(row, "why_before", MLWW_Debts.Text(aiRow, "why_before"))
			EndIf
			If MLWW_Debts.Day(row, "due_before") == MLWW_Debts.Day(aiRow, "due_with") && MLWW_Debts.Day(aiRow, "due_before") > 0.0
				MLWW_Debts.SetDay(row, "due_before", MLWW_Debts.Day(aiRow, "due_before"))
			EndIf
		EndIf
		i += 1
	EndWhile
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
