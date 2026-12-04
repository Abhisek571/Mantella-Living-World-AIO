Scriptname MLWW_Contracts Hidden
{Mantella Living World - World: contracts (kinds follow and task of MLWW_Debts): somebody travels with the player for some days, or
does a job for somebody, for gold paid in advance or at the end. What is owed when one ends is an ordinary debt: MLWW_Loans with
the player, a row of its own between two NPCs.}

; A day to get going, then hours out of the party before the player is asked what happened (in days).
float Function GRACE() global
	Return 1.0
EndFunction

float Function AWAY() global
	Return 0.17
EndFunction

; Who was last seen this long before the end served it all: a day, but never more than half of what was agreed.
float Function DoneGrace(int aiDays) global
	If aiDays < 2
		Return 0.5
	EndIf
	Return GRACE()
EndFunction

; Days to pay what a finished contract is worth, and to give back what was paid for nothing.
int Function DAYS_TO_PAY() global
	Return 3
EndFunction

int Function DAYS_TO_REPAY() global
	Return 7
EndFunction

; ---------------------------------------------------------------------------
; The start
; ---------------------------------------------------------------------------

; The player said yes. Gold paid in advance moves now. "" when it is agreed, else why nothing was made.
string Function Start(string asKind, string asSource, Actor akWorker, Actor akPayer, int aiGold, int aiDays, string asWhy, bool abFirst) global
	Actor player = Game.GetPlayer()
	If abFirst
		int has = akPayer.GetItemCount(MLWW_Purse.Gold())
		If akPayer != player
			has = MLWW_Purse.CanPay(akPayer, true)
		EndIf
		If has < aiGold
			Return Named(akPayer, player, "You have", akPayer.GetDisplayName() + " has") + " only " + MLWW_DebtText.Sum(has) + ". Nothing was agreed."
		ElseIf !MLWW_Purse.Move(akPayer, akWorker, aiGold)
			Return "The gold could not be handed over. Nothing was agreed."
		EndIf
	EndIf
	int row = MLWW_Debts.Add(asKind, asSource, akWorker, akPayer, akPayer.GetDisplayName(), aiGold, aiDays, asWhy, abFirst)
	MLWW_Debts.SyncBoth(row)
	Return ""
EndFunction

string Function Named(Actor akWho, Actor akPlayer, string asYou, string asThey) global
	If akWho == akPlayer
		Return asYou
	EndIf
	Return asThey
EndFunction

; ---------------------------------------------------------------------------
; While it runs
; ---------------------------------------------------------------------------

; Every open contract, once a game hour. abMayAsk: the player can be asked now; a question waits for the next hour otherwise.
Function Look(bool abMayAsk) global
	int i = 0
	While i < MLWW_Debts.Count()
		int row = MLWW_Debts.At(i)
		bool follow = MLWW_Debts.Is(row, "follow")
		If (follow || MLWW_Debts.Is(row, "task")) && MLWW_Debts.IsOpen(row) && !MLWW_Debts.SideLost(row) && MLWW_Debts.Claim(row)
			If follow
				LookAtFollower(row, abMayAsk)
			ElseIf abMayAsk && Utility.GetCurrentGameTime() >= MLWW_Debts.Day(row, "due")
				AskIfDone(row)
			EndIf
			MLWW_Debts.Release(row)
		EndIf
		i += 1
	EndWhile
EndFunction

Function LookAtFollower(int aiRow, bool abMayAsk) global
	Actor worker = MLWW_Debts.Side(aiRow, "who")
	float now = Utility.GetCurrentGameTime()
	float due = MLWW_Debts.Day(aiRow, "due")
	float seen = MLWW_Debts.Day(aiRow, "seen")
	If worker.IsPlayerTeammate()
		MLWW_Debts.SetDay(aiRow, "seen", now)
		MLWW_Purse.Travelled(worker)
		seen = now
	EndIf
	If now >= due && seen >= due - DoneGrace(MLWW_Debts.Number(aiRow, "days"))
		EndFollow(aiRow, "done", MLWW_Debts.Number(aiRow, "days") as float)
	ElseIf abMayAsk && now >= MLWW_Debts.Day(aiRow, "ask") && now - seen > AWAY() && now - MLWW_Debts.Day(aiRow, "made") > GRACE()
		AskWhoEnded(aiRow, worker, seen)
	EndIf
EndFunction

; They are out of the party, and the game does not tell who ended it.
Function AskWhoEnded(int aiRow, Actor akWorker, float afSeen) global
	string who = akWorker.GetDisplayName()
	float served = afSeen - MLWW_Debts.Day(aiRow, "made")
	string body = who + " does not travel with you now. You agreed on " + MLWW_DebtText.Days(MLWW_Debts.Number(aiRow, "days")) + " for " \
		+ MLWW_DebtText.Sum(MLWW_Debts.Number(aiRow, "amount")) + ", and " + MLWW_DebtText.Days(Math.Floor(served)) + " are served. What happened?"
	string answer = SkyMessage.Show(body, "They left", "I sent them away", "They are still with me")
	If answer == "They left"
		EndFollow(aiRow, "left", served)
	ElseIf answer == "I sent them away"
		EndFollow(aiRow, "dismissed", served)
	ElseIf Utility.GetCurrentGameTime() >= MLWW_Debts.Day(aiRow, "due")
		EndFollow(aiRow, "done", MLWW_Debts.Number(aiRow, "days") as float)
	Else
		MLWW_Debts.SetDay(aiRow, "seen", Utility.GetCurrentGameTime())
		MLWW_Debts.SetDay(aiRow, "ask", Utility.GetCurrentGameTime() + 1.0)
	EndIf
EndFunction

; afServed days count. Paid at the end: those are owed to the worker. Paid in advance: who leaves early owes the rest back, who
; is sent away keeps it.
Function EndFollow(int aiRow, string asState, float afServed) global
	Actor worker = MLWW_Debts.Side(aiRow, "who")
	int agreed = MLWW_Debts.Number(aiRow, "days")
	int gold = MLWW_Debts.Number(aiRow, "amount")
	int earned = Earned(gold, agreed, afServed)
	MLWW_Debts.SetNumber(aiRow, "served", Math.Floor(afServed))
	MLWW_Debts.Finish(aiRow, asState)
	int owed = earned
	int days = DAYS_TO_PAY()
	If MLWW_Debts.Number(aiRow, "first") == 1
		owed = 0
		days = DAYS_TO_REPAY()
		If asState == "left"
			owed = earned - gold
		EndIf
	EndIf
	If owed != 0
		MLWW_Loans.Lend(worker, owed, days, 0, MLWW_DebtText.Days(agreed) + " of service")
		MLWW_Facts.Sync(worker)
	EndIf
	Debug.Notification(EndText(worker.GetDisplayName(), asState, owed))
EndFunction

int Function Earned(int aiGold, int aiDays, float afServed) global
	If afServed <= 0.0 || aiDays <= 0
		Return 0
	ElseIf afServed >= aiDays
		Return aiGold
	EndIf
	Return Math.Floor(aiGold * (afServed / aiDays) + 0.5)
EndFunction

string Function EndText(string asWho, string asState, int aiOwed) global
	string line = "The contract with " + asWho + " has ended"
	If asState == "done"
		line = asWho + " served all the days you agreed on"
	EndIf
	If aiOwed > 0
		Return line + ". You owe " + asWho + " " + MLWW_DebtText.Sum(aiOwed)
	ElseIf aiOwed < 0
		Return line + ". " + asWho + " owes you " + MLWW_DebtText.Sum(-aiOwed)
	EndIf
	Return line
EndFunction

; ---------------------------------------------------------------------------
; Jobs
; ---------------------------------------------------------------------------

; The day has come: only the player knows whether it was done.
Function AskIfDone(int aiRow) global
	Actor worker = MLWW_Debts.Side(aiRow, "who")
	Actor payer = MLWW_Debts.Side(aiRow, "whom")
	string question = "Did " + Named(worker, Game.GetPlayer(), "you", worker.GetDisplayName()) + " do it: " + MLWW_Debts.Text(aiRow, "why") + "?\n\n" \
		+ MLWW_DebtText.Sum(MLWW_Debts.Number(aiRow, "amount")) + " from " + Named(payer, Game.GetPlayer(), "you", payer.GetDisplayName()) + MLWW_DebtText.PayTime(MLWW_Debts.Number(aiRow, "first") == 1) + "."
	string answer = SkyMessage.Show(question, "Yes", "No", "3 more days")
	If answer == "Yes"
		EndTask(aiRow, "done")
	ElseIf answer == "No"
		EndTask(aiRow, "not_done")
	Else
		MLWW_Debts.SetDay(aiRow, "due", Utility.GetCurrentGameTime() + 3.0)
		MLWW_Debts.SyncBoth(aiRow)
	EndIf
EndFunction

; Done and not paid yet: the pay is owed. Not done but paid: it is owed back.
Function EndTask(int aiRow, string asState) global
	Actor worker = MLWW_Debts.Side(aiRow, "who")
	Actor payer = MLWW_Debts.Side(aiRow, "whom")
	int gold = MLWW_Debts.Number(aiRow, "amount")
	bool first = MLWW_Debts.Number(aiRow, "first") == 1
	string why = MLWW_Debts.Text(aiRow, "why")
	MLWW_Debts.Finish(aiRow, asState)
	If asState == "done" && !first
		Owe(payer, worker, gold, DAYS_TO_PAY(), "a job (" + why + ")")
	ElseIf asState == "not_done" && first
		Owe(worker, payer, gold, DAYS_TO_REPAY(), "a job that was not done (" + why + ")")
	EndIf
EndFunction

; akDebtor owes akCreditor from now on; either can be the player.
Function Owe(Actor akDebtor, Actor akCreditor, int aiGold, int aiDays, string asWhy) global
	Actor player = Game.GetPlayer()
	If akDebtor == player
		MLWW_Loans.Lend(akCreditor, aiGold, aiDays, 0, asWhy)
		MLWW_Facts.Sync(akCreditor)
		Debug.Notification("You owe " + akCreditor.GetDisplayName() + " " + MLWW_DebtText.Sum(aiGold))
	ElseIf akCreditor == player
		MLWW_Loans.Lend(akDebtor, -aiGold, aiDays, 0, asWhy)
		MLWW_Facts.Sync(akDebtor)
		Debug.Notification(akDebtor.GetDisplayName() + " owes you " + MLWW_DebtText.Sum(aiGold))
	Else
		MLWW_Debts.SyncBoth(MLWW_Debts.Add("owe", "", akDebtor, akCreditor, akCreditor.GetDisplayName(), aiGold, aiDays, asWhy))
	EndIf
EndFunction
