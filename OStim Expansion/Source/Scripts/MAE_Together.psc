Scriptname MAE_Together Hidden
{How often an NPC and the player have been intimate: real scenes and skipped (faded to black) scenes, counted apart,
with the game time of the first and the last. Kept on the NPC (StorageUtil). Told to the Integration Hub as a fact in
the NPC's file (FactKey; the Hub dates it by the last time), and once at the start of each scene (StartNote). A scene
where nothing sexual happened is not counted. Never kept for a child or the player.}

string Function KeyScenes() Global
	Return "MAE_TogetherScenes"
EndFunction

string Function KeySkipped() Global
	Return "MAE_TogetherSkipped"
EndFunction

; Game time (days) of the first and of the last time together.
string Function KeyFirstTime() Global
	Return "MAE_TogetherFirst"
EndFunction

string Function KeyLastTime() Global
	Return "MAE_TogetherLast"
EndFunction

; The NPC file's key: starts with "fact_affection", which the Hub knows as this module's (left out without the module).
string Function FactKey() Global
	Return "fact_affection_together"
EndFunction

; Real and skipped scenes together.
int Function Times(Actor akNpc) Global
	If !akNpc
		Return 0
	EndIf
	Return StorageUtil.GetIntValue(akNpc, KeyScenes(), 0) + StorageUtil.GetIntValue(akNpc, KeySkipped(), 0)
EndFunction

; One more time together with the player (abSkipped: the scene was faded to black).
Function Count(Actor akNpc, bool abSkipped) Global
	If !akNpc || akNpc == Game.GetPlayer() || MAE_Text.IsChildActor(akNpc)
		Return
	EndIf
	string counter = KeyScenes()
	If abSkipped
		counter = KeySkipped()
	EndIf
	StorageUtil.AdjustIntValue(akNpc, counter, 1)
	float now = Utility.GetCurrentGameTime()
	If !StorageUtil.HasFloatValue(akNpc, KeyFirstTime())
		StorageUtil.SetFloatValue(akNpc, KeyFirstTime(), now)
	EndIf
	StorageUtil.SetFloatValue(akNpc, KeyLastTime(), now)
EndFunction

; "once", "twice", "6 times"
string Function TimesWord(int aiTimes) Global
	If aiTimes == 1
		Return "once"
	ElseIf aiTimes == 2
		Return "twice"
	EndIf
	Return aiTimes + " times"
EndFunction

; The NPC file's fact, "<day of the last time>|-1|2|<text>"; the Hub adds how long ago that day was. "" when never.
string Function Fact(Actor akNpc) Global
	int times = Times(akNpc)
	If times <= 0
		Return ""
	EndIf
	int lastDay = StorageUtil.GetFloatValue(akNpc, KeyLastTime(), Utility.GetCurrentGameTime()) as int
	Return lastDay + "|-1|2|Intimate with the player " + TimesWord(times) + " in all, the last time"
EndFunction

; Sets or clears the fact in the NPC's file (the caller holds the file and saves it). True when the file changed.
bool Function WriteFact(Actor akNpc, string asPath) Global
	string fact = Fact(akNpc)
	If JsonUtil.GetStringValue(asPath, FactKey(), "") == fact
		Return false
	ElseIf fact == ""
		JsonUtil.UnsetStringValue(asPath, FactKey())
	Else
		JsonUtil.SetStringValue(asPath, FactKey(), fact)
	EndIf
	Return true
EndFunction

; Said once as a scene starts: "It is the first time Mjoll and the player are intimate." or "Mjoll and the player have
; been intimate 6 times before, the last time 3 days ago."
string Function StartNote(Actor akNpc) Global
	If !akNpc || MAE_Text.IsChildActor(akNpc)
		Return ""
	EndIf
	string name = akNpc.GetDisplayName()
	int times = Times(akNpc)
	If times <= 0
		Return "It is the first time " + name + " and the player are intimate."
	EndIf
	float ago = Utility.GetCurrentGameTime() - StorageUtil.GetFloatValue(akNpc, KeyLastTime(), Utility.GetCurrentGameTime())
	Return name + " and the player have been intimate " + TimesWord(times) + " before, the last time " + MAE_Text.AgoText(ago) + "."
EndFunction
