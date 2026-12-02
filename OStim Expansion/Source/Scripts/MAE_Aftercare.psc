Scriptname MAE_Aftercare Hidden
{The few minutes after a sex scene (or a skipped one) with the player: the partner may share the close affection kinds
(a hug, cuddling, a kiss) even when she is not close to the player otherwise. Kept on the NPC as the real time the
window ends, and listed (KeyList) so MAE_Live can close it. It ends early when the player or she starts fighting, or
when a new scene starts. Never for a child or the player.}

; Real seconds the window lasts.
float Function Seconds() Global
	Return 180.0
EndFunction

string Function KeyUntil() Global
	Return "MAE_AftercareUntil"
EndFunction

; Everyone with an open window (StorageUtil form list on no form).
string Function KeyList() Global
	Return "MAE_AftercareList"
EndFunction

Function Open(Actor akNpc) Global
	If !akNpc || akNpc == Game.GetPlayer() || MAE_Text.IsChildActor(akNpc)
		Return
	EndIf
	StorageUtil.SetFloatValue(akNpc, KeyUntil(), Utility.GetCurrentRealTime() + Seconds())
	StorageUtil.FormListAdd(None, KeyList(), akNpc, false)
EndFunction

Function Close(Actor akNpc) Global
	StorageUtil.UnsetFloatValue(akNpc, KeyUntil())
	StorageUtil.FormListRemove(None, KeyList(), akNpc, true)
EndFunction

; The window is open: not timed out, nobody fighting. A stamp from an earlier launch (real time restarts at 0) is
; further ahead than the window's length and counts as closed.
bool Function IsOpen(Actor akNpc) Global
	If !akNpc || !StorageUtil.HasFloatValue(akNpc, KeyUntil())
		Return false
	EndIf
	float left = StorageUtil.GetFloatValue(akNpc, KeyUntil(), 0.0) - Utility.GetCurrentRealTime()
	If left <= 0.0 || left > Seconds()
		Return false
	EndIf
	Return !akNpc.IsInCombat() && !Game.GetPlayer().IsInCombat() && !MAE_Text.IsChildActor(akNpc)
EndFunction

int Function OpenCount() Global
	Return StorageUtil.FormListCount(None, KeyList())
EndFunction

; Everyone whose window has run out or was cut short by a fight, taken off the list. The caller rewrites their files.
Actor[] Function TakeClosed() Global
	int count = StorageUtil.FormListCount(None, KeyList())
	Actor[] closed = PapyrusUtil.ActorArray(count)
	int found = 0
	int i = count
	While i > 0
		i -= 1
		Actor npc = StorageUtil.FormListGet(None, KeyList(), i) as Actor
		If !npc
			StorageUtil.FormListRemoveAt(None, KeyList(), i)
		ElseIf !IsOpen(npc)
			Close(npc)
			closed[found] = npc
			found += 1
		EndIf
	EndWhile
	Return PapyrusUtil.ResizeActorArray(closed, found)
EndFunction
