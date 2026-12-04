Scriptname MAE_Positions extends Quest
{Favourite positions per NPC and the "Change position" Mantella action. Favourites come from a one-time rating
from her personality (Mantella action) plus what she does with the player: every new position in a scene with
the player scores 1, a climax in it scores 3. Her top positions are told to Mantella when she joins a
conversation and make flows with them likelier. On its own quest: SKSE keeps one mod event registration per object.}

Actor Property PlayerRef Auto
MAE_Flows Property Flows Auto

string Property CATALOGUE = "MantellaAdultExpansion/flows.json" AutoReadOnly
string Property ACTION_RATE = "mantella_mae_rate_positions" AutoReadOnly
string Property ACTION_CHANGE = "mantella_mae_change_position" AutoReadOnly
string Property ACTION_PACE = "mantella_mae_scene_pace" AutoReadOnly
; ScenePace: one speed step at most every PACE_GAP real seconds (only while the MCM's "Partner sets the pace" is on);
; her excitement moves EXCITEMENT_STEP at most every EXCITEMENT_GAP seconds and is never pushed past EXCITEMENT_CEILING
; (her words bring her closer, OStim's own climax does the rest).
float Property PACE_GAP = 15.0 AutoReadOnly
float Property EXCITEMENT_GAP = 20.0 AutoReadOnly
float Property EXCITEMENT_STEP = 10.0 AutoReadOnly
float Property EXCITEMENT_CEILING = 95.0 AutoReadOnly
string Property PLUGIN = "Mantella Living World - OStim Expansion.esp" AutoReadOnly
string Property KEY_SCORE = "MAE_PoseScore_" AutoReadOnly
string Property KEY_RATED = "MAE_PosesRated" AutoReadOnly
int Property SCORE_SCENE = 1 AutoReadOnly
int Property SCORE_CLIMAX = 3 AutoReadOnly
int Property SCORE_RATED = 5 AutoReadOnly
int Property TOP = 3 AutoReadOnly
string Property KEY_RATE_TRIES = "MAE_PosesRateTries" AutoReadOnly
int Property RATE_TRIES = 3 AutoReadOnly  ; ratings with no known position name before she is no longer asked
; The NPC file's favourites fact for the Integration Hub's character sheet (fact_mae_ is this module's prefix there).
string Property FACT_FAVOURITES = "fact_mae_favourites" AutoReadOnly

int lastPose = -1
; The scene last told that its positions are picked in OStim's own menu (once per scene).
int toldMenuThread = -1
; Real time of the last pace step and excitement change from ScenePace.
float lastPaceAt = -1000.0
float lastExcitementAt = -1000.0

Event OnInit()
	Register()
EndEvent

Function Register()
	RegisterForModEvent("ostim_thread_start", "OnThreadStart")
	RegisterForModEvent("ostim_thread_scenechanged", "OnSceneChanged")
	RegisterForModEvent("ostim_actor_orgasm", "OnOrgasm")
	RegisterForModEvent("ostim_thread_end", "OnThreadEnd")
	RegisterForModEvent("MantellaConversation_NPC_Added", "OnNpcAdded")
	RegisterForModEvent("MantellaConversation_Advanced_Action_" + ACTION_RATE, "OnRateAdvanced")
	RegisterForModEvent("MantellaConversation_Advanced_Action_" + ACTION_CHANGE, "OnChangeAdvanced")
	RegisterForModEvent("MantellaConversation_Advanced_Action_" + ACTION_PACE, "OnPaceAdvanced")
EndFunction

; ---------------------------------------------------------------------------
; Learning from scenes
; ---------------------------------------------------------------------------

Event OnSceneChanged(string asEventName, string asSceneID, float afThreadID, Form akSender)
	Actor partner = Flows.PartnerOf(afThreadID as int)
	If !partner
		Return
	EndIf
	int pose = PoseOf(asSceneID)
	If pose >= 0 && pose != lastPose
		lastPose = pose
		StorageUtil.AdjustIntValue(partner, KEY_SCORE + pose, SCORE_SCENE)
	EndIf
EndEvent

Event OnOrgasm(string asEventName, string asSceneID, float afThreadID, Form akSender)
	Actor climaxed = akSender as Actor
	If !climaxed || climaxed == PlayerRef || Flows.PartnerOf(afThreadID as int) != climaxed
		Return
	EndIf
	int pose = PoseOf(OThread.GetScene(afThreadID as int))
	If pose >= 0
		StorageUtil.AdjustIntValue(climaxed, KEY_SCORE + pose, SCORE_CLIMAX)
	EndIf
EndEvent

Event OnThreadEnd(string asEventName, string asArg, float afThreadID, Form akSender)
	lastPose = -1
EndEvent

; Pose index (into the catalogue's "poses") of a scene, or -1.
int Function PoseOf(string asSceneID)
	If asSceneID == ""
		Return -1
	EndIf
	int i = JsonUtil.StringListFind(CATALOGUE, "sceneId", asSceneID)
	If i < 0
		Return -1
	EndIf
	Return JsonUtil.IntListGet(CATALOGUE, "scenePose", i)
EndFunction

; ---------------------------------------------------------------------------
; Favourites
; ---------------------------------------------------------------------------

; Up to TOP favourite position names, best first; empty when nothing is known yet.
string[] Function Favourites(Actor akActor)
	string[] result = new string[3]
	int count = JsonUtil.StringListCount(CATALOGUE, "poses")
	int[] picked = new int[3]
	int n = 0
	While n < TOP
		int best = -1
		int bestScore = 0
		int i = 0
		While i < count
			int score = StorageUtil.GetIntValue(akActor, KEY_SCORE + i, 0)
			If score > bestScore && (n < 1 || picked[0] != i) && (n < 2 || picked[1] != i)
				best = i
				bestScore = score
			EndIf
			i += 1
		EndWhile
		If best < 0
			Return result
		EndIf
		picked[n] = best
		result[n] = JsonUtil.StringListGet(CATALOGUE, "poses", best)
		n += 1
	EndWhile
	Return result
EndFunction

string Function FavouritesLine(Actor akActor)
	string[] fav = Favourites(akActor)
	int count = fav.Find("")
	If count < 0
		count = fav.Length
	EndIf
	If count == 0
		Return ""
	EndIf
	string list = ""
	int i = 0
	While i < count
		list = MAE_Text.ListAdd(list, fav[i], i == count - 1 && count > 1)
		i += 1
	EndWhile
	Return akActor.GetDisplayName() + "'s favourite sex positions: " + list + "."
EndFunction

; The NPC file's fact: "<day>|-1|2|Favourite positions with <player>: <name>, <name>."; "" with none, for a child
; or the player.
string Function FavouritesFact(Actor akNpc)
	If !akNpc || akNpc == PlayerRef || MAE_Text.IsChildActor(akNpc)
		Return ""
	EndIf
	string[] fav = Favourites(akNpc)
	string list = fav[0]
	If list == ""
		Return ""
	EndIf
	int i = 1
	While i < fav.Length && fav[i] != ""
		list += ", " + fav[i]
		i += 1
	EndWhile
	Return (Utility.GetCurrentGameTime() as int) + "|-1|2|Favourite positions with " + PlayerRef.GetDisplayName() + ": " + list + "."
EndFunction

; Sets or clears the fact in the NPC's file (the caller holds the file and saves it). True when the file changed.
bool Function WriteFavourites(Actor akNpc, string asPath)
	string fact = FavouritesFact(akNpc)
	string old = JsonUtil.GetStringValue(asPath, FACT_FAVOURITES, "")
	If SameFact(old, fact) && !FromLaterDay(old)
		Return false
	ElseIf fact == ""
		JsonUtil.UnsetStringValue(asPath, FACT_FAVOURITES)
	Else
		JsonUtil.SetStringValue(asPath, FACT_FAVOURITES, fact)
	EndIf
	Return true
EndFunction

; Two facts the same but for the day in front: a new day alone does not rewrite the file.
bool Function SameFact(string asOld, string asNew)
	If asOld == "" || asNew == ""
		Return asOld == asNew
	EndIf
	Return StringUtil.Substring(asOld, StringUtil.Find(asOld, "|")) == StringUtil.Substring(asNew, StringUtil.Find(asNew, "|"))
EndFunction

; The fact's day is after today: a later save wrote it (the file is shared by every save).
bool Function FromLaterDay(string asFact)
	Return asFact != "" && (StringUtil.Substring(asFact, 0, StringUtil.Find(asFact, "|")) as int) > (Utility.GetCurrentGameTime() as int)
EndFunction

Event OnNpcAdded(Form akActor)
	If StorageUtil.GetIntValue(None, "MLW_TimingOn", 0) == 1  ; speed testing (off by default): one stage-time row
		MiscUtil.WriteToFile("Data/SKSE/Plugins/StorageUtilData/MantellaLivingWorld/timing_game.csv", StorageUtil.GetIntValue(None, "MLW_TimingTalk", 0) + "," + Utility.GetCurrentRealTime() + ",MAE_Positions,OnNpcAdded_start,\n", true, false)
	EndIf
	Register()  ; saves made before an event here existed never ran OnInit again; ScenePace needs no built flows
	Actor npc = akActor as Actor
	If !npc || npc == PlayerRef || !Flows.Built() || MAE_Text.IsChildActor(npc)
		Return
	EndIf
	If MAE_Text.MinorInTalk() || !MAE_Text.PlayerInTalk()
		Return
	EndIf
	string line = FavouritesLine(npc)
	If line == "" && npc == Flows.ScenePartner()
		line = UnratedLine(npc)
	EndIf
	If line != ""
		AddMantellaEvent(line)
	EndIf
	If StorageUtil.GetIntValue(None, "MLW_TimingOn", 0) == 1  ; speed testing (off by default): one stage-time row
		MiscUtil.WriteToFile("Data/SKSE/Plugins/StorageUtilData/MantellaLivingWorld/timing_game.csv", StorageUtil.GetIntValue(None, "MLW_TimingTalk", 0) + "," + Utility.GetCurrentRealTime() + ",MAE_Positions,OnNpcAdded_end,\n", true, false)
	EndIf
EndEvent

; A scene with the player started while she was already talking: ask for the rating now. Not talking: OnNpcAdded
; asks when she joins, since Mantella queues events for whoever talks next.
Event OnThreadStart(string asEventName, string asArg, float afThreadID, Form akSender)
	Actor npc = Flows.PartnerOf(afThreadID as int)
	If npc && Flows.Built() && InConversation(npc) && FavouritesLine(npc) == "" && !MAE_Text.MinorInTalk()
		string line = UnratedLine(npc)
		If line != ""
			AddMantellaEvent(line)
		EndIf
	EndIf
EndEvent

bool Function InConversation(Actor akActor)
	Faction participants = Game.GetFormFromFile(0x06FE24, "Mantella.esp") as Faction
	Return participants && akActor.IsInFaction(participants)
EndFunction

; The rating request, only for her partner in a scene: everyone else would rate positions on a first hello.
string Function UnratedLine(Actor akActor)
	If StorageUtil.GetIntValue(akActor, KEY_RATED, 0) != 0
		Return ""
	EndIf
	Return akActor.GetDisplayName() + "'s favourite sex positions have not been rated yet. Give them only in the RateFavoritePositions action: never say, hint at or list them, or mention this note; the spoken reply goes on with the scene as usual."
EndFunction

; Mantella's one-time rating from her personality: up to three position names, comma separated.
Event OnRateAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	Actor npc = akSpeaker as Actor
	If !npc || npc == PlayerRef || StorageUtil.GetIntValue(npc, KEY_RATED, 0) == 1 || MAE_Text.IsChildActor(npc)
		Return
	EndIf
	string[] names = PapyrusUtil.StringSplit(SKSE_HTTP.getString(aiArguments, "positions", ""), ",")
	int matched = 0
	int i = 0
	While i < names.Length && i < TOP
		int pose = JsonUtil.StringListFind(CATALOGUE, "poses", Trim(names[i]))
		If pose >= 0
			StorageUtil.AdjustIntValue(npc, KEY_SCORE + pose, SCORE_RATED)
			matched += 1
		EndIf
		i += 1
	EndWhile
	; no name in the catalogue: asked again next scene, at most RATE_TRIES times (never left with no favourites for good)
	If matched > 0 || StorageUtil.AdjustIntValue(npc, KEY_RATE_TRIES, 1) >= RATE_TRIES
		StorageUtil.SetIntValue(npc, KEY_RATED, 1)
		StorageUtil.UnsetIntValue(npc, KEY_RATE_TRIES)
	EndIf
	If matched > 0  ; new favourites: onto the character sheet now (Refresh writes the NPC file under its lock)
		MAE_Affection affection = Game.GetFormFromFile(0x000826, PLUGIN) as MAE_Affection
		If affection
			affection.Refresh(npc)
		EndIf
	EndIf
EndEvent

; ---------------------------------------------------------------------------
; Change position
; ---------------------------------------------------------------------------

; She agreed to a different position: the flow script plays a matching set.
Event OnChangeAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	string pose = Trim(SKSE_HTTP.getString(aiArguments, "position", ""))
	If pose == ""
		Return
	EndIf
	int threadID = OActor.GetThreadID(PlayerRef)
	If threadID < 0
		AddMantellaEvent("There is no scene going on right now, so nothing changes.")
		Return
	EndIf
	; Flows play only for a two-person scene with an opposite-sex partner: the rest is OStim's own menu.
	Actor partner = Flows.PartnerOf(threadID)
	If !partner
		If toldMenuThread != threadID
			toldMenuThread = threadID
			AddMantellaEvent("Positions for this pair are picked in OStim's own menu, so they carry on as they were.")
		EndIf
		Return
	ElseIf (akSpeaker as Actor) != partner
		; only the player's partner in the scene changes it, never someone else in the talk
		Return
	EndIf
	If !Flows.PlayPose(pose)
		AddMantellaEvent("There is no way to do " + pose + " here right now, so they carry on as they were.")
		If Flows.MAE_NotifyScene.GetValueInt() == 1
			Debug.Notification("No " + pose + " animation fits here")
		EndIf
	EndIf
EndEvent

; ---------------------------------------------------------------------------
; Scene pace and her excitement (ScenePace)
; ---------------------------------------------------------------------------

; Only the player's partner in a scene with the player (not an affection scene, no child in it or in the talk), and
; never while anyone in it climaxes (MAE_Text.ClimaxBusy, the guard every stop and warp uses). The pace line
; (MAE_Live.OnSpeedChanged) and the excitement bands then tell Mantella what changed.
Event OnPaceAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	Actor npc = akSpeaker as Actor
	int threadID = OActor.GetThreadID(PlayerRef)
	If !npc || npc == PlayerRef || threadID < 0 || OActor.GetThreadID(npc) != threadID || MAE_Text.IsAffectionThread(threadID) \
			|| MAE_Text.ChildInThread(threadID) || MAE_Text.MinorInTalk()
		PaceLog("REFUSED|not the player's partner in a scene")
		Return
	ElseIf MAE_Text.ClimaxBusy(threadID)
		PaceLog("HELD|climax")
		Return
	EndIf
	ChangePace(threadID, Trim(SKSE_HTTP.getString(aiArguments, "pace", "")))
	MoveExcitement(npc, Trim(SKSE_HTTP.getString(aiArguments, "excitement", "")))
EndEvent

; One step slower or faster, within the scene's speeds.
Function ChangePace(int aiThread, string asPace)
	int stepBy = PaceStep(asPace)
	If stepBy == 0 || !PartnerSetsPace() || MAE_Text.RealSecondsSince(lastPaceAt) < PACE_GAP
		Return
	EndIf
	int wanted = OThread.GetSpeed(aiThread) + stepBy
	If wanted < 0 || wanted > OMetadata.GetMaxSpeed(OThread.GetScene(aiThread))
		PaceLog("PACE|already at the limit|" + asPace)
		Return
	EndIf
	lastPaceAt = Utility.GetCurrentRealTime()
	OThread.SetSpeed(aiThread, wanted)
	PaceLog("PACE|" + asPace + "|speed " + wanted)
EndFunction

int Function PaceStep(string asPace)
	If asPace == "slower"
		Return -1
	ElseIf asPace == "faster"
		Return 1
	EndIf
	Return 0
EndFunction

; The MCM toggle; on when the setting can't be read.
bool Function PartnerSetsPace()
	GlobalVariable setting = Game.GetFormFromFile(0x000813, PLUGIN) as GlobalVariable
	Return !setting || setting.GetValueInt() == 1
EndFunction

; Only her own excitement, never the player's.
Function MoveExcitement(Actor akNpc, string asExcitement)
	float change = 0.0
	If asExcitement == "up"
		change = EXCITEMENT_STEP
	ElseIf asExcitement == "down"
		change = -EXCITEMENT_STEP
	EndIf
	If change == 0.0 || MAE_Text.RealSecondsSince(lastExcitementAt) < EXCITEMENT_GAP
		Return
	EndIf
	float current = OActor.GetExcitement(akNpc)
	If change > 0.0 && current + change > EXCITEMENT_CEILING
		change = EXCITEMENT_CEILING - current
		If change <= 0.0
			Return
		EndIf
	EndIf
	lastExcitementAt = Utility.GetCurrentRealTime()
	OActor.ModifyExcitement(akNpc, change)
	PaceLog("EXCITEMENT|" + akNpc.GetDisplayName() + "|" + current + " by " + change)
EndFunction

Function PaceLog(string asLine)
	If Flows.MAE_TestMode.GetValueInt() == 1
		MAE_Text.TestLog(asLine)
	EndIf
	MLW_Hub hub = Game.GetFormFromFile(0x000820, "Mantella Living World - Integration Hub.esp") as MLW_Hub
	If hub
		hub.Log("ostim", "scene pace: " + asLine)
	EndIf
EndFunction

; ---------------------------------------------------------------------------

string Function Trim(string asText)
	int start = 0
	int stop = StringUtil.GetLength(asText)
	While start < stop && StringUtil.GetNthChar(asText, start) == " "
		start += 1
	EndWhile
	While stop > start && StringUtil.GetNthChar(asText, stop - 1) == " "
		stop -= 1
	EndWhile
	Return StringUtil.Substring(asText, start, stop - start)
EndFunction

Function AddMantellaEvent(string asLine)
	If Flows.MAE_TestMode.GetValueInt() == 1
		MAE_Text.TestLog("EVENT|" + asLine)
		Return
	EndIf
	int handle = ModEvent.Create("MantellaAddEvent")
	If handle
		ModEvent.PushString(handle, asLine)
		ModEvent.Send(handle)
	EndIf
EndFunction

; Testing: favourites as text.
string Function TestFavourites(Actor akActor)
	Return FavouritesLine(akActor) + " rated=" + StorageUtil.GetIntValue(akActor, KEY_RATED, 0)
EndFunction
