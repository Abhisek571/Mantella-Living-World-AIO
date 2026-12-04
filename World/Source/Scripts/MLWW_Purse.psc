Scriptname MLWW_Purse Hidden
{Mantella Living World - World: gold that is an NPC's own (StorageUtil MLWW_Purse on them): what the player handed them, lent
them or paid them for work. Debts are paid from it. Never more than they carry. Someone who travels or travelled with the
player also carries what the player stored on them, so for them only the purse counts; anyone else may use all their gold
once a debt is due.}

Form Function Gold() global
	Return Game.GetFormFromFile(0x00000F, "Skyrim.esm")
EndFunction

; Gold they no longer carry is not theirs any more: what the player stores on them later does not count for it.
int Function Has(Actor akNpc) global
	int purse = StorageUtil.GetIntValue(akNpc, "MLWW_Purse")
	int carried = akNpc.GetItemCount(Gold())
	If purse > carried
		StorageUtil.SetIntValue(akNpc, "MLWW_Purse", carried)
		Return carried
	EndIf
	Return purse
EndFunction

; They got aiGold, already in their inventory.
Function Add(Actor akNpc, int aiGold) global
	If akNpc && aiGold > 0 && akNpc != Game.GetPlayer()
		int kept = StorageUtil.GetIntValue(akNpc, "MLWW_Purse")
		int before = akNpc.GetItemCount(Gold()) - aiGold
		If kept > before  ; gold they spent meanwhile does not come back
			kept = before
		EndIf
		If kept < 0
			kept = 0
		EndIf
		StorageUtil.SetIntValue(akNpc, "MLWW_Purse", kept + aiGold)
	EndIf
EndFunction

; They gave aiGold away.
Function Take(Actor akNpc, int aiGold) global
	int left = StorageUtil.GetIntValue(akNpc, "MLWW_Purse") - aiGold
	If left > 0
		StorageUtil.SetIntValue(akNpc, "MLWW_Purse", left)
	Else
		StorageUtil.UnsetIntValue(akNpc, "MLWW_Purse")
	EndIf
EndFunction

; What they can pay a debt with.
int Function CanPay(Actor akNpc, bool abDue) global
	If abDue && !Travelled(akNpc)
		Return akNpc.GetItemCount(Gold())
	EndIf
	Return Has(akNpc)
EndFunction

; Travels with the player or once did. Remembered once seen, so a follower who left long ago still counts.
bool Function Travelled(Actor akNpc) global
	If StorageUtil.GetIntValue(akNpc, "MLWW_Travelled") == 1
		Return true
	EndIf
	Faction followers = Game.GetFormFromFile(0x05C84E, "Skyrim.esm") as Faction  ; CurrentFollowerFaction: rank -1 once dismissed, -2 never a follower
	bool seen = akNpc.IsPlayerTeammate() || (followers && akNpc.GetFactionRank(followers) > -2)
	; what World counted for its party members before this version
	seen = seen || StorageUtil.GetIntValue(akNpc, "MLWW_Dungeons") > 0 || StorageUtil.GetIntValue(akNpc, "MLWW_KillsOwn") > 0
	If seen
		StorageUtil.SetIntValue(akNpc, "MLWW_Travelled", 1)
	EndIf
	Return seen
EndFunction

; aiGold from akFrom to akTo; akTo None: to somebody the game does not know. Both purses follow. False when nothing moved.
bool Function Move(Actor akFrom, Actor akTo, int aiGold) global
	If !akTo
		If aiGold <= 0 || akFrom.GetItemCount(Gold()) < aiGold
			Return false
		EndIf
		akFrom.RemoveItem(Gold(), aiGold, true)
	Else
		MLWW_Trade trade = Game.GetFormFromFile(0x000808, "Mantella Living World - World.esp") as MLWW_Trade
		If !trade || !trade.MoveGold(akFrom, akTo, aiGold)
			Return false
		EndIf
		Add(akTo, aiGold)
	EndIf
	If akFrom != Game.GetPlayer()
		Take(akFrom, aiGold)
	EndIf
	Return true
EndFunction
