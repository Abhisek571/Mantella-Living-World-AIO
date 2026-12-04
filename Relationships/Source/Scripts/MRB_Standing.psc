Scriptname MRB_Standing extends Quest
{Lets an NPC move the game's own relationship rank with the player one step, through two Mantella actions:
RaiseStanding (on by default) and LowerStanding (only with MRB_StandingDown set to 1). The rank is what vanilla
quests, marriage, followers and the Integration Hub's "close" check read, so it is guarded: only between rival (-1)
and confidant (2), never touching ally or lover (3, 4), at most one step a game day per NPC, never for a child or an
NPC with a M.A.R.A.S status (M.A.R.A.S sets their rank itself), and every change is written to standing_changes.txt
with the console line that undoes it. Nothing is a hard gate: the NPC decides in the talk. Good deeds and offences
from other modules (MLW_ScoreEvent) are counted since the last change and written into the NPC's file as a fact,
so the NPC knows what the player has really done for them. Kept on its own quest so it works without M.A.R.A.S.}

Actor Property PlayerRef Auto
GlobalVariable Property MRB_StandingDown Auto  ; 1 = LowerStanding is offered too (off by default)

string Property ACTION_RAISE = "mantella_relationships_raise_standing" AutoReadOnly
string Property ACTION_LOWER = "mantella_relationships_lower_standing" AutoReadOnly
string Property DIR = "MantellaLivingWorld/npc/" AutoReadOnly
string Property FACT_STANDING = "fact_maras_standing" AutoReadOnly  ; fact_maras_ is this module's prefix in the Hub
string Property CHANGES_FILE = "Data/SKSE/Plugins/StorageUtilData/MantellaLivingWorld/standing_changes.txt" AutoReadOnly
string Property KEY_DAY = "MRB_StandingDay" AutoReadOnly  ; game day of the last change
string Property KEY_DEEDS = "MRB_StandingDeeds" AutoReadOnly  ; good deeds since the last change
string Property KEY_OFFENCES = "MRB_StandingOffences" AutoReadOnly  ; offences since the last change
string Property KEY_COUNTED_AT = "MRB_StandingAt_" AutoReadOnly  ; + kind: game time it last counted
string Property MARAS_ESP = "TT_MARAS.esp" AutoReadOnly
int Property LOWEST = -1 AutoReadOnly  ; rival
int Property HIGHEST = 2 AutoReadOnly  ; confidant

Event OnInit()
	Register()
EndEvent

Function Register()
	RegisterForModEvent("MantellaConversation_NPC_Added", "OnNpcAdded")
	RegisterForModEvent("MantellaConversation_Advanced_Action_" + ACTION_RAISE, "OnRaise")
	RegisterForModEvent("MantellaConversation_Advanced_Action_" + ACTION_LOWER, "OnLower")
	RegisterForModEvent("MLW_ScoreEvent", "OnScoreEvent")
EndFunction

; ---- Offering the actions ----

Event OnNpcAdded(Form akActor)
	Actor npc = akActor as Actor
	If !npc || npc == PlayerRef
		Return
	EndIf
	; in a talk between NPCs the gates stay as they are (the player may join it later, which sends no new event), but the
	; fact is still this save's (the file is shared by all)
	WriteStanding(npc, MRB_Text.PlayerInTalk())
EndEvent

; The NPC file's mrb_standing / mrb_standing_down (the actions' gates) and the deeds fact, saved only when changed.
; A generic NPC shares its file with every actor of that base: theirs stay 0.
Function WriteStanding(Actor akNpc, bool abSetGates = true)
	string path = DIR + MRB_Text.Id6(akNpc.GetActorBase().GetFormID()) + ".json"
	int up = JsonUtil.GetIntValue(path, "mrb_standing", 0)
	int down = JsonUtil.GetIntValue(path, "mrb_standing_down", 0)
	If abSetGates
		up = CanMove(akNpc, 1) as int
		down = CanMove(akNpc, -1) as int
	EndIf
	string fact = DeedsFact(akNpc)
	If !akNpc.GetActorBase().IsUnique()
		up = 0
		down = 0
		fact = ""
	EndIf
	bool changed = JsonUtil.GetIntValue(path, "mrb_standing", -1) != up || JsonUtil.GetIntValue(path, "mrb_standing_down", -1) != down \
		|| JsonUtil.GetStringValue(path, FACT_STANDING) != fact
	If !changed
		Return
	EndIf
	JsonUtil.SetIntValue(path, "mrb_standing", up)
	JsonUtil.SetIntValue(path, "mrb_standing_down", down)
	If fact == ""
		JsonUtil.UnsetStringValue(path, FACT_STANDING)
	Else
		JsonUtil.SetStringValue(path, FACT_STANDING, fact)
	EndIf
	JsonUtil.Save(path)
EndFunction

; One step up (1) or down (-1) is allowed now: down only with the setting on, the new rank inside rival..confidant,
; the current one too (3 and 4 are never touched), not a child, no M.A.R.A.S status, not already moved today.
bool Function CanMove(Actor akNpc, int aiStep)
	If aiStep < 0 && (!MRB_StandingDown || MRB_StandingDown.GetValueInt() != 1)
		Return false
	EndIf
	int rank = akNpc.GetRelationshipRank(PlayerRef)
	int goal = rank + aiStep
	If rank < LOWEST || rank > HIGHEST || goal < LOWEST || goal > HIGHEST
		Return false
	ElseIf akNpc.IsDead() || MRB_Text.IsMinor(akNpc) || HasMarasStatus(akNpc)
		Return false
	EndIf
	Return StorageUtil.GetIntValue(akNpc, KEY_DAY, -1) != Utility.GetCurrentGameTime() as int
EndFunction

; M.A.R.A.S sets the rank of its candidates, fiances, spouses and exes itself (-1 to 4): those are left to it.
bool Function HasMarasStatus(Actor akNpc)
	If Game.GetModByName(MARAS_ESP) == 255 && Game.GetLightModByName(MARAS_ESP) == 65535
		Return false
	EndIf
	int status = MARAS.GetNpcStatusEnum(akNpc)
	Return status >= 0 && status <= 8
EndFunction

; "Ysolda has seen 3 good deeds and 1 offence from the player since her regard last changed." or "" with none.
string Function DeedsFact(Actor akNpc)
	int deeds = StorageUtil.GetIntValue(akNpc, KEY_DEEDS)
	int offences = StorageUtil.GetIntValue(akNpc, KEY_OFFENCES)
	If !MRB_Text.LossesOn()  ; offences counted while it was on are not told while it is off
		offences = 0
	EndIf
	If deeds <= 0 && offences <= 0
		Return ""
	EndIf
	string seen = ""
	If deeds > 0
		seen = Count(deeds, "good deed", "good deeds")
	EndIf
	If offences > 0
		seen = MRB_Text.ListAdd(seen, Count(offences, "offence", "offences"), seen != "")
	EndIf
	Return "-1|-1|1|" + akNpc.GetDisplayName() + " has seen " + seen + " from the player since their regard for the player last changed."
EndFunction

string Function Count(int aiCount, string asOne, string asMany)
	If aiCount == 1
		Return "1 " + asOne
	EndIf
	Return aiCount + " " + asMany
EndFunction

; ---- Counting deeds and offences ----

; Other modules' score events (World: deeds, care, gifts; Touch: care): a positive weight is a good deed, a negative
; one an offence. Each kind counts at most once a game hour per NPC, as the M.A.R.A.S affection does.
Event OnScoreEvent(Form akNpc, string asKind, float afWeight)
	Actor npc = akNpc as Actor
	If !npc || npc == PlayerRef || afWeight == 0.0 || (asKind != "deeds" && asKind != "care" && asKind != "gifts")
		Return
	ElseIf afWeight < 0.0 && !MRB_Text.LossesOn()  ; offences are counted only with MRB_Losses on
		Return
	EndIf
	float now = Utility.GetCurrentGameTime()
	If now < StorageUtil.GetFloatValue(npc, KEY_COUNTED_AT + asKind, -1.0) + 1.0 / 24.0
		Return
	EndIf
	StorageUtil.SetFloatValue(npc, KEY_COUNTED_AT + asKind, now)
	If afWeight > 0.0
		StorageUtil.AdjustIntValue(npc, KEY_DEEDS, 1)
	Else
		StorageUtil.AdjustIntValue(npc, KEY_OFFENCES, 1)
	EndIf
EndEvent

; ---- The actions ----

; requires_response is false for both: no Completed is sent, a stray one cancels the next action's wait.
Event OnRaise(Form akSpeaker, Form akConversation, int aiArguments)
	Move(akSpeaker as Actor, 1)
EndEvent

Event OnLower(Form akSpeaker, Form akConversation, int aiArguments)
	Move(akSpeaker as Actor, -1)
EndEvent

Function Move(Actor akNpc, int aiStep)
	If !akNpc || akNpc == PlayerRef
		Return
	ElseIf !CanMove(akNpc, aiStep)
		MRB_Text.AddEvent(akNpc.GetDisplayName() + "'s standing with the player did not change.")
		Return
	EndIf
	int before = akNpc.GetRelationshipRank(PlayerRef)
	int after = before + aiStep
	akNpc.SetRelationshipRank(PlayerRef, after)
	If akNpc.GetRelationshipRank(PlayerRef) != after
		MRB_Text.AddEvent(akNpc.GetDisplayName() + "'s standing with the player did not change.")
		Return
	EndIf
	StorageUtil.SetIntValue(akNpc, KEY_DAY, Utility.GetCurrentGameTime() as int)
	LogChange(akNpc, before, after)
	StorageUtil.UnsetIntValue(akNpc, KEY_DEEDS)  ; counted again from this change
	StorageUtil.UnsetIntValue(akNpc, KEY_OFFENCES)
	WriteStanding(akNpc)  ; closes both actions for today
	MRB_Text.AddEvent(akNpc.GetDisplayName() + " now regards the player as " + RankName(after) + ".")
	MRB_Text.Hud(akNpc.GetDisplayName() + " now regards you as " + RankName(after) + ".")  ; the player sees the change
EndFunction

; One line per change, with the console commands that put the old rank back.
Function LogChange(Actor akNpc, int aiBefore, int aiAfter)
	string ref = MRB_Text.Hex8(akNpc.GetFormID())
	string line = "day " + (Utility.GetCurrentGameTime() as int) + ": " + akNpc.GetDisplayName() + " (" + ref + ") " + RankName(aiBefore) \
		+ " (" + aiBefore + ") -> " + RankName(aiAfter) + " (" + aiAfter + "); deeds " + StorageUtil.GetIntValue(akNpc, KEY_DEEDS) \
		+ ", offences " + StorageUtil.GetIntValue(akNpc, KEY_OFFENCES) + ". Undo in the console: prid " + ref \
		+ " then setrelationshiprank player " + aiBefore + "\n"
	MiscUtil.WriteToFile(CHANGES_FILE, line, true, false)
EndFunction

; The vanilla rank names for the four ranks this script moves between.
string Function RankName(int aiRank)
	string[] names = new string[4]
	names[0] = "a rival"
	names[1] = "an acquaintance"
	names[2] = "a friend"
	names[3] = "a confidant"
	If aiRank < LOWEST || aiRank > HIGHEST
		Return "rank " + aiRank
	EndIf
	Return names[aiRank - LOWEST]
EndFunction
