Scriptname MLWW_Settle Hidden
{Mantella Living World - World: how debts between two NPCs (kind owe of MLWW_Debts) are paid, looked at once a game day: from the
debtor's purse (MLWW_Purse), by the player handing the creditor gold, or through collectors. Collectors only talk: nobody is
attacked, and nobody leaves their place for it.}

; Days late before collectors come, and between their visits.
float Function DAYS_LATE() global
	Return 3.0
EndFunction

float Function DAYS_BETWEEN() global
	Return 7.0
EndFunction

; Collectors sent to the player who were not heard of for this long are sent again, or missed them.
float Function DAYS_OUT() global
	Return 3.0
EndFunction

; The debtor is this near the player when collectors come in person.
float Function NEAR() global
	Return 4000.0
EndFunction

; Every open debt, the oldest first.
Function Daily() global
	int i = 0
	While i < MLWW_Debts.Count()
		int row = MLWW_Debts.At(i)
		If MLWW_Debts.Is(row, "owe") && MLWW_Debts.IsOpen(row) && MLWW_Debts.Claim(row)
			If !MLWW_Debts.SideLost(row)  ; a row without one of them goes in MLWW_Ledger.Tidy
				LookAt(row)
			EndIf
			MLWW_Debts.Release(row)
		EndIf
		i += 1
	EndWhile
EndFunction

Function LookAt(int aiRow) global
	Actor debtor = MLWW_Debts.Side(aiRow, "who")
	float now = Utility.GetCurrentGameTime()
	float late = now - MLWW_Debts.Day(aiRow, "due")
	float sent = MLWW_Debts.Day(aiRow, "crew")
	If sent > 0.0 && now - sent <= DAYS_OUT()
		Return  ; collectors are on their way to the player about it
	EndIf
	MLWW_Purse.Travelled(debtor)  ; seen with the player now: remembered for later
	If PayFromPurse(aiRow, debtor, late >= 0.0) || late < 0.0
		MLWW_Debts.SyncBoth(aiRow)  ; the days until it is due
		Return
	EndIf
	MLWW_Debts.SetNumber(aiRow, "letter", 1)
	If sent > 0.0
		SendAgain(aiRow, debtor)
	ElseIf late >= DAYS_LATE() && now >= MLWW_Debts.Day(aiRow, "next")
		SendCollectors(aiRow, debtor)
	EndIf
	MLWW_Debts.SyncBoth(aiRow)
EndFunction

; As much as they have for it. True when that paid all of it.
bool Function PayFromPurse(int aiRow, Actor akDebtor, bool abDue) global
	int gold = MLWW_Loans.Smaller(MLWW_Purse.CanPay(akDebtor, abDue), MLWW_Debts.Left(aiRow))
	If gold <= 0 || !MLWW_Purse.Move(akDebtor, MLWW_Debts.Side(aiRow, "whom"), gold)
		Return false
	EndIf
	MLWW_Debts.Paid(aiRow, gold)
	If akDebtor.IsPlayerTeammate()
		MLWW_Util.Hud(MLWW_Debts.Text(aiRow, "who_name") + " paid " + MLWW_Debts.Text(aiRow, "whom_name") + " " + MLWW_DebtText.Sum(gold))
	EndIf
	Return !MLWW_Debts.IsOpen(aiRow)
EndFunction

; ---------------------------------------------------------------------------
; Collectors
; ---------------------------------------------------------------------------

; With the player: they come in person, with the loan mod. Anywhere else it just happened.
Function SendCollectors(int aiRow, Actor akDebtor) global
	If WaitingFor(akDebtor) != 0
		Return  ; they are out about another debt: the next day
	EndIf
	bool here = akDebtor.IsPlayerTeammate() && akDebtor.Is3DLoaded() && akDebtor.GetDistance(Game.GetPlayer()) < NEAR()
	; somebody the game does not know can be owed nothing by the player, so "I'll take over the debt" would lead nowhere
	If here && MLWW_Debts.Side(aiRow, "whom")
		MLWW_Debts.SetDay(aiRow, "crew", Utility.GetCurrentGameTime())
		If MLWW_LoanMod.SendCollectors(akDebtor, MLWW_Debts.Side(aiRow, "whom"), MLWW_Debts.Left(aiRow))
			Return
		EndIf
		MLWW_Debts.SetDay(aiRow, "crew", 0.0)
	EndIf
	Visited(aiRow, "left", 0)
	If akDebtor.IsPlayerTeammate()
		MLWW_Util.Hud("Collectors asked " + akDebtor.GetDisplayName() + " for the " + MLWW_DebtText.Sum(MLWW_Debts.Left(aiRow)) + " owed to " + MLWW_Debts.Text(aiRow, "whom_name"))
	EndIf
EndFunction

; The loan mod's collectors can still be waiting for the player: the row waits with them, or their answer would find none.
Function SendAgain(int aiRow, Actor akDebtor) global
	Actor creditor = MLWW_Debts.Side(aiRow, "whom")
	If creditor && MLWW_LoanMod.SendCollectors(akDebtor, creditor, MLWW_Debts.Left(aiRow))
		MLWW_Debts.SetDay(aiRow, "crew", Utility.GetCurrentGameTime())
	Else
		Visited(aiRow, "missed", 0)
	EndIf
EndFunction

; The row collectors are out for with akDebtor, 0 for none.
int Function WaitingFor(Actor akDebtor) global
	int i = MLWW_Debts.Count()
	While i > 0 && akDebtor
		i -= 1
		int row = MLWW_Debts.At(i)
		If MLWW_Debts.Side(row, "who") == akDebtor && MLWW_Debts.IsOpen(row) && MLWW_Debts.Day(row, "crew") > 0.0
			Return row
		EndIf
	EndWhile
	Return 0
EndFunction

; What came of a visit. paid: the player gave the collectors aiGold; taken: the debt is the player's now; left: nothing;
; missed: they did not find them and try again the next day.
Function Visited(int aiRow, string asResult, int aiGold) global
	float now = Utility.GetCurrentGameTime()
	Actor creditor = MLWW_Debts.Side(aiRow, "whom")
	MLWW_Debts.SetDay(aiRow, "crew", 0.0)
	If asResult == "missed"
		MLWW_Debts.SetDay(aiRow, "next", now + 1.0)
		Return
	EndIf
	MLWW_Debts.SetNumber(aiRow, "visits", MLWW_Debts.Number(aiRow, "visits") + 1)
	MLWW_Debts.SetDay(aiRow, "next", now + DAYS_BETWEEN())
	If asResult == "paid" && aiGold > 0
		int taken = MLWW_Loans.Smaller(aiGold, MLWW_Debts.Left(aiRow))  ; less is owed when part was paid while they were on their way
		If creditor
			creditor.AddItem(MLWW_Purse.Gold(), taken, true)
			MLWW_Purse.Add(creditor, taken)
		EndIf
		If aiGold > taken
			Game.GetPlayer().AddItem(MLWW_Purse.Gold(), aiGold - taken)
		EndIf
		MLWW_Debts.Paid(aiRow, taken, "paid_by_player")
	ElseIf asResult == "taken" && creditor
		int left = MLWW_Debts.Left(aiRow)
		MLWW_Debts.Finish(aiRow, "taken")
		MLWW_Loans.Lend(creditor, left, 7, 0, "the debt of " + MLWW_Debts.Text(aiRow, "who_name"))
		MLWW_Facts.Sync(creditor)
	EndIf
EndFunction

; ---------------------------------------------------------------------------
; The player pays
; ---------------------------------------------------------------------------

; The player handed akCreditor gold. Somebody owes them: is it for that? Returns the clause for the result line, "" for no.
string Function OfferGold(Actor akCreditor, int aiGold) global
	int row = MLWW_Debts.OldestOwedTo(akCreditor)
	If row == 0 || aiGold <= 0 || !MLWW_Debts.Claim(row)
		Return ""
	EndIf
	string who = MLWW_Debts.Text(row, "who_name")
	string question = "Put it towards the " + MLWW_DebtText.Sum(MLWW_Debts.Left(row)) + " " + who + " owes " + akCreditor.GetDisplayName() + "?"
	string answer = SkyMessage.Show(question, "Yes", "Yes, and they owe me", "No")
	string clause = ""
	int paid = MLWW_Loans.Smaller(aiGold, MLWW_Debts.Left(row))
	If (answer == "Yes" || answer == "Yes, and they owe me") && MLWW_Debts.IsOpen(row) && paid > 0
		MLWW_Debts.Paid(row, paid, "paid_by_player")
		clause = "; that pays " + MLWW_DebtText.Sum(paid) + " of what " + who + " owes " + akCreditor.GetDisplayName()
		Actor debtor = MLWW_Debts.Side(row, "who")
		If answer == "Yes, and they owe me" && debtor
			MLWW_Loans.Lend(debtor, -paid, 7, 0, "what was paid to " + akCreditor.GetDisplayName())
			MLWW_Facts.Sync(debtor)
			clause += ", and " + who + " owes " + MLWW_Util.PlayerName() + " that gold now"
		EndIf
		If debtor && MLWW_Debts.IsOpen(row) && MLWW_Debts.Day(row, "crew") > 0.0
			MLWW_LoanMod.SendCollectors(debtor, akCreditor, MLWW_Debts.Left(row))  ; on their way: only the sum changes
		EndIf
	EndIf
	MLWW_Debts.Release(row)
	Return clause
EndFunction
