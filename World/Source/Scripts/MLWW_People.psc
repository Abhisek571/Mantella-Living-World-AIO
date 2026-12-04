Scriptname MLWW_People Hidden
{Mantella Living World - World: finds the person the Integration Hub means: by name and a reference number. The number has all 8 hex
digits for somebody who spoke in a talk, otherwise only Mantella's last 6 (3 for someone from a light plugin) or none: then the
name decides, if it is one person's or the player looks at them.}

Actor Function Find(string asName, string asRef, MantellaConversation akTalk) global
	int low = -1
	If asRef != ""
		low = LowPart(asRef)
	EndIf
	Actor found = None
	If low < 0
		found = Aimed(asName)
	EndIf
	If !found
		found = InTalk(asName, low, akTalk)
	EndIf
	If !found
		found = Near(asName, low)
	EndIf
	If !found && StringUtil.GetLength(asRef) == 8
		found = Named(Game.GetFormEx(HexToInt(asRef)), asName)
	EndIf
	If !found
		found = MLWW_Native.FindPerson(asName, low)  ; anywhere in the game
	EndIf
	Return found
EndFunction

; The one the player looks at.
Actor Function Aimed(string asName) global
	Actor npc = Game.GetCurrentCrosshairRef() as Actor
	If npc && IsThem(npc, asName, -1)
		Return npc
	EndIf
	Return None
EndFunction

; Without a number nobody when several people there have the name; the same for Near.
Actor Function InTalk(string asName, int aiLow, MantellaConversation akTalk) global
	If !akTalk || !akTalk.IsRunning()
		Return None
	EndIf
	Actor found = None
	int i = akTalk.CountActorsInConversation()
	While i > 0
		i -= 1
		Actor npc = akTalk.GetActorInConversationByIndex(i)
		If npc && npc != Game.GetPlayer() && IsThem(npc, asName, aiLow)
			If aiLow >= 0
				Return npc
			ElseIf found
				Return None
			EndIf
			found = npc
		EndIf
	EndWhile
	Return found
EndFunction

; Around the player now.
Actor Function Near(string asName, int aiLow) global
	Actor found = None
	Actor[] around = PO3_SKSEFunctions.GetActorsByProcessingLevel(0)
	int i = 0
	While around && i < around.Length
		If around[i] && around[i] != Game.GetPlayer() && IsThem(around[i], asName, aiLow)
			If aiLow >= 0
				Return around[i]
			ElseIf found
				Return None
			EndIf
			found = around[i]
		EndIf
		i += 1
	EndWhile
	Return found
EndFunction

; The name, and the number when there is one. A name alone is enough only without a number, and only for the living.
bool Function IsThem(Actor akNpc, string asName, int aiLow) global
	If akNpc.GetDisplayName() != asName
		Return false
	ElseIf aiLow < 0
		Return !akNpc.IsDead()
	EndIf
	int id = akNpc.GetFormID()
	bool fromLight = Math.LogicalAnd(Math.RightShift(id, 24), 0xFF) == 0xFE
	Return Math.LogicalAnd(id, 0x00FFFFFF) == aiLow || (fromLight && Math.LogicalAnd(id, 0x00000FFF) == aiLow)
EndFunction

Actor Function Named(Form akForm, string asName) global
	Actor npc = akForm as Actor
	If npc && npc.GetDisplayName() == asName
		Return npc
	EndIf
	Return None
EndFunction

; The number without the plugin's place in the load order.
int Function LowPart(string asRef) global
	int digits = StringUtil.GetLength(asRef)
	If digits == 8 && StringUtil.Substring(asRef, 0, 2) == "FE"
		Return HexToInt(StringUtil.Substring(asRef, 5, 3))
	ElseIf digits > 6
		Return HexToInt(StringUtil.Substring(asRef, digits - 6, 6))
	EndIf
	Return HexToInt(asRef)
EndFunction

int Function HexToInt(string asHex) global
	int value = 0
	int i = 0
	While i < StringUtil.GetLength(asHex)
		int digit = StringUtil.Find("0123456789ABCDEF", StringUtil.GetNthChar(asHex, i))  ; case does not matter
		If digit < 0
			Return 0
		EndIf
		value = Math.LogicalOr(Math.LeftShift(value, 4), digit)
		i += 1
	EndWhile
	Return value
EndFunction
