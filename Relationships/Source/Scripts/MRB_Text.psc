Scriptname MRB_Text Hidden
{Shared wording helpers for the bridge scripts.}

; "a", "a, b", then " and c" for the last of several.
string Function ListAdd(string asList, string asItem, bool abLast) Global
	If asList == ""
		Return asItem
	ElseIf abLast
		Return asList + " and " + asItem
	EndIf
	Return asList + ", " + asItem
EndFunction

; OStim action types as habits ("what she does most"); unknown ones pass through.
string Function ActName(string asAction) Global
	If asAction == "vaginalsex"
		Return "vaginal sex"
	ElseIf asAction == "analsex"
		Return "anal sex"
	ElseIf asAction == "blowjob"
		Return "giving blowjobs"
	ElseIf asAction == "deepthroating"
		Return "deepthroating"
	ElseIf asAction == "cunnilingus" || asAction == "vulvaleating" || asAction == "vulvallicking"
		Return "oral on a woman"
	ElseIf asAction == "handjob"
		Return "handjobs"
	ElseIf asAction == "boobjob"
		Return "titjobs"
	ElseIf asAction == "footjob"
		Return "footjobs"
	ElseIf asAction == "thighjob"
		Return "thighjobs"
	ElseIf asAction == "rimjob" || asAction == "anallicking"
		Return "rimming"
	ElseIf asAction == "kissing" || asAction == "frenchkissing"
		Return "kissing"
	ElseIf asAction == "kissingneck"
		Return "kissing necks"
	ElseIf asAction == "cuddling" || asAction == "hugging" || asAction == "spooning"
		Return "cuddling"
	ElseIf asAction == "vaginalfingering"
		Return "fingering"
	ElseIf asAction == "analfingering"
		Return "anal fingering"
	ElseIf asAction == "tribbing"
		Return "tribbing"
	ElseIf asAction == "spanking"
		Return "spanking"
	ElseIf asAction == "choking"
		Return "choking"
	ElseIf asAction == "pullinghair"
		Return "hair pulling"
	ElseIf asAction == "suckingnipple" || asAction == "lickingnipple"
		Return "nipple play"
	ElseIf asAction == "gropingbreast" || asAction == "gropingbutt"
		Return "groping"
	ElseIf asAction == "femalemasturbation" || asAction == "malemasturbation" || asAction == "masturbation" || asAction == "fingerinmouthmasturbation"
		Return "masturbating"
	ElseIf asAction == "penilelicking" || asAction == "lickingpenis"
		Return "licking cock"
	ElseIf asAction == "testicularlicking" || asAction == "lickingtesticles"
		Return "licking balls"
	ElseIf asAction == "vulvalrubbing" || asAction == "rubbingclitoris"
		Return "rubbing pussy"
	ElseIf asAction == "anilingus"
		Return "rimming"
	ElseIf asAction == "buttjob"
		Return "buttjobs"
	ElseIf asAction == "vampirebite" || asAction == "vampirebiting"
		Return "biting"
	EndIf
	Return asAction
EndFunction

; A JSON string literal: quotes and backslashes escaped, for raw JSON written with JsonUtil.SetRawPathValue.
string Function Quote(string asText) Global
	If StringUtil.Find(asText, "\"") < 0 && StringUtil.Find(asText, "\\") < 0
		Return "\"" + asText + "\""
	EndIf
	string out = "\""
	int len = StringUtil.GetLength(asText)
	int start = 0
	int i = 0
	While i < len
		string c = StringUtil.GetNthChar(asText, i)
		If c == "\"" || c == "\\"
			If i > start  ; a length of 0 means "to the end" to Substring
				out += StringUtil.Substring(asText, start, i - start)
			EndIf
			out += "\\" + c
			start = i + 1
		EndIf
		i += 1
	EndWhile
	If start < len
		out += StringUtil.Substring(asText, start)
	EndIf
	Return out + "\""
EndFunction

; The text without leading and trailing spaces and tabs.
string Function Trim(string asText) Global
	int start = 0
	int stop = StringUtil.GetLength(asText)
	While start < stop && (StringUtil.GetNthChar(asText, start) == " " || StringUtil.GetNthChar(asText, start) == "\t")
		start += 1
	EndWhile
	While stop > start && (StringUtil.GetNthChar(asText, stop - 1) == " " || StringUtil.GetNthChar(asText, stop - 1) == "\t")
		stop -= 1
	EndWhile
	If stop <= start
		Return ""
	EndIf
	Return StringUtil.Substring(asText, start, stop - start)
EndFunction

; A form's FormID as its last 6 hex digits (uppercase), the id the Integration Hub names NPC files by.
string Function Id6(int aiFormId) Global
	string digits = "0123456789ABCDEF"
	int v = aiFormId
	string out = ""
	int i = 0
	While i < 6
		out = StringUtil.GetNthChar(digits, Math.LogicalAnd(v, 15)) + out
		v = Math.RightShift(v, 4)
		i += 1
	EndWhile
	Return out
EndFunction

; A form's full FormID as 8 hex digits (uppercase), as the console takes it (prid).
string Function Hex8(int aiFormId) Global
	string digits = "0123456789ABCDEF"
	int v = aiFormId
	string out = ""
	int i = 0
	While i < 8
		out = StringUtil.GetNthChar(digits, Math.LogicalAnd(v, 15)) + out
		v = Math.RightShift(v, 4)
		i += 1
	EndWhile
	Return out
EndFunction

; npc/<6 hex>.json is shared by NPCs of different plugins whose base ids end in the same digits. The Integration Hub
; gives it to the one in the talk ("base_full"): true when that is another NPC than akBase.
bool Function FileIsOthers(ActorBase akBase, string asPath) Global
	string owner = JsonUtil.GetStringValue(asPath, "base_full")
	Return owner != "" && owner != Hex8(akBase.GetFormID())
EndFunction

; A child, as the Integration Hub tells them apart: the child flag or a child race.
bool Function IsMinor(Actor akActor) Global
	If akActor.IsChild()
		Return true
	EndIf
	Race actorRace = akActor.GetRace()
	Return actorRace && StringUtil.Find(MiscUtil.GetRaceEditorID(actorRace), "Child") >= 0
EndFunction

; A Mantella talk the player is in is running (Mantella also sends NPC_Added for radiant talks between NPCs).
bool Function PlayerInTalk() Global
	MantellaConversation talk = Game.GetFormFromFile(0x03D41A, "Mantella.esp") as MantellaConversation
	Return talk && talk.IsRunning() && talk.IsPlayerInConversation()
EndFunction

; The MRB_Losses setting (0 by default): 1 lets NPCs think less of the player through the newer paths (offences
; counted, angry touch scenes, a resentful ex, the partner left behind, the no-show at the altar). Read from the plugin
; rather than a property, so a save made before the setting existed sees it too; a missing form counts as off.
bool Function LossesOn() Global
	GlobalVariable setting = Game.GetFormFromFile(0x000803, "Mantella Living World - Relationships.esp") as GlobalVariable
	Return setting && setting.GetValueInt() == 1
EndFunction

; Relationships' player switch in MantellaLivingWorld/relationships_settings.json, set by the Integration Hub's
; Annoyances group "Grudges": 0 = a relative's recent death or a hit on them is not brought up. A missing key or file is on.
bool Function FamilyGriefOn() Global
	Return JsonUtil.GetIntValue("MantellaLivingWorld/relationships_settings.json", "family_grief", 1) != 0
EndFunction

; A HUD line, unless the Integration Hub's "Action notifications" (its global 0x80D) is off; without the Hub it shows.
Function Hud(string asText) Global
	If asText == ""
		Return
	EndIf
	GlobalVariable on = None
	If Game.GetModByName("Mantella Living World - Integration Hub.esp") != 255 || Game.GetLightModByName("Mantella Living World - Integration Hub.esp") != 65535
		on = Game.GetFormFromFile(0x00080D, "Mantella Living World - Integration Hub.esp") as GlobalVariable
	EndIf
	If !on || on.GetValueInt() != 0
		Debug.Notification(asText)
	EndIf
EndFunction

; One event line for the running Mantella conversation.
Function AddEvent(string asText) Global
	int handle = ModEvent.Create("MantellaAddEvent")
	If handle
		ModEvent.PushString(handle, asText)
		ModEvent.Send(handle)
	EndIf
EndFunction
