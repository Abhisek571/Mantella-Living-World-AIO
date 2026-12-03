Scriptname MLWW_DebtLetter extends ObjectReference
{Mantella Living World - World: the letter about what the player owes. Opening it asks what to do (MLWW_Ledger).}

Event OnRead()
	MLWW_Ledger ledger = MLWW_Ledger.Get()
	If ledger
		ledger.ReadLetters()
	EndIf
EndEvent
