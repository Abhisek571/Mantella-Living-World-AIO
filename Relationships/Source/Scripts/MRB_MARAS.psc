Scriptname MRB_MARAS extends Quest
{Tells Mantella each conversation NPC's M.A.R.A.S relationship with the player:
status (candidate, engaged, married, divorced or jilted, and on M.A.R.A.S 2.x
dating, lover, ex-dating or ex-lover), the odds of a yes if the player proposes,
polygamy, and the marriage-crisis rule. Lets the NPC act on it: accept a
proposal, break off the engagement, divorce, or settle a marriage crisis, each
after a Yes/No box, and change their affection score from what is said in the
talk or from other modules' MLW_ScoreEvent (deeds, care, gifts, physical). Keeps the wedding day of spouses and writes it into the NPC's file as a
fact. Writes "maras" into the NPC's file so the Integration Hub offers each NPC
only the actions that fit (0 none, 1 may accept a proposal, 2 engaged, 3 married,
4 married and in crisis), and "maras_tracked" for NPCs with a status with the
player. NPCs with MARAS's "ignore
proposal" keyword (followers who marry through their own quest) never get the
proposal odds or action. When the player talks about their marriages, the
"Learn the Player's Spouses" action tells the NPCs who the player is married
and engaged to. Kept in its own script so the Lover's Ledger half still works
without M.A.R.A.S installed.}

Actor Property PlayerRef Auto

string Property ACTION_SPOUSES = "mantella_maras_spouses" AutoReadOnly
string Property ACTION_ACCEPT = "mantella_maras_accept_proposal" AutoReadOnly
string Property ACTION_BREAK = "mantella_maras_break_engagement" AutoReadOnly
string Property ACTION_DIVORCE = "mantella_maras_divorce" AutoReadOnly
string Property ACTION_CRISIS = "mantella_maras_resolve_crisis" AutoReadOnly
string Property ACTION_AFFECTION = "mantella_maras_affection" AutoReadOnly
string Property DIR = "MantellaLivingWorld/npc/" AutoReadOnly
string Property MARAS_ESP = "TT_MARAS.esp" AutoReadOnly
string Property TOUCH_ESP = "Mantella Living World - Touch.esp" AutoReadOnly  ; scores touch scenes itself
string Property FACT_WEDDING = "fact_maras_wedding" AutoReadOnly
string Property KEY_WEDDING_DAY = "MRB_WeddingDay" AutoReadOnly
string Property KEY_WEDDING_DATE = "MRB_WeddingDate" AutoReadOnly
string Property KEY_AFFECTION_DAY = "MRB_AffectionDay" AutoReadOnly
string Property KEY_AFFECTION_USED = "MRB_AffectionUsed" AutoReadOnly
string Property KEY_SCORE_AT = "MRB_ScoreAt_" AutoReadOnly  ; + kind: game time of the last change from that kind
string Property PROFILES = "MantellaLivingWorld/profiles.json" AutoReadOnly  ; the Hub's "what wins them over" ratings
int Property LIMIT_REACHED = 1000 AutoReadOnly
float Property BREAKUP_DAYS = 7.0 AutoReadOnly  ; no proposal this long after a divorce or a called-off engagement
float Property NO_CHANCE = -1.0 AutoReadOnly  ; MarriageChance on M.A.R.A.S 2.x: no number, the talk decides
; Files shared with the Integration Hub's server (game channel): status changes, its requests and their results.
string Property MARRIAGES_FILE = "MantellaLivingWorld/marriages.json" AutoReadOnly
string Property REQUESTS_FILE = "MantellaLivingWorld/requests.json" AutoReadOnly
string Property RESULTS_FILE = "MantellaLivingWorld/request_results.json" AutoReadOnly
string Property FLAGS_FILE = "MantellaLivingWorld/npc_flags.json" AutoReadOnly  ; the Hub's per-NPC switches
string Property KEY_REQUESTS_DONE = "MRB_RequestsDone" AutoReadOnly
int Property MAX_RESULTS = 50 AutoReadOnly  ; results kept in request_results.json (the Hub keeps its newest 50 requests)
; Marriage facts in the NPC's file (see WriteMarasFacts): FACT_PREFIX + the name
string Property FACT_PREFIX = "fact_maras_" AutoReadOnly
string Property FACT_BAND = "band" AutoReadOnly  ; after FACT_PREFIX
string Property FACT_TEMPERAMENT = "temperament" AutoReadOnly  ; after FACT_PREFIX
string Property FACT_HOUSEHOLD = "household" AutoReadOnly  ; after FACT_PREFIX
string Property FACT_RANK_CHANGE = "rank_change" AutoReadOnly  ; after FACT_PREFIX
string Property FACT_INCOME = "income" AutoReadOnly  ; after FACT_PREFIX
string Property FACT_ANNIVERSARY = "anniversary" AutoReadOnly  ; after FACT_PREFIX
string Property FACT_OSTIM_LOVER = "ostim_lover" AutoReadOnly  ; after FACT_PREFIX; kept with or without M.A.R.A.S
string Property KEY_RANK_DAY = "MRB_RankChangeDay" AutoReadOnly
string Property KEY_RANK_UP = "MRB_RankChangeUp" AutoReadOnly
string Property KEY_ENGAGED_DAY = "MRB_EngagedDay" AutoReadOnly
string Property KEY_NO_SHOW = "MRB_WeddingNoShow" AutoReadOnly  ; 1: jilted because the player missed the wedding
string Property FACT_WEDDING_PLAN = "wedding_plan" AutoReadOnly  ; after FACT_PREFIX
string Property KEY_LEFT_TOLD = "MRB_LeftBehindTold" AutoReadOnly  ; 1 once the left-behind partners were told
string Property KEY_LEFT_FACT = "MRB_LeftBehindFact" AutoReadOnly  ; on the left-behind partner's base: the fact this save told
string Property FACT_LEFT_BEHIND = "left_behind" AutoReadOnly  ; after FACT_PREFIX; in the left-behind partner's file
int Property LEFT_BEHIND_DAYS = 30 AutoReadOnly  ; then the left-behind partner stops bringing it up
int Property RANK_FACT_DAYS = 3 AutoReadOnly  ; a promotion or demotion is a fact this many game days
int Property INCOME_MIN_DAYS = 3 AutoReadOnly  ; household income is told from this many days of it
int Property DAYS_PER_YEAR = 365 AutoReadOnly  ; the Tamrielic calendar: twelve months of fixed length

bool maras2x = false  ; set by ProbeMaras when an NPC joins a talk
bool scoring = false  ; one score change at a time, see LockScore
float handlingAt = -1.0  ; real time the current pass over the Hub's requests started (-1: none)
bool logging = false  ; one marriages.json append at a time

Event OnInit()
	Register()
EndEvent

Function Register()
	RegisterForModEvent("MantellaConversation_NPC_Added", "OnNpcAdded")
	RegisterForModEvent("MantellaConversation_Action_" + ACTION_SPOUSES, "OnSpousesLegacy")
	RegisterForModEvent("MantellaConversation_Advanced_Action_" + ACTION_SPOUSES, "OnSpousesAdvanced")
	RegisterForModEvent("MantellaConversation_Action_" + ACTION_ACCEPT, "OnAccept")
	RegisterForModEvent("MantellaConversation_Advanced_Action_" + ACTION_ACCEPT, "OnAcceptAdvanced")
	RegisterForModEvent("MantellaConversation_Action_" + ACTION_BREAK, "OnBreak")
	RegisterForModEvent("MantellaConversation_Advanced_Action_" + ACTION_BREAK, "OnBreakAdvanced")
	RegisterForModEvent("MantellaConversation_Action_" + ACTION_DIVORCE, "OnDivorce")
	RegisterForModEvent("MantellaConversation_Advanced_Action_" + ACTION_DIVORCE, "OnDivorceAdvanced")
	RegisterForModEvent("MantellaConversation_Advanced_Action_" + ACTION_CRISIS, "OnCrisis")
	RegisterForModEvent("MantellaConversation_Action_" + ACTION_CRISIS, "OnCrisisNoDecision")
	RegisterForModEvent("MantellaConversation_Advanced_Action_" + ACTION_AFFECTION, "OnChangeAffection")
	RegisterForModEvent("maras_status_changed", "OnMarasStatusChanged")
	RegisterForModEvent("maras_hierarchy_changed", "OnHierarchyChanged")
	RegisterForModEvent("MLW_ScoreEvent", "OnScoreEvent")
	RegisterForModEvent("Awww_SceneEnded", "OnTouchSceneEnded")
	RegisterForModEvent("MLW_Cheat", "OnCheat")
	RegisterForModEvent("MantellaConversation_Started", "OnTalkStarted")
	RegisterForModEvent("MantellaConversation_Ended", "OnTalkEnded")
	RegisterForMenu("Loading Menu")  ; closes after every game load (and door): when the Hub's requests are read
	registeredVersion = REGISTER_VERSION
EndFunction

; Raised when Register() gains an event: a join re-registers only on a save made before that, not on every join.
int Property REGISTER_VERSION = 3 AutoReadOnly
int registeredVersion = 0

; The Integration Hub MCM's cheats page (testing): a M.A.R.A.S status (0 candidate, 1 engaged, 2 married) or affection
; for the target; "reset" puts back the affection from before the first cheat, but only while the score is still the
; one the last cheat set (MRB_CheatScoreSet): affection earned or lost since then stays. A status change is not undone.
Event OnCheat(Form akNpc, string asWhat, float afValue)
	Actor npc = akNpc as Actor
	If !npc || !MarasLoaded()
		Return
	EndIf
	ProbeMaras()  ; a cheat can come before any talk this session: the version decides which calls work
	string name = npc.GetDisplayName()
	If asWhat == "maras_status"
		string[] names = new string[3]
		names[0] = "candidate"
		names[1] = "engaged"
		names[2] = "married"
		int i = afValue as int
		If i < 0 || i > 2
			Return
		EndIf
		If !StorageUtil.HasIntValue(npc, "MRB_CheatScore")  ; M.A.R.A.S sets the affection with the status
			StorageUtil.SetIntValue(npc, "MRB_CheatScore", MARAS.GetPermanentAffection(npc))
		EndIf
		int scoreBefore = MARAS.GetPermanentAffection(npc)
		Promote(npc, names[i])
		; M.A.R.A.S sets the new affection in its own handler of the status event, a moment later: wait for it (up to
		; 3 s, menu-safe since the MCM is open) so Reset compares against the value the status really gave.
		int tries = 15
		While tries > 0 && MARAS.GetPermanentAffection(npc) == scoreBefore
			Utility.WaitMenuMode(0.2)
			tries -= 1
		EndWhile
		StorageUtil.SetIntValue(npc, "MRB_CheatScoreSet", MARAS.GetPermanentAffection(npc))
	ElseIf asWhat == "maras_affection"
		If CrisisRunning(npc)
			Debug.Notification(name + ": M.A.R.A.S is settling a marriage crisis; debug menu affection changes wait")
			Return
		EndIf
		int old = MARAS.GetPermanentAffection(npc)
		int v = CheatFloor(npc, afValue as int)
		If v != afValue as int
			Debug.Notification(name + ": affection held at 25; lower starts M.A.R.A.S's divorce crisis")
		EndIf
		SetScore(npc, v)
		If MARAS.GetPermanentAffection(npc) != v
			Debug.Notification(name + ": affection unchanged (M.A.R.A.S refused)")
			Return
		EndIf
		If !StorageUtil.HasIntValue(npc, "MRB_CheatScore")
			StorageUtil.SetIntValue(npc, "MRB_CheatScore", old)
		EndIf
		StorageUtil.SetIntValue(npc, "MRB_CheatScoreSet", v)
	ElseIf asWhat == "reset"
		If !StorageUtil.HasIntValue(npc, "MRB_CheatScore")
			Return
		ElseIf CrisisRunning(npc)
			Debug.Notification(name + ": M.A.R.A.S is settling a marriage crisis; affection left as it is")
			Return
		EndIf
		int before = CheatFloor(npc, StorageUtil.GetIntValue(npc, "MRB_CheatScore"))
		int setTo = StorageUtil.GetIntValue(npc, "MRB_CheatScoreSet", -1)
		StorageUtil.UnsetIntValue(npc, "MRB_CheatScore")
		StorageUtil.UnsetIntValue(npc, "MRB_CheatScoreSet")
		If MARAS.GetPermanentAffection(npc) != setTo
			Debug.Notification(name + ": affection changed since the debug menu set it; left as it is")
			Return
		EndIf
		SetScore(npc, before)
	Else
		Return
	EndIf
	WriteGate(npc)
EndEvent

; The lowest affection a cheat may set: 25 for a spouse or fiance, as ApplyChange keeps to. Below 25 M.A.R.A.S starts
; its divorce crisis and moves the spouse out, which a reset cannot undo.
int Function CheatFloor(Actor akNpc, int aiValue)
	If aiValue < 25 && (MARAS.IsNPCStatus(akNpc, "married") || MARAS.IsNPCStatus(akNpc, "engaged"))
		Return 25
	EndIf
	Return aiValue
EndFunction

Event OnSpousesLegacy(Form akSpeaker)
	SendSpouses()
EndEvent

Event OnSpousesAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	SendSpouses()
EndEvent

; Tells the conversation who the player is married and engaged to, then lets
; Mantella continue (the action is marked requires_response).
Function SendSpouses()
	If !MarasLoaded()
		Completed(ACTION_SPOUSES)
		Return
	EndIf
	string married = NameList(MARAS.GetNPCsByStatus("married"), None)
	string engaged = NameList(MARAS.GetNPCsByStatus("engaged"), None)
	string line = ""
	If married != ""
		line = "The player is married to " + married + "."
	EndIf
	If engaged != ""
		If line != ""
			line += " "
		EndIf
		line += "The player is engaged to " + engaged + "."
	EndIf
	If line == ""
		line = "The player is not married or engaged to anyone."
	EndIf
	AddMantellaEvent(line)
	int handle = ModEvent.Create("Mantella_ActionResponseCompleted")
	If handle
		ModEvent.PushString(handle, ACTION_SPOUSES)
		ModEvent.Send(handle)
	EndIf
EndFunction

; "A", "A and B", "A, B and C". Skips dead or missing actors and akSkip.
string Function NameList(Actor[] akActors, Actor akSkip)
	string[] names = new string[20]
	int count = 0
	int i = 0
	While i < akActors.Length && count < names.Length
		If akActors[i] && akActors[i] != akSkip && !akActors[i].IsDead()
			names[count] = akActors[i].GetDisplayName()
			count += 1
		EndIf
		i += 1
	EndWhile
	string result = ""
	i = 0
	While i < count
		If i > 0
			If i == count - 1
				result += " and "
			Else
				result += ", "
			EndIf
		EndIf
		result += names[i]
		i += 1
	EndWhile
	Return result
EndFunction

; M.A.R.A.S is a light plugin: GetModByName is 255 for it, GetLightModByName 65535 when it is not loaded.
bool Function MarasLoaded()
	Return Game.GetModByName(MARAS_ESP) != 255 || Game.GetLightModByName(MARAS_ESP) != 65535
EndFunction

; Only M.A.R.A.S 2.x ships this script.
Function ProbeMaras()
	maras2x = MiscUtil.FileExists("Data/Scripts/TTM_Actions.pex")
EndFunction

; M.A.R.A.S 2.x added an argument to these two calls, so each version has its own script making them.
Function Promote(Actor akNpc, string asStatus)
	If maras2x
		MRB_MarasCalls2x.Promote(akNpc, asStatus)
	Else
		MRB_MarasCalls011.Promote(akNpc, asStatus)
	EndIf
EndFunction

Function SetScore(Actor akNpc, int aiScore)
	If maras2x
		MRB_MarasCalls2x.SetScore(akNpc, aiScore)
	Else
		MRB_MarasCalls011.SetScore(akNpc, aiScore)
	EndIf
EndFunction

; The NPC has a status with the player. -1 is unregistered, 255 only has ties to other NPCs.
bool Function Tracked(Actor akNpc)
	int status = MARAS.GetNpcStatusEnum(akNpc)
	Return status >= 0 && status <= 8
EndFunction

Event OnNpcAdded(Form akActor)
	If StorageUtil.GetIntValue(None, "MLW_TimingOn", 0) == 1  ; speed testing (off by default): one stage-time row
		MiscUtil.WriteToFile("Data/SKSE/Plugins/StorageUtilData/MantellaLivingWorld/timing_game.csv", StorageUtil.GetIntValue(None, "MLW_TimingTalk", 0) + "," + Utility.GetCurrentRealTime() + ",MRB_MARAS,OnNpcAdded_start,\n", true, false)
	EndIf
	If registeredVersion != REGISTER_VERSION
		Register()  ; saves made before these actions existed only registered this event
	EndIf
	Actor npc = akActor as Actor
	If !npc || npc == PlayerRef
		Return
	ElseIf !MarasLoaded()
		; The NPC's file is shared by every save: drop the gates and wedding fact another save wrote.
		string path = DIR + BaseId(npc) + ".json"
		If JsonUtil.HasStringValue(path, FACT_WEDDING) || JsonUtil.GetIntValue(path, "maras") != 0 \
			|| JsonUtil.GetIntValue(path, "maras_tracked") != 0 || JsonUtil.GetIntValue(path, "maras_on") != 0 			|| JsonUtil.HasStringValue(path, "maras_status") || JsonUtil.HasStringValue(path, "marriage_note") || HasAnyFact(path)
			JsonUtil.UnsetStringValue(path, FACT_WEDDING)
			ClearFacts(path)
			JsonUtil.UnsetStringValue(path, "maras_status")
			JsonUtil.UnsetStringValue(path, "marriage_note")
			JsonUtil.SetIntValue(path, "maras", 0)
			JsonUtil.SetIntValue(path, "maras_tracked", 0)
			JsonUtil.SetIntValue(path, "maras_on", 0)
			JsonUtil.Save(path)
			int handle = ModEvent.Create("MLW_RefreshNpc")
			If handle
				ModEvent.PushForm(handle, npc)
				ModEvent.Send(handle)
			EndIf
		EndIf
		WriteOStimLoverOnly(npc, path)  ; also drops an MRB_Close left from before M.A.R.A.S was removed
		Return
	ElseIf !PlayerInTalk()
		; No lines in a talk between NPCs, but the shared file may hold another save's facts: written anew.
		string file = DIR + BaseId(npc) + ".json"
		string before = GateSnapshot(file)
		WriteWeddingFact(npc, file)
		WriteMarasFacts(npc, file, MARAS.GetNpcStatusName(npc), npc.GetActorBase().IsUnique())
		If GateSnapshot(file) != before
			JsonUtil.Save(file)
		EndIf
		Return
	EndIf
	string name = npc.GetDisplayName()
	string status = MARAS.GetNpcStatusName(npc)
	ProbeMaras()
	; M.A.R.A.S starts the crisis at stage 0 and moves it to its talk stage (10: objective, 3-day timer) only from its own
	; dialogue: the spouse joining a talk is that talk.
	If CrisisRunning(npc)
		Quest crisis = Game.GetFormFromFile(0x11A, MARAS_ESP) as Quest  ; TTM_AffectionEstrangedDivorce
		If crisis.GetStage() < 10
			crisis.SetStage(10)
		EndIf
	EndIf
	; Mantella sends this once per NPC per talk. 0.11.1 never adds daily points, so it has no use for this.
	If maras2x && Tracked(npc)
		MRB_MarasCalls2x.CountTalk(npc)
	EndIf
	string line = StatusLine(name, status)
	If status == "Jilted" && StorageUtil.GetIntValue(npc, KEY_NO_SHOW) == 1 && MRB_Text.LossesOn()
		line = name + " was engaged to the player, but the player never came to the wedding and left " + name + " waiting at the altar."
	EndIf
	line = Join(line, CoSpouseLine(npc, status))
	line = Join(line, PolygamyLine(name, status))
	line = Join(line, CrisisLine(npc, name))
	line = Join(line, SameSexLine(npc, name))
	If line != ""
		AddMantellaEvent(line)
	EndIf
	WriteGate(npc)
	; MARAS's chance reads several game stats and is slow: sent on its own, after the status line.
	string odds = OddsLine(npc, name)
	If odds != ""
		AddMantellaEvent(odds)
	EndIf
	If StorageUtil.GetIntValue(None, "MLW_TimingOn", 0) == 1  ; speed testing (off by default): one stage-time row
		MiscUtil.WriteToFile("Data/SKSE/Plugins/StorageUtilData/MantellaLivingWorld/timing_game.csv", StorageUtil.GetIntValue(None, "MLW_TimingTalk", 0) + "," + Utility.GetCurrentRealTime() + ",MRB_MARAS,OnNpcAdded_end,\n", true, false)
	EndIf
EndEvent

; M.A.R.A.S 0.11.1 offers courtship only to the opposite sex by default (MCM: Show start dialogue to genders, global
; TTM_MCM_StartDialGender, 0 = opposite). For a friend or closer of the player's own sex whom M.A.R.A.S does not track,
; the note why nothing can come of a marriage is kept in the NPC's file ("marriage_note"), not sent as an event: the
; Integration Hub adds it only when the player speaks of marrying or proposing, so it is not noise in every talk.
; 2.x keeps that setting in its own settings file: not read there (the README says where to change it). Returns "".
string Function SameSexLine(Actor akNpc, string asName)
	string path = DIR + BaseId(akNpc) + ".json"
	string note = ""
	If !maras2x && !Tracked(akNpc) && akNpc.GetRelationshipRank(PlayerRef) >= 1 		&& akNpc.GetActorBase().GetSex() == PlayerRef.GetActorBase().GetSex() && !IsMinor(akNpc)
		GlobalVariable genders = Game.GetFormFromFile(0x4B, MARAS_ESP) as GlobalVariable  ; TTM_MCM_StartDialGender
		If genders && genders.GetValueInt() == 0
			; Only marriage courting: worded so a friend's hug or other affection is not read as forbidden too.
			note = asName + " cannot be courted for marriage through M.A.R.A.S, which is set to opposite-sex only; friendship and other affection are not affected."
		EndIf
	EndIf
	If JsonUtil.GetStringValue(path, "marriage_note", "") != note
		If note != ""
			JsonUtil.SetStringValue(path, "marriage_note", note)
		Else
			JsonUtil.UnsetStringValue(path, "marriage_note")
		EndIf
		JsonUtil.Save(path)
	EndIf
	Return ""
EndFunction

; Mantella also sends NPC_Added for radiant talks between NPCs; those get no lines and count no talk.
bool Function PlayerInTalk()
	MantellaConversation talk = Game.GetFormFromFile(0x03D41A, "Mantella.esp") as MantellaConversation
	Return talk && talk.IsRunning() && talk.IsPlayerInConversation()
EndFunction

string Function Join(string asA, string asB)
	If asA == ""
		Return asB
	ElseIf asB == ""
		Return asA
	EndIf
	Return asA + " " + asB
EndFunction

; One plain sentence per status. String compares ignore case: MARAS may send "married" or "Married".
string Function StatusLine(string asName, string asStatus)
	If asStatus == "Married"
		Return asName + " is married to the player."
	ElseIf asStatus == "Engaged"
		Return asName + " is engaged to the player."
	ElseIf asStatus == "Candidate"
		Return "The player has shown romantic interest in " + asName + "; they are not engaged."
	ElseIf asStatus == "Divorced"
		Return asName + " and the player were married, but are now divorced."
	ElseIf asStatus == "Jilted"
		Return asName + " was engaged to the player, but the engagement was called off."
	ElseIf asStatus == "Dating"
		Return asName + " and the player are dating."
	ElseIf asStatus == "Lover"
		Return asName + " and the player are lovers."
	ElseIf asStatus == "ExDating"
		Return asName + " and the player used to date, but no longer do."
	ElseIf asStatus == "ExLover"
		Return asName + " and the player used to be lovers, but no longer are."
	EndIf
	Return ""
EndFunction

; The player's other spouses and fiances, so co-spouses in a group know they share the marriage.
string Function CoSpouseLine(Actor akNpc, string asStatus)
	If asStatus != "Married" && asStatus != "Engaged"
		Return ""
	EndIf
	string others = NameList(MARAS.GetNPCsByStatus("married"), akNpc)
	string fiances = NameList(MARAS.GetNPCsByStatus("engaged"), akNpc)
	string line = ""
	If others != ""
		line = "The player is also married to " + others + "."
	EndIf
	If fiances != ""
		line = Join(line, "The player is also engaged to " + fiances + ".")
	EndIf
	If line != ""
		line += " They all share one marriage to the player."
	EndIf
	Return line
EndFunction

string Function PolygamyLine(string asName, string asStatus)
	If (asStatus == "Married" || asStatus == "Engaged") && PolygamyAllowed()
		Return asName + " accepts that the player may take more than one spouse, as Mara allows; that does not mean liking every co-spouse."
	EndIf
	Return ""
EndFunction

; How a proposal would land, from MARAS's own success chance. Only for NPCs who may accept one.
string Function OddsLine(Actor akNpc, string asName)
	If RecentBreakup(akNpc) && Tracked(akNpc) && !MARAS.IsNPCStatus(akNpc, "engaged") && !MARAS.IsNPCStatus(akNpc, "married")
		Return asName + " and the player broke up recently; " + asName + " will not hear a proposal yet."
	ElseIf !MayPropose(akNpc)
		Return ""
	ElseIf Committed() && !PolygamyAllowed()
		Return "If the player proposes, " + asName + " would be puzzled: the player is already committed to someone."
	EndIf
	float chance = MarriageChance(akNpc)
	If chance == NO_CHANCE
		Return "If the player proposes marriage, " + asName + " decides from their history with the player and what the player says now. A refusal is hesitation, not a final answer: asked again on another day, with heartfelt words that fit " + asName + "'s values, " + asName + " may say yes. If " + asName + " accepts, say yes clearly."
	EndIf
	string odds = "would almost certainly refuse, though nothing is impossible"
	If chance >= 0.9
		odds = "would accept at once"
	ElseIf chance >= 0.7
		odds = "would be eager to accept"
	ElseIf chance >= 0.5
		odds = "would probably accept if asked kindly"
	ElseIf chance >= 0.3
		odds = "is unsure and could be swayed by the right words"
	ElseIf chance >= 0.15
		odds = "would likely refuse; only exceptional words could change that"
	EndIf
	string line = "If the player proposes marriage, " + asName + " " + odds + "."
	If chance < 0.9
		line += " A refusal is hesitation, not a final answer: asked again on another day, with heartfelt words that fit " + asName + "'s values, " + asName + " may say yes."
	EndIf
	Return line + " If " + asName + " accepts, say yes clearly."
EndFunction

; MARAS's proposal chance, 0.0-1.0, or NO_CHANCE on 2.x: 2.8 dropped the chance from Papyrus and, like its own AI mode,
; leaves the answer to the talk. 2.x moved "always success" into its own settings and leaves the old key as it was when
; it took it over.
float Function MarriageChance(Actor akNpc)
	If maras2x
		If MRB_MarasCalls2x.AlwaysSuccess()
			Return 1.0
		EndIf
		Return NO_CHANCE
	ElseIf StorageUtil.GetIntValue(None, "AlwaysSuccessMarriage") == 1
		Return 1.0
	EndIf
	Return MRB_MarasCalls011.Chance(akNpc)
EndFunction

string Function CrisisLine(Actor akNpc, string asName)
	If !InCrisis(akNpc)
		Return ""
	EndIf
	Return asName + " and the player are in a marriage crisis. " + asName + " decides in this talk, from what is said now, whether to reconcile or divorce, and asks for no proof, waiting or tasks later."
EndFunction

; MARAS tracks the NPC, they are not engaged or married yet, they do not marry through their own quest, and they did not
; break up with the player in the last week.
bool Function MayPropose(Actor akNpc)
	Keyword ignore = Game.GetFormFromFile(0xC0B, MARAS_ESP) as Keyword  ; TTM_IgnoreProposal
	If !Tracked(akNpc) || MARAS.IsNPCStatus(akNpc, "engaged") || MARAS.IsNPCStatus(akNpc, "married") \
		|| (ignore && akNpc.HasKeyword(ignore)) || RecentBreakup(akNpc)
		Return false
	EndIf
	Return !maras2x || MRB_MarasCalls2x.AvailableForEngagement(akNpc)
EndFunction

; M.A.R.A.S stamps "BrokeupTime" (game days) on a divorce or a called-off engagement, on 0.11.1 and 2.x alike. Engaging
; or marrying sets affection to 100, so a quick re-proposal would undo a divorce's affection 0 and skip the crisis.
bool Function RecentBreakup(Actor akNpc)
	Return Utility.GetCurrentGameTime() < StorageUtil.GetFloatValue(akNpc, "BrokeupTime", -1000.0) + BREAKUP_DAYS
EndFunction

; As MayPropose, and on 0.11.1 the player is free to take another fiance (2.x's AvailableForEngagement checks that).
bool Function CanAccept(Actor akNpc)
	If !MayPropose(akNpc)
		Return false
	EndIf
	Return maras2x || !Committed() || PolygamyAllowed()
EndFunction

bool Function Committed()
	Return MARAS.GetStatusCount("married") + MARAS.GetStatusCount("engaged") > 0
EndFunction

; The MCM toggle, or MARAS's polygamy quest finished (stage 80 also sets the toggle), as MARAS's own wedding checks.
bool Function PolygamyAllowed()
	GlobalVariable allowed = Game.GetFormFromFile(0x06, MARAS_ESP) as GlobalVariable  ; TTM_EnablePolygamyToggle
	Quest polygamy = Game.GetFormFromFile(0x5C, MARAS_ESP) as Quest  ; TTM_EnablePolygamy, 80 = accepted
	Return (allowed && allowed.GetValue() == 1) || (polygamy && (polygamy.IsCompleted() || polygamy.GetStage() >= 80))
EndFunction

; MARAS's low-affection divorce quest is at its talk stage (10) with this spouse.
bool Function InCrisis(Actor akNpc)
	Quest crisis = Game.GetFormFromFile(0x11A, MARAS_ESP) as Quest  ; TTM_AffectionEstrangedDivorce
	If !crisis || !crisis.IsRunning() || crisis.GetStage() != 10
		Return false
	EndIf
	ReferenceAlias spouse = crisis.GetAliasByName("Spouse") as ReferenceAlias
	Return spouse && spouse.GetActorRef() == akNpc
EndFunction

; The crisis quest is running with this spouse at any stage, also before the talk stage (0: the player has not
; spoken to them yet). Affection changes wait for MARAS to settle it.
bool Function CrisisRunning(Actor akNpc)
	Quest crisis = Game.GetFormFromFile(0x11A, MARAS_ESP) as Quest  ; TTM_AffectionEstrangedDivorce
	If !crisis || !crisis.IsRunning()
		Return false
	EndIf
	ReferenceAlias spouse = crisis.GetAliasByName("Spouse") as ReferenceAlias
	Return spouse && spouse.GetActorRef() == akNpc
EndFunction

int Function GateValue(Actor akNpc)
	If MARAS.IsNPCStatus(akNpc, "married")
		If InCrisis(akNpc)
			Return 4
		EndIf
		Return 3
	ElseIf MARAS.IsNPCStatus(akNpc, "engaged")
		Return 2
	ElseIf CanAccept(akNpc)
		Return 1
	EndIf
	Return 0
EndFunction

; Also marks engaged, married, dating and lover NPCs close (MRB_Close, read by the Integration Hub and by Arousal), so close-only
; actions work without the Arousal module, and asks the Hub to rewrite the NPC's file with it.
; A generic (non-unique) NPC shares its file with every actor of that base (two Whiterun Guards): such a spouse gets no
; marriage actions, or a stranger of the same base would be offered them too. MRB_Close stays on the reference.
Function WriteGate(Actor akNpc)
	string path = DIR + BaseId(akNpc) + ".json"
	int gate = GateValue(akNpc)
	string status = MARAS.GetNpcStatusName(akNpc)
	If !MRB_Text.FileIsOthers(akNpc.GetActorBase(), path)  ; a status change can come for an NPC who is in no talk
		WriteGateFile(akNpc, path, gate, status)
	EndIf
	int close = (gate >= 2 || status == "Dating" || status == "Lover" || OStimLover(akNpc)) as int
	bool changed = StorageUtil.GetIntValue(akNpc, "MRB_Close", -1) != close || StorageUtil.GetIntValue(akNpc, "MRB_GateSent", -1) != gate
	StorageUtil.SetIntValue(akNpc, "MRB_Close", close)
	If changed  ; the Hub rewrites its part of the file only when what it reads from here changed
		StorageUtil.SetIntValue(akNpc, "MRB_GateSent", gate)
		int handle = ModEvent.Create("MLW_RefreshNpc")
		If handle
			ModEvent.PushForm(handle, akNpc)
			ModEvent.Send(handle)
		EndIf
	EndIf
EndFunction

Function WriteGateFile(Actor akNpc, string path, int gate, string status)
	bool unique = akNpc.GetActorBase().IsUnique()
	string before = GateSnapshot(path)  ; saved only when a value changed: this runs on every join
	If unique
		JsonUtil.SetIntValue(path, "maras", gate)
	Else
		JsonUtil.SetIntValue(path, "maras", 0)
	EndIf
	JsonUtil.SetIntValue(path, "maras_on", 1)  ; gates the spouses action: only offered with M.A.R.A.S installed
	JsonUtil.SetIntValue(path, "maras_tracked", (unique && Tracked(akNpc) && !CrisisRunning(akNpc)) as int)  ; gates the affection action
	WriteWeddingFact(akNpc, path)
	WriteMarasFacts(akNpc, path, status, unique)
	; the status name with the player (Married, Engaged, Dating, Lover, ...), for the Hub's Characters page
	; facts; a generic NPC shares the file with every actor of that base, so theirs stays empty
	If unique
		JsonUtil.SetStringValue(path, "maras_status", status)
	Else
		JsonUtil.SetStringValue(path, "maras_status", "")
	EndIf
	If GateSnapshot(path) != before
		JsonUtil.Save(path)
	EndIf
EndFunction

; The values WriteGate writes, as one string to compare before and after.
string Function GateSnapshot(string asPath)
	Return JsonUtil.GetIntValue(asPath, "maras", -1) + "|" + JsonUtil.GetIntValue(asPath, "maras_on", -1) + "|" + JsonUtil.GetIntValue(asPath, "maras_tracked", -1) \
		+ "|" + JsonUtil.HasStringValue(asPath, "maras_status") + "|" + JsonUtil.GetStringValue(asPath, "maras_status") \
		+ "|" + JsonUtil.HasStringValue(asPath, FACT_WEDDING) + "|" + JsonUtil.GetStringValue(asPath, FACT_WEDDING) \
		+ "|" + FactSnapshot(asPath)
EndFunction

; ---- Marriage facts for the Hub (fact_maras_*: "day|expires_day|priority|text", read by the Hub as definite facts) ----
; Each is written into the NPC's file when they join a talk or their status changes, and left as it is until it
; changes, so the Hub keeps it cached; "" removes it. A generic NPC shares the file with every actor of that base:
; none of these are written for them.

string Function FactSnapshot(string asPath)
	Return JsonUtil.GetStringValue(asPath, FACT_PREFIX + FACT_BAND) + "|" \
		+ JsonUtil.GetStringValue(asPath, FACT_PREFIX + FACT_TEMPERAMENT) + "|" \
		+ JsonUtil.GetStringValue(asPath, FACT_PREFIX + FACT_HOUSEHOLD) + "|" \
		+ JsonUtil.GetStringValue(asPath, FACT_PREFIX + FACT_RANK_CHANGE) + "|" \
		+ JsonUtil.GetStringValue(asPath, FACT_PREFIX + FACT_INCOME) + "|" \
		+ JsonUtil.GetStringValue(asPath, FACT_PREFIX + FACT_ANNIVERSARY) + "|" 		+ JsonUtil.GetStringValue(asPath, FACT_PREFIX + FACT_OSTIM_LOVER) + "|" 		+ JsonUtil.GetStringValue(asPath, FACT_PREFIX + FACT_WEDDING_PLAN) + "|" \
		+ JsonUtil.GetStringValue(asPath, FACT_PREFIX + FACT_LEFT_BEHIND)
EndFunction

Function WriteMarasFacts(Actor akNpc, string asPath, string asStatus, bool abUnique)
	If !abUnique
		ClearFacts(asPath)
		Return
	EndIf
	SetFact(asPath, FACT_BAND, BandFact(akNpc, asStatus))
	SetFact(asPath, FACT_TEMPERAMENT, TemperamentFact(akNpc, asStatus))
	SetFact(asPath, FACT_HOUSEHOLD, HouseholdFact(akNpc, asStatus))
	SetFact(asPath, FACT_RANK_CHANGE, RankChangeFact(akNpc, asStatus))
	SetFact(asPath, FACT_INCOME, IncomeFact(akNpc, asStatus))
	SetFact(asPath, FACT_ANNIVERSARY, AnniversaryFact(akNpc, asStatus))
	SetFact(asPath, FACT_WEDDING_PLAN, WeddingPlanFact(akNpc, asStatus))
	SetFact(asPath, FACT_LEFT_BEHIND, LeftBehindFact(akNpc, asPath))
	If StatusGroup(asStatus) == 1  ; a M.A.R.A.S partner: the status line already says what they are
		SetFact(asPath, FACT_OSTIM_LOVER, "")
	Else
		SetFact(asPath, FACT_OSTIM_LOVER, OStimLoverFact(akNpc))
	EndIf
EndFunction

bool Function HasAnyFact(string asPath)
	Return JsonUtil.HasStringValue(asPath, FACT_PREFIX + FACT_BAND) \
		|| JsonUtil.HasStringValue(asPath, FACT_PREFIX + FACT_TEMPERAMENT) \
		|| JsonUtil.HasStringValue(asPath, FACT_PREFIX + FACT_HOUSEHOLD) \
		|| JsonUtil.HasStringValue(asPath, FACT_PREFIX + FACT_RANK_CHANGE) \
		|| JsonUtil.HasStringValue(asPath, FACT_PREFIX + FACT_INCOME) \
		|| JsonUtil.HasStringValue(asPath, FACT_PREFIX + FACT_ANNIVERSARY) 		|| JsonUtil.HasStringValue(asPath, FACT_PREFIX + FACT_WEDDING_PLAN) \
		|| JsonUtil.HasStringValue(asPath, FACT_PREFIX + FACT_LEFT_BEHIND)
EndFunction

Function ClearFacts(string asPath)
	JsonUtil.UnsetStringValue(asPath, FACT_PREFIX + FACT_BAND)
	JsonUtil.UnsetStringValue(asPath, FACT_PREFIX + FACT_TEMPERAMENT)
	JsonUtil.UnsetStringValue(asPath, FACT_PREFIX + FACT_HOUSEHOLD)
	JsonUtil.UnsetStringValue(asPath, FACT_PREFIX + FACT_RANK_CHANGE)
	JsonUtil.UnsetStringValue(asPath, FACT_PREFIX + FACT_INCOME)
	JsonUtil.UnsetStringValue(asPath, FACT_PREFIX + FACT_ANNIVERSARY)
	JsonUtil.UnsetStringValue(asPath, FACT_PREFIX + FACT_WEDDING_PLAN)
	JsonUtil.UnsetStringValue(asPath, FACT_PREFIX + FACT_LEFT_BEHIND)
EndFunction

; ---- OStim Lovers ----
; OStim Lovers adds an NPC to its LoverDialogueFaction in the same dialogue fragment that starts their first scene with
; the player (OStimLoverDialogueScript.NewLover), so membership means the affair really began, not only that the lover
; dialogue was unlocked. Such an NPC counts as close (MRB_Close: close and intimate for the Hub, Arousal and Survival),
; like a M.A.R.A.S lover, and is told they are the player's lover.
bool Function OStimLover(Actor akNpc)
	Faction lovers = Game.GetFormFromFile(0x03B3CF, "OStim Lovers.esp") as Faction  ; LoverDialogueFaction
	Return lovers && akNpc.IsInFaction(lovers) && !IsMinor(akNpc)
EndFunction

string Function OStimLoverFact(Actor akNpc)
	If !OStimLover(akNpc) || !akNpc.GetActorBase().IsUnique()
		Return ""
	EndIf
	Return "-1|-1|2|" + akNpc.GetDisplayName() + " and the player are lovers; it is an affair between the two of them."
EndFunction

; Without M.A.R.A.S only the OStim Lovers part of the close mark and its fact are kept; saved and refreshed on change.
Function WriteOStimLoverOnly(Actor akNpc, string asPath)
	int close = OStimLover(akNpc) as int
	string fact = JsonUtil.GetStringValue(asPath, FACT_PREFIX + FACT_OSTIM_LOVER)
	SetFact(asPath, FACT_OSTIM_LOVER, OStimLoverFact(akNpc))
	If JsonUtil.GetStringValue(asPath, FACT_PREFIX + FACT_OSTIM_LOVER) != fact
		JsonUtil.Save(asPath)
	EndIf
	If StorageUtil.GetIntValue(akNpc, "MRB_Close", 0) == close
		Return
	ElseIf close == 0
		StorageUtil.UnsetIntValue(akNpc, "MRB_Close")
	Else
		StorageUtil.SetIntValue(akNpc, "MRB_Close", close)
	EndIf
	int handle = ModEvent.Create("MLW_RefreshNpc")
	If handle
		ModEvent.PushForm(handle, akNpc)
		ModEvent.Send(handle)
	EndIf
EndFunction

; asName: the fact's name after FACT_PREFIX.
Function SetFact(string asPath, string asName, string asValue)
	If asValue == ""
		JsonUtil.UnsetStringValue(asPath, FACT_PREFIX + asName)
	ElseIf JsonUtil.GetStringValue(asPath, FACT_PREFIX + asName) != asValue
		JsonUtil.SetStringValue(asPath, FACT_PREFIX + asName, asValue)
	EndIf
EndFunction

; 1 for a partner (married, engaged, dating, lover), 2 for an ex (divorced, jilted, ex-dating, ex-lover), 0 otherwise.
int Function StatusGroup(string asStatus)
	string[] partners = new string[4]
	partners[0] = "Married"
	partners[1] = "Engaged"
	partners[2] = "Dating"
	partners[3] = "Lover"
	string[] exes = new string[4]
	exes[0] = "Divorced"
	exes[1] = "Jilted"
	exes[2] = "ExDating"
	exes[3] = "ExLover"
	If partners.Find(asStatus) >= 0
		Return 1
	ElseIf exes.Find(asStatus) >= 0
		Return 2
	EndIf
	Return 0
EndFunction

; The M.A.R.A.S affection score as four plain bands (0-24, 25-49, 50-74, 75+), the split M.A.R.A.S's own prompts use.
; Never the number: only how the NPC feels about the marriage (or how it ended, for an ex). Changes rarely, so cached.
string Function BandFact(Actor akNpc, string asStatus)
	int group = StatusGroup(asStatus)
	If group == 0
		Return ""
	EndIf
	int band = AffectionBand(MARAS.GetPermanentAffection(akNpc))
	If group == 2 && band == 0 && !MRB_Text.LossesOn()  ; "still resents" only with MRB_Losses on
		Return ""
	EndIf
	string name = akNpc.GetDisplayName()
	string[] texts = new string[4]
	If group == 1
		string bond = BondWord(asStatus)
		texts[0] = name + " has grown cold about the " + bond + " with the player and doubts it."
		texts[1] = name + " feels unsure about the " + bond + " with the player lately."
		texts[2] = name + " is content in the " + bond + " with the player."
		texts[3] = name + " is happy and devoted in the " + bond + " with the player."
	Else
		texts[0] = name + " still resents how things ended with the player."
		texts[1] = name + " has mostly made peace with how things ended with the player."
		texts[2] = name + " thinks of the player fondly again."
		texts[3] = name + " still has strong feelings for the player."
	EndIf
	Return "-1|-1|2|" + texts[band]
EndFunction

int Function AffectionBand(int aiScore)
	If aiScore < 25
		Return 0
	ElseIf aiScore < 50
		Return 1
	ElseIf aiScore < 75
		Return 2
	EndIf
	Return 3
EndFunction

string Function BondWord(string asStatus)
	If asStatus == "Married"
		Return "marriage"
	ElseIf asStatus == "Engaged"
		Return "engagement"
	EndIf
	Return "relationship"
EndFunction

; M.A.R.A.S's temperament and social class for the NPC: game facts that drive how its affection rules treat them
; (promotions, gifts, nights together). Only for NPCs with a status with the player.
string Function TemperamentFact(Actor akNpc, string asStatus)
	If StatusGroup(asStatus) == 0 && asStatus != "Candidate"
		Return ""
	EndIf
	string temperament = MARAS.GetNpcCurrentTypeName(akNpc, "temperament")
	string meaning = TemperamentMeaning(temperament)
	If meaning == ""
		Return ""
	EndIf
	string line = "M.A.R.A.S rates " + akNpc.GetDisplayName() + "'s temperament in love as " + temperament + ": " + meaning + "."
	string socialClass = MARAS.GetNpcCurrentTypeName(akNpc, "socialClass")
	If socialClass != "" && socialClass != "Unknown"
		line += " Social standing: " + socialClass + "."
	EndIf
	Return "-1|-1|1|" + line
EndFunction

; What each M.A.R.A.S temperament changes in its affection rules (TTM_ServiceAffection); "" for an unknown one.
string Function TemperamentMeaning(string asTemperament)
	string[] names = new string[5]
	string[] meanings = new string[5]
	names[0] = "Proud"
	meanings[0] = "being ranked above other spouses matters a great deal, and a demotion stings"
	names[1] = "Humble"
	meanings[1] = "rank among spouses matters little"
	names[2] = "Jealous"
	meanings[2] = "time, nights and closeness with the player matter a great deal"
	names[3] = "Romantic"
	meanings[3] = "gifts, nights together and closeness mean a great deal"
	names[4] = "Independent"
	meanings[4] = "needs room of their own and does not crave constant closeness"
	int i = names.Find(asTemperament)
	If i < 0
		Return ""
	EndIf
	Return meanings[i]
EndFunction

; A spouse's place among several spouses (M.A.R.A.S hierarchy, only with two or more spouses) and the player's house
; they live in, with the other spouses living there.
string Function HouseholdFact(Actor akNpc, string asStatus)
	If asStatus != "Married"
		Return ""
	EndIf
	string name = akNpc.GetDisplayName()
	string line = ""
	If MARAS.GetStatusCount("married") >= 2
		int rank = MARAS.GetHierarchyRank(akNpc)
		string[] places = new string[3]
		places[0] = "first"
		places[1] = "second"
		places[2] = "third"
		If rank >= 0 && rank <= 2
			line = name + " is the player's " + places[rank] + " spouse in standing."
		Else
			line = name + " is not among the player's three leading spouses in standing."
		EndIf
	EndIf
	Location house = MARAS.GetTenantHouse(akNpc)
	If house && house.GetName() != ""
		string others = NameList(MARAS.GetPlayerHouseTenants(house), akNpc)
		string home = name + " lives at the player's house " + house.GetName()
		If others != ""
			home += " with " + others
		EndIf
		line = Join(line, home + ".")
	EndIf
	If line == ""
		Return ""
	EndIf
	Return "-1|-1|2|" + line
EndFunction

; M.A.R.A.S sends this when the player promotes or demotes a spouse: the day is kept, the fact lasts RANK_FACT_DAYS.
Event OnHierarchyChanged(string asEventName, string asPromoteDemote, float afRankDiff, Form akSpouse)
	Actor spouse = akSpouse as Actor
	If !spouse || afRankDiff == 0.0
		Return
	EndIf
	ProbeMaras()  ; WriteGate's CanAccept needs it, and this can come before any talk this session
	StorageUtil.SetIntValue(spouse, KEY_RANK_DAY, Utility.GetCurrentGameTime() as int)
	StorageUtil.SetIntValue(spouse, KEY_RANK_UP, (afRankDiff > 0.0) as int)
	WriteGate(spouse)
EndEvent

string Function RankChangeFact(Actor akNpc, string asStatus)
	int day = StorageUtil.GetIntValue(akNpc, KEY_RANK_DAY, -1)
	If asStatus != "Married" || day < 0 || (Utility.GetCurrentGameTime() as int) > day + RANK_FACT_DAYS
		Return ""
	EndIf
	string change = "demoted " + akNpc.GetDisplayName() + " among the spouses"
	If StorageUtil.GetIntValue(akNpc, KEY_RANK_UP) == 1
		change = "promoted " + akNpc.GetDisplayName() + " among the spouses"
	EndIf
	Return day + "|" + (day + RANK_FACT_DAYS) + "|3|The player " + change
EndFunction

; The household income M.A.R.A.S pays a spouse's share out at (100 gold a day since the last time, at most 500), shown
; only from INCOME_MIN_DAYS so it is not a line in every talk. M.A.R.A.S keeps the day in "LastTimeSharedIncome".
string Function IncomeFact(Actor akNpc, string asStatus)
	float last = StorageUtil.GetFloatValue(akNpc, "LastTimeSharedIncome", -1.0)
	If asStatus != "Married" || last < 0.0
		Return ""
	EndIf
	int days = (Utility.GetCurrentGameTime() - last) as int
	If days < INCOME_MIN_DAYS
		Return ""
	EndIf
	int gold = days * 100
	If gold > 500
		gold = 500
	EndIf
	Return "-1|-1|1|" + akNpc.GetDisplayName() + " is holding " + gold + " gold of household income for the player, ready to hand over when asked."
EndFunction

; ---- Wedding day and the no-show ----
; M.A.R.A.S runs the game's own wedding quests: RelationshipMarriage (engagement, LoveInterest) and
; RelationshipMarriageWedding (the ceremony; stage 100 married, stage 200 cancelled, which M.A.R.A.S turns into jilted;
; the game cancels it when the player does not come). Destination Weddings may move the ceremony: the place is read
; from the quest's TempleofMara alias when it is a location.

; While engaged and the ceremony is arranged for this NPC: that it is, and where.
string Function WeddingPlanFact(Actor akNpc, string asStatus)
	Quest wedding = Game.GetFormFromFile(0x07404E, "Skyrim.esm") as Quest  ; RelationshipMarriageWedding
	If asStatus != "Engaged" || !wedding || !wedding.IsRunning() || wedding.GetStageDone(100) || wedding.GetStageDone(200) 		|| QuestActor(wedding, "LoveInterest") != akNpc
		Return ""
	EndIf
	string line = "The wedding of " + akNpc.GetDisplayName() + " and the player is arranged"
	LocationAlias temple = wedding.GetAliasByName("TempleofMara") as LocationAlias
	If temple && temple.GetLocation() && temple.GetLocation().GetName() != ""
		line += " at " + temple.GetLocation().GetName()
	EndIf
	Return "-1|-1|3|" + line + "; " + akNpc.GetDisplayName() + " expects the player to come."
EndFunction

; On a change to jilted, whether the wedding was cancelled with this NPC as the one to marry (the player did not come)
; rather than called off in a talk; anything else clears it.
Function KeepHowItEnded(Actor akNpc, string asStatus)
	If asStatus != "jilted"
		If asStatus != ""
			StorageUtil.UnsetIntValue(akNpc, KEY_NO_SHOW)
		EndIf
		Return
	EndIf
	Quest wedding = Game.GetFormFromFile(0x07404E, "Skyrim.esm") as Quest
	Quest engagement = Game.GetFormFromFile(0x074793, "Skyrim.esm") as Quest  ; RelationshipMarriage
	bool theirs = QuestActor(wedding, "LoveInterest") == akNpc || QuestActor(engagement, "LoveInterest") == akNpc
	If wedding && wedding.GetStageDone(200) && theirs
		StorageUtil.SetIntValue(akNpc, KEY_NO_SHOW, 1)
	Else
		StorageUtil.UnsetIntValue(akNpc, KEY_NO_SHOW)
	EndIf
EndFunction

Actor Function QuestActor(Quest akQuest, string asAlias)
	If !akQuest
		Return None
	EndIf
	ReferenceAlias found = akQuest.GetAliasByName(asAlias) as ReferenceAlias
	If found
		Return found.GetActorReference()
	EndIf
	Return None
EndFunction

; ---- The one left behind ----
; When an NPC becomes engaged to (or marries) the player through M.A.R.A.S, their own husband, wife or courting partner
; from the game's relationship records is told, once: a fact in that partner's file for LEFT_BEHIND_DAYS game days
; (the Hub adds how long ago), kept on their base record too, as every save shares the file. From powerofthree's Papyrus Extender (base records: the partner need not be loaded),
; else Relations Finder (loaded partners); with neither nothing is written.
Function TellLeftBehind(Actor akNpc, string asStatus)
	If (asStatus != "engaged" && asStatus != "married") || asStatus != MARAS.GetNpcStatusName(akNpc) 		|| StorageUtil.GetIntValue(akNpc, KEY_LEFT_TOLD) == 1 || !MRB_Text.LossesOn()
		Return
	EndIf
	ActorBase[] partners = LeftBehindPartners(akNpc)
	If !partners
		Return
	EndIf
	StorageUtil.SetIntValue(akNpc, KEY_LEFT_TOLD, 1)
	int today = Utility.GetCurrentGameTime() as int
	string what = "to become engaged to the player"
	If asStatus == "married"
		what = "to marry the player"
	EndIf
	string dates = today + "|" + (today + LEFT_BEHIND_DAYS) + "|2|"
	int i = 0
	While i < partners.Length
		If partners[i] && partners[i] != PlayerRef.GetActorBase() && partners[i].IsUnique()
			string path = DIR + Hex6(partners[i].GetFormID(), "0123456789ABCDEF") + ".json"
			string fact = dates + akNpc.GetDisplayName() + " left " + partners[i].GetName() + " " + what + "."
			StorageUtil.SetStringValue(partners[i], KEY_LEFT_FACT, fact)
			If !MRB_Text.FileIsOthers(partners[i], path)
				JsonUtil.SetStringValue(path, FACT_PREFIX + FACT_LEFT_BEHIND, fact)
				JsonUtil.Save(path)
			EndIf
		EndIf
		i += 1
	EndWhile
EndFunction

; What this save told akNpc about the partner who left them, until LEFT_BEHIND_DAYS are over; "" when it told nothing
; (the file may hold what another save told) or with MRB_Losses off. A save from before the fact was kept on the base
; record takes it over from the file when it did tell somebody's partner that (ToldHere).
string Function LeftBehindFact(Actor akNpc, string asPath)
	If !MRB_Text.LossesOn()
		Return ""
	EndIf
	ActorBase base = akNpc.GetActorBase()
	string fact = StorageUtil.GetStringValue(base, KEY_LEFT_FACT)
	If fact == ""
		fact = JsonUtil.GetStringValue(asPath, FACT_PREFIX + FACT_LEFT_BEHIND)
		If fact == "" || !ToldHere(fact)
			Return ""
		EndIf
	EndIf
	int told = StringUtil.Split(fact, "|")[0] as int
	int today = Utility.GetCurrentGameTime() as int
	If told > today || today > told + LEFT_BEHIND_DAYS
		StorageUtil.UnsetStringValue(base, KEY_LEFT_FACT)
		Return ""
	EndIf
	StorageUtil.SetStringValue(base, KEY_LEFT_FACT, fact)
	Return fact
EndFunction

; One of the player's partners or exes in this save (a short list) has told their own partner, and the fact is about them.
bool Function ToldHere(string asFact)
	string[] statuses = new string[4]
	statuses[0] = "engaged"
	statuses[1] = "married"
	statuses[2] = "divorced"
	statuses[3] = "jilted"
	int s = 0
	While s < statuses.Length
		Actor[] partners = MARAS.GetNPCsByStatus(statuses[s])
		int i = 0
		While partners && i < partners.Length
			If partners[i] && StorageUtil.GetIntValue(partners[i], KEY_LEFT_TOLD) == 1 \
				&& StringUtil.Find(asFact, "|" + partners[i].GetDisplayName() + " left ") >= 0
				Return true
			EndIf
			i += 1
		EndWhile
		s += 1
	EndWhile
	Return false
EndFunction

; The NPC's game spouse and courting partners, as base records; None when no lookup is installed.
ActorBase[] Function LeftBehindPartners(Actor akNpc)
	ActorBase base = akNpc.GetActorBase()
	If SKSE.GetPluginVersion("powerofthree's Papyrus Extender") >= 0
		ActorBase[] spouses = PO3_SKSEFunctions.GetRelationships(base, Game.GetFormFromFile(0x0142CA, "Skyrim.esm") as AssociationType)
		ActorBase[] courting = PO3_SKSEFunctions.GetRelationships(base, Game.GetFormFromFile(0x01EE23, "Skyrim.esm") as AssociationType)
		Return JoinBases(spouses, courting)
	ElseIf SKSE.GetPluginVersion("RelationsFinder") >= 0
		Return JoinBases(BasesOf(TTRF_RelationsFinder.GetNpcRelationships(akNpc, "Spouse")), 			BasesOf(TTRF_RelationsFinder.GetNpcRelationships(akNpc, "Courting")))
	EndIf
	Return None
EndFunction

ActorBase[] Function BasesOf(Actor[] akActors)
	ActorBase[] out = new ActorBase[4]
	int n = 0
	int i = 0
	While akActors && i < akActors.Length && n < out.Length
		If akActors[i]
			out[n] = akActors[i].GetActorBase()
			n += 1
		EndIf
		i += 1
	EndWhile
	Return out
EndFunction

; Up to 4 of each list, empty slots left as None.
ActorBase[] Function JoinBases(ActorBase[] akFirst, ActorBase[] akSecond)
	ActorBase[] out = new ActorBase[8]
	int n = 0
	int i = 0
	While akFirst && i < akFirst.Length && i < 4
		out[n] = akFirst[i]
		n += 1
		i += 1
	EndWhile
	i = 0
	While akSecond && i < akSecond.Length && i < 4
		If out.Find(akSecond[i]) < 0
			out[n] = akSecond[i]
			n += 1
		EndIf
		i += 1
	EndWhile
	Return out
EndFunction

; The engagement day, kept from the change to engaged while they stay engaged or married; dropped for anything else.
Function KeepEngagementDay(Actor akNpc, string asStatus)
	If asStatus == "engaged" && MARAS.IsNPCStatus(akNpc, "engaged")
		StorageUtil.SetIntValue(akNpc, KEY_ENGAGED_DAY, Utility.GetCurrentGameTime() as int)
	ElseIf !MARAS.IsNPCStatus(akNpc, "engaged") && !MARAS.IsNPCStatus(akNpc, "married")
		StorageUtil.UnsetIntValue(akNpc, KEY_ENGAGED_DAY)
	EndIf
EndFunction

; On the day itself only: a wedding (married) or engagement (engaged or married) anniversary, a whole number of years
; on. It expires that day; nothing is said the day after, whether or not the player mentioned it.
string Function AnniversaryFact(Actor akNpc, string asStatus)
	If asStatus != "Married" && asStatus != "Engaged"
		Return ""
	EndIf
	int today = Utility.GetCurrentGameTime() as int
	string name = akNpc.GetDisplayName()
	string line = ""
	If asStatus == "Married"
		line = AnniversaryLine(StorageUtil.GetIntValue(akNpc, KEY_WEDDING_DAY, -1), today, "wedding anniversary", name)
	EndIf
	line = Join(line, AnniversaryLine(StorageUtil.GetIntValue(akNpc, KEY_ENGAGED_DAY, -1), today, "anniversary of the engagement", name))
	If line == ""
		Return ""
	EndIf
	Return "-1|" + today + "|3|" + line
EndFunction

; "Today is the 2nd wedding anniversary of Ysolda and the player." or "" when today is not one.
string Function AnniversaryLine(int aiDay, int aiToday, string asWhat, string asName)
	int days = aiToday - aiDay
	If aiDay < 0 || days <= 0 || days % DAYS_PER_YEAR != 0
		Return ""
	EndIf
	Return "Today is the " + Ordinal(days / DAYS_PER_YEAR) + " " + asWhat + " of " + asName + " and the player."
EndFunction

; 1st, 2nd, 3rd, 4th ... 11th, 12th, 13th, 21st.
string Function Ordinal(int aiNumber)
	int lastTwo = aiNumber % 100
	int last = aiNumber % 10
	If lastTwo >= 11 && lastTwo <= 13
		Return aiNumber + "th"
	ElseIf last == 1
		Return aiNumber + "st"
	ElseIf last == 2
		Return aiNumber + "nd"
	ElseIf last == 3
		Return aiNumber + "rd"
	EndIf
	Return aiNumber + "th"
EndFunction
; The wedding date of a spouse whose wedding this script saw. The Hub adds "(N days ago)" after the text, so the last
; sentence is the one about the wedding day. No countdown: the file is shared by every save and may be read days later.
Function WriteWeddingFact(Actor akNpc, string asPath)
	int day = StorageUtil.GetIntValue(akNpc, KEY_WEDDING_DAY, -1)
	If day < 0 || !MARAS.IsNPCStatus(akNpc, "married") || !akNpc.GetActorBase().IsUnique()
		JsonUtil.UnsetStringValue(asPath, FACT_WEDDING)
		Return
	EndIf
	string date = StorageUtil.GetStringValue(akNpc, KEY_WEDDING_DATE)
	string text = "Their wedding anniversary falls on " + date + " each year. " + akNpc.GetDisplayName() + " and the player married on that date"
	JsonUtil.SetStringValue(asPath, FACT_WEDDING, day + "|-1|2|" + text)
EndFunction

; M.A.R.A.S also sends this for ties between NPCs, so the status with the player is read back.
Event OnMarasStatusChanged(string asEventName, string asStatus, float afStatusEnum, Form akNpc)
	Actor npc = akNpc as Actor
	If !npc || npc == PlayerRef
		Return
	EndIf
	ProbeMaras()  ; WriteGate's CanAccept needs it, and this can come before any talk this session
	bool hasDay = StorageUtil.HasIntValue(npc, KEY_WEDDING_DAY)
	If MARAS.IsNPCStatus(npc, "married")
		; Only a change to married is a wedding: on 2.x a spouse married before this module can get this event for
		; a tie with another NPC.
		If !hasDay && asStatus == "married"
			StorageUtil.SetIntValue(npc, KEY_WEDDING_DAY, Utility.GetCurrentGameTime() as int)
			StorageUtil.SetStringValue(npc, KEY_WEDDING_DATE, TodaysDate())
		EndIf
	ElseIf hasDay
		StorageUtil.UnsetIntValue(npc, KEY_WEDDING_DAY)
		StorageUtil.UnsetStringValue(npc, KEY_WEDDING_DATE)
	EndIf
	KeepEngagementDay(npc, asStatus)
	TellLeftBehind(npc, asStatus)
	KeepHowItEnded(npc, asStatus)
	; Every change with the player (an ex is no longer close) is written now: the Hub and Arousal read MRB_Close as
	; the next talk starts, before this script's own WriteGate runs. Ties between other NPCs are left alone.
	If Tracked(npc) || StorageUtil.GetIntValue(npc, "MRB_Close", 0) > 0
		; On 2.x the event can be about a tie with another NPC: only a status that is now the one with the player is logged.
		If asStatus != "" && asStatus == MARAS.GetNpcStatusName(npc)
			LogMarriage(npc, asStatus)
		EndIf
		WriteGate(npc)
	EndIf
EndEvent

; Appends {base, name, status, day, commanded, player} to marriages.json for the Hub's server. commanded is 1 when an
; absolute command from the Integration Hub was in force on the NPC at that moment.
Function LogMarriage(Actor akNpc, string asStatus)
	float now = Utility.GetCurrentGameTime()
	string raw = "{\"base\":\"" + BaseId(akNpc) + "\",\"name\":" + MRB_Text.Quote(akNpc.GetDisplayName()) \
		+ ",\"status\":" + MRB_Text.Quote(asStatus) + ",\"day\":" + now + ",\"commanded\":" + (Commanded(akNpc) as int) \
		+ ",\"player\":" + MRB_Text.Quote(PlayerRef.GetDisplayName()) + "}"
	int tries = 0
	While logging && tries < 40
		Utility.WaitMenuMode(0.1)
		tries += 1
	EndWhile
	logging = true
	If !JsonUtil.IsPathArray(MARRIAGES_FILE, ".marriages")
		JsonUtil.SetRawPathValue(MARRIAGES_FILE, ".marriages", "[]")
	EndIf
	int n = JsonUtil.PathCount(MARRIAGES_FILE, ".marriages")
	If n < 0
		n = 0
	EndIf
	If JsonUtil.SetRawPathValue(MARRIAGES_FILE, ".marriages[" + n + "]", raw)
		JsonUtil.Save(MARRIAGES_FILE)
	EndIf
	logging = false
EndFunction

; The Integration Hub's absolute command (MLW_CommandUntil on the NPC, set by the Hub's MLW_Command; the same test as
; its MLW_Channel.Commanded), read here without calling the Hub's scripts.
bool Function Commanded(Actor akNpc)
	Return StorageUtil.GetFloatValue(akNpc, "MLW_CommandUntil", 0.0) > Utility.GetCurrentGameTime() \
		&& JsonUtil.GetIntValue(FLAGS_FILE, akNpc.GetDisplayName() + "|ignore_commands", 0) != 1
EndFunction

; ---- Requests from the Integration Hub's server (requests.json -> request_results.json) ----

Event OnTalkStarted()
	If StorageUtil.GetIntValue(None, "MLW_TimingOn", 0) == 1  ; speed testing (off by default): one stage-time row
		MiscUtil.WriteToFile("Data/SKSE/Plugins/StorageUtilData/MantellaLivingWorld/timing_game.csv", StorageUtil.GetIntValue(None, "MLW_TimingTalk", 0) + "," + Utility.GetCurrentRealTime() + ",MRB_MARAS,OnTalkStarted_start,\n", true, false)
	EndIf
	HandleRequests()
	; once per talk, not per join: the Hub may have rated someone since the last talk (Load alone keeps the old copy);
	; the ratings are read by score events (OnScoreEvent)
	JsonUtil.Unload(PROFILES, false, false)
	JsonUtil.Load(PROFILES)
	If StorageUtil.GetIntValue(None, "MLW_TimingOn", 0) == 1  ; speed testing (off by default): one stage-time row
		MiscUtil.WriteToFile("Data/SKSE/Plugins/StorageUtilData/MantellaLivingWorld/timing_game.csv", StorageUtil.GetIntValue(None, "MLW_TimingTalk", 0) + "," + Utility.GetCurrentRealTime() + ",MRB_MARAS,OnTalkStarted_end,\n", true, false)
	EndIf
EndEvent

Event OnTalkEnded()
	HandleRequests()
EndEvent

Event OnMenuClose(string asMenuName)
	If asMenuName == "Loading Menu"
		HandleRequests()
	EndIf
EndEvent

; Each request id is handled once: asked here (not through Confirm, so the once-a-day limit never swallows it) and its
; result appended to request_results.json. Read at talk start, talk end and after loading screens; no polling.
Function HandleRequests()
	; One pass at a time. Real time starts at 0 each game start, so a value saved mid-pass never blocks a later session.
	float now = Utility.GetCurrentRealTime()
	If (handlingAt >= 0.0 && now >= handlingAt && now - handlingAt < 60.0) || !JsonUtil.JsonExists(REQUESTS_FILE)
		Return
	EndIf
	handlingAt = now
	JsonUtil.Unload(REQUESTS_FILE, false, false)  ; the server rewrites it: Load alone keeps the old copy
	JsonUtil.Load(REQUESTS_FILE)
	int count = JsonUtil.PathCount(REQUESTS_FILE, ".requests")
	int i = 0
	While i < count
		string row = ".requests[" + i + "]"
		bool numeric = JsonUtil.IsPathNumber(REQUESTS_FILE, row + ".id")
		string id = JsonUtil.GetPathStringValue(REQUESTS_FILE, row + ".id")
		If numeric
			id = JsonUtil.GetPathIntValue(REQUESTS_FILE, row + ".id") as string
		EndIf
		; ForOtherPlayer before RequestDone, which marks a found id done: another character's request stays open for them
		If id != "" && JsonUtil.GetPathStringValue(REQUESTS_FILE, row + ".kind") == "end_marriage" && !ForOtherPlayer(row) && !RequestDone(id)
			StorageUtil.StringListAdd(None, KEY_REQUESTS_DONE, id)  ; before the box: a later pass never asks twice
			string result = EndMarriage(JsonUtil.GetPathStringValue(REQUESTS_FILE, row + ".base"), \
				JsonUtil.GetPathStringValue(REQUESTS_FILE, row + ".name"), JsonUtil.GetPathStringValue(REQUESTS_FILE, row + ".why"))
			RecordResult(id, numeric, result)
		EndIf
		i += 1
	EndWhile
	JsonUtil.Unload(REQUESTS_FILE, false, false)  ; never written from here
	handlingAt = -1.0
EndFunction

; The row names another player character ("player", written by the Hub). Rows without one are for every save.
; Papyrus compares strings without case.
bool Function ForOtherPlayer(string asRow)
	If !JsonUtil.IsPathString(REQUESTS_FILE, asRow + ".player")
		Return false
	EndIf
	string name = MRB_Text.Trim(JsonUtil.GetPathStringValue(REQUESTS_FILE, asRow + ".player"))
	Return name != "" && name != MRB_Text.Trim(PlayerRef.GetDisplayName())
EndFunction

; Handled in this save, or a result for it is in the file (handled in another save, or before a reload).
bool Function RequestDone(string asId)
	If StorageUtil.StringListFind(None, KEY_REQUESTS_DONE, asId) >= 0
		Return true
	EndIf
	JsonUtil.Unload(RESULTS_FILE, false, false)
	JsonUtil.Load(RESULTS_FILE)
	int count = JsonUtil.PathCount(RESULTS_FILE, ".results")
	int i = 0
	While i < count
		string row = ".results[" + i + "]"
		string id = JsonUtil.GetPathStringValue(RESULTS_FILE, row + ".id")
		If JsonUtil.IsPathNumber(RESULTS_FILE, row + ".id")
			id = JsonUtil.GetPathIntValue(RESULTS_FILE, row + ".id") as string
		EndIf
		If id == asId
			MarkRequestDone(asId)  ; found once per save: later passes stop at the list above, not this file
			Return true
		EndIf
		i += 1
	EndWhile
	Return false
EndFunction

; Adds the id to this save's handled list, which keeps the newest MAX_RESULTS.
Function MarkRequestDone(string asId)
	If StorageUtil.StringListFind(None, KEY_REQUESTS_DONE, asId) < 0
		StorageUtil.StringListAdd(None, KEY_REQUESTS_DONE, asId)
	EndIf
	While StorageUtil.StringListCount(None, KEY_REQUESTS_DONE) > MAX_RESULTS
		StorageUtil.StringListRemoveAt(None, KEY_REQUESTS_DONE, 0)
	EndWhile
EndFunction

; Appends {id, result} to request_results.json; the id keeps its type (string or number) from the request.
Function RecordResult(string asId, bool abNumeric, string asResult)
	MarkRequestDone(asId)
	string id = MRB_Text.Quote(asId)
	If abNumeric
		id = asId
	EndIf
	JsonUtil.Unload(RESULTS_FILE, false, false)
	JsonUtil.Load(RESULTS_FILE)
	If !JsonUtil.IsPathArray(RESULTS_FILE, ".results")
		JsonUtil.SetRawPathValue(RESULTS_FILE, ".results", "[]")
	EndIf
	int n = JsonUtil.PathCount(RESULTS_FILE, ".results")
	If n < 0
		n = 0
	EndIf
	string row = "{\"id\":" + id + ",\"result\":\"" + asResult + "\"}"
	If n < MAX_RESULTS
		JsonUtil.SetRawPathValue(RESULTS_FILE, ".results[" + n + "]", row)
	Else
		; only the newest MAX_RESULTS are kept: written again as one array, the oldest left out
		string kept = "["
		int i = n - MAX_RESULTS + 1
		While i < n
			string at = ".results[" + i + "]"
			string oldId = MRB_Text.Quote(JsonUtil.GetPathStringValue(RESULTS_FILE, at + ".id"))
			If JsonUtil.IsPathNumber(RESULTS_FILE, at + ".id")
				oldId = JsonUtil.GetPathIntValue(RESULTS_FILE, at + ".id") as string
			EndIf
			kept += "{\"id\":" + oldId + ",\"result\":" + MRB_Text.Quote(JsonUtil.GetPathStringValue(RESULTS_FILE, at + ".result")) + "},"
			i += 1
		EndWhile
		JsonUtil.SetRawPathValue(RESULTS_FILE, ".results", kept + row + "]")
	EndIf
	JsonUtil.Save(RESULTS_FILE)
	JsonUtil.Unload(RESULTS_FILE, false, false)
EndFunction

; One box for an end_marriage request; on yes the same M.A.R.A.S divorce as the divorce action. "done", "refused"
; (the player said no) or "not_possible" (no M.A.R.A.S, not married to the player now, dead, or in a marriage crisis,
; which M.A.R.A.S settles through its own quest).
string Function EndMarriage(string asBase, string asName, string asWhy)
	If !MarasLoaded() || asBase == ""
		Return "not_possible"
	EndIf
	ProbeMaras()
	Actor npc = SpouseByBase(asBase)
	If !npc || npc.IsDead() || CrisisRunning(npc)
		Return "not_possible"
	EndIf
	string name = npc.GetDisplayName()
	If name == ""
		name = asName
	EndIf
	string text = "Divorce (M.A.R.A.S): end your marriage to " + name + "?"
	If asWhy != ""
		text += "\n\n" + asWhy
	EndIf
	If SkyMessage.Show(text, "Yes", "No") != "Yes"
		Return "refused"
	ElseIf !DivorceNow(npc)
		Return "not_possible"
	EndIf
	WriteGate(npc)
	If PlayerInTalk()
		AddMantellaEvent("The player ended their marriage to " + name + ".")
	EndIf
	Return "done"
EndFunction

; The player's spouse (M.A.R.A.S) whose base record has this 6-hex id (a full 8-hex id is cut to its last 6).
Actor Function SpouseByBase(string asBase)
	string id = asBase
	int len = StringUtil.GetLength(id)
	If len > 6
		id = StringUtil.Substring(id, len - 6)
	EndIf
	Actor[] spouses = MARAS.GetNPCsByStatus("married")
	int i = 0
	While spouses && i < spouses.Length
		If spouses[i] && BaseId(spouses[i]) == id
			Return spouses[i]
		EndIf
		i += 1
	EndWhile
	Return None
EndFunction

; "17 Last Seed", from the game's GameDay and GameMonth (0 is Morning Star).
string Function TodaysDate()
	string[] months = new string[12]
	months[0] = "Morning Star"
	months[1] = "Sun's Dawn"
	months[2] = "First Seed"
	months[3] = "Rain's Hand"
	months[4] = "Second Seed"
	months[5] = "Midyear"
	months[6] = "Sun's Height"
	months[7] = "Last Seed"
	months[8] = "Hearthfire"
	months[9] = "Frostfall"
	months[10] = "Sun's Dusk"
	months[11] = "Evening Star"
	GlobalVariable month = Game.GetFormFromFile(0x36, "Skyrim.esm") as GlobalVariable
	GlobalVariable day = Game.GetFormFromFile(0x37, "Skyrim.esm") as GlobalVariable
	Return (day.GetValue() as int) + " " + months[month.GetValue() as int]
EndFunction

; ---- Actions ----

Event OnAccept(Form akSpeaker)
	Accept(Target(akSpeaker as Actor, "accept"))
	Completed(ACTION_ACCEPT)
EndEvent

Event OnAcceptAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	Accept(Target(akSpeaker as Actor, "accept"))
	Completed(ACTION_ACCEPT)
EndEvent

Event OnBreak(Form akSpeaker)
	Break(Target(akSpeaker as Actor, "break"))
	Completed(ACTION_BREAK)
EndEvent

Event OnBreakAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	Break(Target(akSpeaker as Actor, "break"))
	Completed(ACTION_BREAK)
EndEvent

Event OnDivorce(Form akSpeaker)
	Divorce(Target(akSpeaker as Actor, "divorce"))
	Completed(ACTION_DIVORCE)
EndEvent

Event OnDivorceAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	Divorce(Target(akSpeaker as Actor, "divorce"))
	Completed(ACTION_DIVORCE)
EndEvent

Event OnCrisis(Form akSpeaker, Form akConversation, int aiArguments)
	ResolveCrisis(Target(akSpeaker as Actor, "crisis"), SKSE_HTTP.getString(aiArguments, "decision", "undecided"))
	Completed(ACTION_CRISIS)
EndEvent

; requires_response is false for this action: never send Completed here, a stray one cancels the next action's wait.
Event OnChangeAffection(Form akSpeaker, Form akConversation, int aiArguments)
	; Always the speaker's own score: the change rides on their line.
	ChangeAffection(akSpeaker as Actor, SKSE_HTTP.getString(aiArguments, "change", ""), \
		SKSE_HTTP.getString(aiArguments, "amount", ""))
EndEvent

Function ChangeAffection(Actor akNpc, string asChange, string asAmount)
	If !akNpc || akNpc == PlayerRef || !MarasLoaded() || !Tracked(akNpc) || CrisisRunning(akNpc)
		Return
	EndIf
	int delta = 1
	If asAmount == "a lot"
		delta = 3
	ElseIf asAmount != "a little"
		Return
	EndIf
	If asChange == "colder"
		delta = -delta
	ElseIf asChange != "warmer"
		Return
	EndIf
	LockScore()
	int applied = ApplyChange(akNpc, delta)
	scoring = false
	string name = akNpc.GetDisplayName()
	If applied == LIMIT_REACHED
		AddMantellaEvent(name + "'s affection for the player will not change any further today.")
		Return
	ElseIf applied == 0
		AddMantellaEvent(name + "'s affection for the player did not change.")
		Return
	EndIf
	string size = "a little"
	If applied >= 3 || applied <= -3
		size = "a lot"
	EndIf
	If applied > 0
		AddMantellaEvent(name + "'s affection for the player rose " + size + ".")
	Else
		AddMantellaEvent(name + "'s affection for the player fell " + size + ".")
	EndIf
EndFunction

; The score change shared by the action and score events, at once and saved. Today's total is held to -5..+5. Neither
; takes the score below 25, so they cannot start MARAS's crisis (below 25); a score already below that can rise but not
; fall. Returns the change made, 0 at the floor or 100, or LIMIT_REACHED when today has no room left that way.
int Function ApplyChange(Actor akNpc, int aiDelta)
	int today = Utility.GetCurrentGameTime() as int
	int used = 0
	If StorageUtil.GetIntValue(akNpc, KEY_AFFECTION_DAY, -1) == today
		used = StorageUtil.GetIntValue(akNpc, KEY_AFFECTION_USED)
	EndIf
	int delta = aiDelta
	If used + delta > 5
		delta = 5 - used
	ElseIf used + delta < -5
		delta = -5 - used
	EndIf
	If delta == 0
		Return LIMIT_REACHED
	EndIf
	int score = MARAS.GetPermanentAffection(akNpc)
	int goal = score + delta
	If delta < 0 && goal < 25
		goal = 25
		If score < 25
			goal = score
		EndIf
	ElseIf delta > 0 && goal > 100
		goal = 100
		If score > 100  ; M.A.R.A.S may leave a score above 100: it can fall, not rise, and never jumps to 100
			goal = score
		EndIf
	EndIf
	If goal == score
		Return 0
	EndIf
	SetScore(akNpc, goal)
	If MARAS.GetPermanentAffection(akNpc) != goal  ; the call failed (wrong M.A.R.A.S version found): nothing counted
		Return 0
	EndIf
	StorageUtil.SetIntValue(akNpc, KEY_AFFECTION_DAY, today)
	StorageUtil.SetIntValue(akNpc, KEY_AFFECTION_USED, used + goal - score)
	Return goal - score
EndFunction

; Events run side by side, and each call into M.A.R.A.S lets another one in on this script: two changes at once (a
; gift and the action in one reply) would both read the same total and score. Call before reading them, and set
; scoring to false right after; gives up waiting after about 4 seconds rather than hold anything up for good (a wait
; under 0.1 s is one frame at best).
Function LockScore()
	int tries = 0
	While scoring && tries < 40
		Utility.WaitMenuMode(0.1)
		tries += 1
	EndWhile
	scoring = true
EndFunction

; Points from other modules (World: deeds, care, gifts), silent. The weight is scaled by the NPC's rating of that kind
; in the Hub's profiles (1 x0.5, 2 x1, 3 x1.5, 2 if unrated) and rounded half away from zero, so a small weight can
; score 0; each kind changes the score at most once a game hour.
Event OnScoreEvent(Form akNpc, string asKind, float afWeight)
	ScoreFrom(akNpc as Actor, asKind, afWeight)
EndEvent

; The score event's work, shared with the touch scenes below.
Function ScoreFrom(Actor npc, string asKind, float afWeight)
	If !npc || npc == PlayerRef || afWeight == 0.0 || !MarasLoaded() || !Tracked(npc) || CrisisRunning(npc)
		Return
	EndIf
	If asKind != "deeds" && asKind != "care" && asKind != "gifts" && asKind != "physical"
		Return
	EndIf
	ProbeMaras()
	If asKind == "physical" && (maras2x || SKSE.GetPluginVersion("LoversLedger") >= 0)
		Return  ; M.A.R.A.S adds intimacy affection itself when a scene ends: 2.x always, 0.11.1 from Lover's Ledger threads
	EndIf
	int rating = JsonUtil.GetIntValue(PROFILES, ProfileId(npc) + "_" + asKind, 2)
	If rating < 1 || rating > 3
		rating = 2
	EndIf
	float points = afWeight * rating * 0.5
	int delta = Math.Ceiling(points - 0.5)
	If points > 0.0
		delta = Math.Floor(points + 0.5)  ; under 0.5 scores nothing: one coin handed over and back is not affection
	EndIf
	If delta == 0
		Return
	EndIf
	LockScore()
	float now = Utility.GetCurrentGameTime()
	If now < StorageUtil.GetFloatValue(npc, KEY_SCORE_AT + asKind, -1.0) + 1.0 / 24.0
		scoring = false
		ScoreLog(npc.GetDisplayName() + " " + asKind + " skipped: less than a game hour since the last one")
		Return
	EndIf
	int applied = ApplyChange(npc, delta)
	If applied != 0 && applied != LIMIT_REACHED
		StorageUtil.SetFloatValue(npc, KEY_SCORE_AT + asKind, now)
	EndIf
	scoring = false
	ScoreLog(npc.GetDisplayName() + " " + asKind + " weight=" + afWeight + " rating=" + rating + " delta=" + delta + " applied=" + applied)
EndFunction

; ---- Touch scenes (Awwww - Interactive Touch) ----

; Awwww sends this once when the player leaves a touch scene, with a "k=v;k=v" summary whose mood= is how the NPC felt
; at the end. A warm mood counts as care, an angry one against it, through the score path above (once a game hour per
; NPC, the daily limit, the floor at 25). With the Touch module installed this is left to it: it sends the same moods
; as care score events itself, and the hourly limit would drop one of the two anyway.
Event OnTouchSceneEnded(string asEventName, string asSummary, float afNum, Form akSender)
	If Game.GetModByName(TOUCH_ESP) != 255 || Game.GetLightModByName(TOUCH_ESP) != 65535
		Return
	EndIf
	Actor npc = TouchPartner(akSender)
	float weight = TouchMoodWeight(SummaryField(asSummary, "mood"))
	If !npc || weight == 0.0 || IsMinor(npc) || (weight < 0.0 && !MRB_Text.LossesOn())  ; angry ends lower it only with MRB_Losses on
		Return
	EndIf
	ScoreFrom(npc, "care", weight)
EndEvent

; Who the scene was with: the event's sender, else the actor in Awwww's scene alias (its quest 0x800, alias 0).
Actor Function TouchPartner(Form akSender)
	Actor sender = akSender as Actor
	If sender && sender != PlayerRef
		Return sender
	EndIf
	Quest awww = Game.GetFormFromFile(0x000800, "Awww.esp") as Quest
	If !awww
		Return None
	EndIf
	ReferenceAlias held = awww.GetAlias(0) as ReferenceAlias
	If !held || held.GetActorReference() == PlayerRef
		Return None
	EndIf
	Return held.GetActorReference()
EndFunction

; +1 for smiling, melting, blissful (and the milder amused, warming up, relaxed), -1 for annoyed, fuming, furious and
; had enough; 0 (nothing) for curious, pouting or a mood this list does not know.
float Function TouchMoodWeight(string asMood)
	string[] warm = new string[6]
	warm[0] = "smiling"
	warm[1] = "melting"
	warm[2] = "blissful"
	warm[3] = "amused"
	warm[4] = "warming up"
	warm[5] = "relaxed"
	string[] cold = new string[4]
	cold[0] = "annoyed"
	cold[1] = "fuming"
	cold[2] = "furious"
	cold[3] = "had enough"
	If warm.Find(asMood) >= 0
		Return 1.0
	ElseIf cold.Find(asMood) >= 0
		Return -1.0
	EndIf
	Return 0.0
EndFunction

; The value after "<key>=" in a "k=v;k=v" summary; "" when it is not there.
string Function SummaryField(string asSummary, string asKey)
	string text = ";" + asSummary + ";"
	string token = ";" + asKey + "="
	int at = StringUtil.Find(text, token)
	If at < 0
		Return ""
	EndIf
	int start = at + StringUtil.GetLength(token)
	Return StringUtil.Substring(text, start, StringUtil.Find(text, ";", start) - start)
EndFunction

; The last ten score events (MRB_ScoreLog), for troubleshooting, like MRB_Sent for event lines.
Function ScoreLog(string asText)
	StorageUtil.StringListAdd(None, "MRB_ScoreLog", asText)
	While StorageUtil.StringListCount(None, "MRB_ScoreLog") > 10
		StorageUtil.StringListRemoveAt(None, "MRB_ScoreLog", 0)
	EndWhile
EndFunction

; Mantella's action events carry the NPC who spoke last, and an action-only reply has no line of its own, so in a
; group talk that can be someone else. If the speaker cannot take this step, use the one NPC in the talk who can;
; with two or more who could, nothing is guessed. A spouse, fiance, ex or other NPC with a status, or a child, speaks
; for themselves and is never swapped (the step then changes nothing for them).
Actor Function Target(Actor akSpeaker, string asKind)
	If !MarasLoaded() || (akSpeaker && Fits(akSpeaker, asKind))
		Return akSpeaker
	ElseIf akSpeaker && (IsMinor(akSpeaker) || Tracked(akSpeaker))
		Return akSpeaker
	EndIf
	MantellaConversation talk = Game.GetFormFromFile(0x03D41A, "Mantella.esp") as MantellaConversation
	If !talk || !talk.IsRunning()
		Return akSpeaker
	EndIf
	Actor found = None
	int i = 0
	int count = talk.CountActorsInConversation()
	While i < count
		Actor member = talk.GetActorInConversationByIndex(i)
		If member && member != PlayerRef && member != akSpeaker && Fits(member, asKind)
			If found
				Return akSpeaker
			EndIf
			found = member
		EndIf
		i += 1
	EndWhile
	If found
		Return found
	EndIf
	Return akSpeaker
EndFunction

; A child, as the Integration Hub tells them apart: the child flag or a child race.
bool Function IsMinor(Actor akActor)
	If akActor.IsChild()
		Return true
	EndIf
	Race actorRace = akActor.GetRace()
	Return actorRace && StringUtil.Find(MiscUtil.GetRaceEditorID(actorRace), "Child") >= 0
EndFunction

bool Function Fits(Actor akNpc, string asKind)
	If asKind == "accept"
		Return CanAccept(akNpc)
	ElseIf asKind == "break"
		Return MARAS.IsNPCStatus(akNpc, "engaged")
	ElseIf asKind == "divorce"
		Return MARAS.IsNPCStatus(akNpc, "married") && !CrisisRunning(akNpc)
	EndIf
	Return InCrisis(akNpc)
EndFunction

; The model named the action but gave no decision: nothing to do, but Mantella still waits for the answer.
Event OnCrisisNoDecision(Form akSpeaker)
	Completed(ACTION_CRISIS)
EndEvent

Function ResolveCrisis(Actor npc, string decision)
	If !npc || !MarasLoaded() || (decision != "reconcile" && decision != "divorce")
		Return
	ElseIf !InCrisis(npc)
		NothingChanged(npc)
		Return
	EndIf
	string name = npc.GetDisplayName()
	string ask = "Marriage crisis (M.A.R.A.S): " + name + " wants to stay married. Reconcile?"
	If decision == "divorce"
		ask = "Divorce (M.A.R.A.S): " + name + " wants a divorce. Accept it?"
	EndIf
	; On M.A.R.A.S 2.x, stage 200 shows its own box when these settings are on: one box is enough.
	bool marasAsks = decision == "divorce" && maras2x && MRB_MarasCalls2x.AsksBeforeCrisisDivorce()
	If !marasAsks && !Confirm("crisis_" + decision, npc, ask)
		Return
	EndIf
	Quest crisis = Game.GetFormFromFile(0x11A, MARAS_ESP) as Quest
	If decision == "reconcile"
		crisis.SetStage(100)  ; MARAS: affection back to 50, quest done
		Done(npc, name + " and the player reconciled; the marriage goes on.")
	Else
		crisis.SetStage(200)  ; MARAS: divorced, affection 0
		If marasAsks
			Done(npc, name + " asked the player for a divorce.")  ; a No in MARAS's box reconciles them instead
		Else
			Done(npc, name + " divorced the player.")
		EndIf
	EndIf
EndFunction

Function Accept(Actor akNpc)
	If !akNpc || !MarasLoaded()
		Return
	ElseIf !CanAccept(akNpc)
		NothingChanged(akNpc)
		Return
	EndIf
	; M.A.R.A.S's own chance decides, once a game day per NPC: asking again the same day gets the same answer. With no
	; chance (2.x) the NPC already said yes in the talk, so there is nothing to roll.
	float chance = MarriageChance(akNpc)
	int today = Utility.GetCurrentGameTime() as int
	If chance != NO_CHANCE && StorageUtil.GetIntValue(akNpc, "MRB_ProposalDay", -1) != today
		StorageUtil.SetIntValue(akNpc, "MRB_ProposalDay", today)
		StorageUtil.SetIntValue(akNpc, "MRB_ProposalRoll", (chance >= 1.0 || Utility.RandomFloat() < chance) as int)
	EndIf
	If chance != NO_CHANCE && StorageUtil.GetIntValue(akNpc, "MRB_ProposalRoll") == 0
		AddMantellaEvent(akNpc.GetDisplayName() + " is not ready to say yes to a proposal today.")
		Return
	ElseIf !Confirm("accept", akNpc, "Engagement (M.A.R.A.S): " + akNpc.GetDisplayName() + " accepted your proposal. Get engaged?")
		Return
	EndIf
	Promote(akNpc, "engaged")
	If !MARAS.IsNPCStatus(akNpc, "engaged")  ; M.A.R.A.S refused the change
		NothingChanged(akNpc)
		Return
	EndIf
	Done(akNpc, akNpc.GetDisplayName() + " accepted the player's proposal; they are now engaged.")
EndFunction

Function Break(Actor akNpc)
	If !akNpc || !MarasLoaded()
		Return
	ElseIf !MARAS.IsNPCStatus(akNpc, "engaged")
		NothingChanged(akNpc)
		Return
	ElseIf !Confirm("break", akNpc, "Engagement (M.A.R.A.S): " + akNpc.GetDisplayName() + " wants to call off your engagement. Accept it?")
		Return
	EndIf
	Promote(akNpc, "jilted")
	If !MARAS.IsNPCStatus(akNpc, "jilted")
		NothingChanged(akNpc)
		Return
	EndIf
	Done(akNpc, akNpc.GetDisplayName() + " called off the engagement with the player.")
EndFunction

; A spouse in a marriage crisis (any stage) settles it through the crisis action instead.
Function Divorce(Actor akNpc)
	If !akNpc || !MarasLoaded()
		Return
	ElseIf !MARAS.IsNPCStatus(akNpc, "married") || CrisisRunning(akNpc)
		NothingChanged(akNpc)
		Return
	ElseIf !Confirm("divorce", akNpc, "Divorce (M.A.R.A.S): " + akNpc.GetDisplayName() + " wants a divorce. Accept it?")
		Return
	ElseIf !DivorceNow(akNpc)
		NothingChanged(akNpc)
		Return
	EndIf
	Done(akNpc, akNpc.GetDisplayName() + " divorced the player.")
EndFunction

; The M.A.R.A.S divorce shared by the divorce action and the Hub's end_marriage request. False when M.A.R.A.S refused.
bool Function DivorceNow(Actor akNpc)
	Promote(akNpc, "divorced")
	Return MARAS.IsNPCStatus(akNpc, "divorced")
EndFunction

; The NPC may already have said it aloud; the talk should know it did not happen.
Function NothingChanged(Actor akNpc)
	AddMantellaEvent("Nothing has changed between " + akNpc.GetDisplayName() + " and the player.")
EndFunction

; Yes/No box, at most once a game day per NPC and kind, like MARAS's own actions.
bool Function Confirm(string asKind, Actor akNpc, string asText)
	string asked = "MRB_MARAS_Asked_" + asKind
	If Utility.GetCurrentGameTime() < StorageUtil.GetFloatValue(akNpc, asked, -1.0) + 1.0
		; the NPC may already have said it aloud; the talk should know it did not happen yet
		AddMantellaEvent("Nothing has changed between " + akNpc.GetDisplayName() + " and the player yet; such a decision can wait until tomorrow.")
		Return false
	EndIf
	StorageUtil.SetFloatValue(akNpc, asked, Utility.GetCurrentGameTime())
	bool yes = SkyMessage.Show(asText, "Yes", "No") == "Yes"
	If !yes
		AddMantellaEvent("The player said no: nothing has changed between " + akNpc.GetDisplayName() + " and the player.")
	EndIf
	Return yes
EndFunction

; The action files set requires_response: Mantella waits (up to 5 s of unpaused time) for this before the NPC
; speaks, so the reply knows what happened. Sent on every path, also when nothing was done.
Function Completed(string asAction)
	int handle = ModEvent.Create("Mantella_ActionResponseCompleted")
	If handle
		ModEvent.PushString(handle, asAction)
		ModEvent.Send(handle)
	EndIf
EndFunction

Function Done(Actor akNpc, string asLine)
	WriteGate(akNpc)
	AddMantellaEvent(asLine)
EndFunction

; The base record's FormID as its last 6 hex digits, like the Integration Hub's file channel.
string Function BaseId(Actor akNpc)
	Return Hex6(akNpc.GetActorBase().GetFormID(), "0123456789ABCDEF")
EndFunction

; The same id in lowercase, as the Hub writes the profile keys.
string Function ProfileId(Actor akNpc)
	Return Hex6(akNpc.GetActorBase().GetFormID(), "0123456789abcdef")
EndFunction

string Function Hex6(int aiValue, string asDigits)
	int v = aiValue
	string out = ""
	int i = 0
	While i < 6
		out = StringUtil.GetNthChar(asDigits, Math.LogicalAnd(v, 15)) + out
		v = Math.RightShift(v, 4)
		i += 1
	EndWhile
	Return out
EndFunction

Function AddMantellaEvent(string asText)
	int handle = ModEvent.Create("MantellaAddEvent")
	If handle
		ModEvent.PushString(handle, asText)
		ModEvent.Send(handle)
	EndIf
EndFunction
