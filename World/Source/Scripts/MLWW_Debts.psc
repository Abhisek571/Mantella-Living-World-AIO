Scriptname MLWW_Debts Hidden
{Mantella Living World - World: the rows of the ledger (MLWW_Ledger): what one NPC owes another, and contracts. Saved with
StorageUtil on None: MLWW_DebtRows lists the row numbers, oldest first, and each row keeps its values under MLWW_D<number>_.

Values of a row. who: the one who owes or works; whom: the one who is owed or pays (whom_name alone for somebody the game does
not know). kind: owe, follow, task, or loan (a typed debt between the player and an NPC: MLWW_Loans keeps the gold, the row only
says which request made it; its values for taking it back are explained at MLWW_Loans.LendTyped).
amount, paid, days, first (1: paid in advance), visits, letter, why, source (the request id), state
("" while open, else how it ended). Game days: made, due, next (the collectors' next visit), paid_at, ended, seen (when they last
followed the player), ask (no question before it), lost (since when somebody
cannot be found), crew (when collectors were sent to the player about it).}

; A new row with what every kind has. The same request never makes a second one. Returns its number.
int Function Add(string asKind, string asSource, Actor akWho, Actor akWhom, string asWhomName, int aiAmount, int aiDays, string asWhy, bool abFirst = false) global
	int row = StorageUtil.AdjustIntValue(None, "MLWW_DebtNext", 1)
	float now = Utility.GetCurrentGameTime()
	SetText(row, "kind", asKind)
	SetText(row, "source", asSource)
	SetText(row, "who_name", akWho.GetDisplayName())
	SetText(row, "whom_name", asWhomName)
	SetText(row, "why", asWhy)
	StorageUtil.SetFormValue(None, "MLWW_D" + row + "_who", akWho)
	If akWhom
		StorageUtil.SetFormValue(None, "MLWW_D" + row + "_whom", akWhom)
		SetNumber(row, "whom_known", 1)
	EndIf
	SetNumber(row, "amount", aiAmount)
	SetNumber(row, "days", aiDays)
	SetNumber(row, "first", abFirst as int)
	SetDay(row, "made", now)
	SetDay(row, "seen", now)
	SetDay(row, "due", now + aiDays)
	StorageUtil.IntListAdd(None, "MLWW_DebtRows", row)  ; last: a row is never read half written
	Return row
EndFunction

int Function Count() global
	Return StorageUtil.IntListCount(None, "MLWW_DebtRows")
EndFunction

int Function At(int aiIndex) global
	Return StorageUtil.IntListGet(None, "MLWW_DebtRows", aiIndex)
EndFunction

Function Remove(int aiRow) global
	StorageUtil.IntListRemove(None, "MLWW_DebtRows", aiRow, true)
	StorageUtil.ClearAllObjPrefix(None, "MLWW_D" + aiRow + "_")
EndFunction

int Function Number(int aiRow, string asField) global
	Return StorageUtil.GetIntValue(None, "MLWW_D" + aiRow + "_" + asField)
EndFunction

Function SetNumber(int aiRow, string asField, int aiValue) global
	StorageUtil.SetIntValue(None, "MLWW_D" + aiRow + "_" + asField, aiValue)
EndFunction

float Function Day(int aiRow, string asField) global
	Return StorageUtil.GetFloatValue(None, "MLWW_D" + aiRow + "_" + asField)
EndFunction

Function SetDay(int aiRow, string asField, float afDay) global
	StorageUtil.SetFloatValue(None, "MLWW_D" + aiRow + "_" + asField, afDay)
EndFunction

string Function Text(int aiRow, string asField) global
	Return StorageUtil.GetStringValue(None, "MLWW_D" + aiRow + "_" + asField)
EndFunction

Function SetText(int aiRow, string asField, string asText) global
	StorageUtil.SetStringValue(None, "MLWW_D" + aiRow + "_" + asField, asText)
EndFunction

; asSide: "who" or "whom". None when the game does not know them, or no longer does.
Actor Function Side(int aiRow, string asSide) global
	Return StorageUtil.GetFormValue(None, "MLWW_D" + aiRow + "_" + asSide) as Actor
EndFunction

bool Function Is(int aiRow, string asKind) global
	Return Text(aiRow, "kind") == asKind
EndFunction

bool Function IsOpen(int aiRow) global
	Return Text(aiRow, "state") == ""
EndFunction

int Function Left(int aiRow) global
	Return Number(aiRow, "amount") - Number(aiRow, "paid")
EndFunction

; The row ended; it stays for the facts for some days (MLWW_Ledger takes it away).
Function Finish(int aiRow, string asState) global
	SetText(aiRow, "state", asState)
	SetDay(aiRow, "ended", Utility.GetCurrentGameTime())
	SyncBoth(aiRow)
EndFunction

; Somebody died, or cannot be found now. abForGood: only when they died or were not found for DAYS_LOST: the game forgets some
; people while their place is not loaded.
bool Function SideLost(int aiRow, bool abForGood = false) global
	Actor who = Side(aiRow, "who")
	Actor whom = Side(aiRow, "whom")
	If (who && who.IsDead()) || (whom && whom.IsDead())
		Return true
	EndIf
	bool missing = !who || (!whom && Number(aiRow, "whom_known") == 1)
	If !missing
		StorageUtil.UnsetFloatValue(None, "MLWW_D" + aiRow + "_lost")
		Return false
	ElseIf !abForGood
		Return true
	ElseIf Day(aiRow, "lost") <= 0.0
		SetDay(aiRow, "lost", Utility.GetCurrentGameTime())
	EndIf
	Return Utility.GetCurrentGameTime() - Day(aiRow, "lost") > DAYS_LOST()
EndFunction

float Function DAYS_LOST() global
	Return 30.0
EndFunction

; The oldest open debt somebody has with akCreditor, 0 for none.
int Function OldestOwedTo(Actor akCreditor) global
	int i = 0
	While i < Count()
		int row = At(i)
		If Is(row, "owe") && IsOpen(row) && Left(row) > 0 && Side(row, "whom") == akCreditor
			Return row
		EndIf
		i += 1
	EndWhile
	Return 0
EndFunction

; The row a request made, 0 for none.
int Function FromSource(string asSource) global
	int i = 0
	While i < Count()
		If Text(At(i), "source") == asSource
			Return At(i)
		EndIf
		i += 1
	EndWhile
	Return 0
EndFunction

; Only one script works on a row at a time. A claim left behind by a save ends at the next load (ReleaseAll).
bool Function Claim(int aiRow) global
	Return StorageUtil.AdjustIntValue(None, "MLWW_D" + aiRow + "_busy", 1) == 1
EndFunction

Function Release(int aiRow) global
	StorageUtil.UnsetIntValue(None, "MLWW_D" + aiRow + "_busy")
EndFunction

Function ReleaseAll() global
	int i = Count()
	While i > 0
		i -= 1
		Release(At(i))
	EndWhile
EndFunction

; Gold paid off a debt between two NPCs; aiGold was already moved. Ends the row when nothing is left.
Function Paid(int aiRow, int aiGold, string asState = "paid") global
	StorageUtil.AdjustIntValue(None, "MLWW_D" + aiRow + "_paid", aiGold)
	SetDay(aiRow, "paid_at", Utility.GetCurrentGameTime())
	If Left(aiRow) <= 0
		Finish(aiRow, asState)
	Else
		SyncBoth(aiRow)
	EndIf
EndFunction

; Both people's facts and the player's notebook.
Function SyncBoth(int aiRow) global
	Actor player = Game.GetPlayer()
	Actor who = Side(aiRow, "who")
	Actor whom = Side(aiRow, "whom")
	If who && who != player
		MLWW_Facts.Sync(who)
	EndIf
	If whom && whom != player
		MLWW_Facts.Sync(whom)
	EndIf
	MLWW_DebtText.WriteNotebook()
EndFunction
