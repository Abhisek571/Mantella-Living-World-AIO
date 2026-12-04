Scriptname MLWT_Consent extends Quest
{Mantella Living World - Touch: who lets the player touch them, decided by rules in the game (never by the model),
through Awwww - Interactive Touch 2.2.1's API (Awww.Refuse / Allow / Interrupt and its Awww_SceneStarted and
Awww_TouchStarted events). Without Awwww 2.2.1 nothing here happens.

The rules are set with Awww.Refuse before the player tries: when the player aims at someone close by, and again when a
touch scene starts (Awwww forgets refusals when a save is loaded, so they are set again each time). Each refusal lasts
REFUSAL_SECONDS and is set anew at the next aim, so a rule that stops applying never sticks.
- Children: only head pats, hugs and boops, always (no switch).
- Busy (touch_busy): fighting, bleeding out, in a scene, working at a forge, anvil, tanning rack and the like, or
  a guard on duty: the whole scene is refused, and a scene that starts anyway ends at once.
- Consent (touch_consent): each touch needs a relation tier (stranger, friend, close, partner) from Awwww's rel= and
  lover=, the game, and the Relationships module's npc file field "maras" when it is there (a marriage in crisis
  counts as a friend).
- Privacy (touch_privacy): kisses, the lap, the thigh and feet up need nobody watching, unless the NPC is the player's
  partner; a shy NPC always wants privacy, a bold one never (trait from the Confidence actor value, else the form id).
- Escalation (touch_escalation): the same touch again and again in one scene annoys (told at once to a talk the NPC
  is in) and then ends the scene, with a short no-touch window.
- Retry (touch_retry): starting again soon after a no (an ended scene, "stop", the NPC pulling away) annoys sooner and
  ends sooner; with touch_upset it also costs care (Relationships).
- Preferences (touch_preferences): touches that ended warm or angry are counted per NPC; one disliked often enough is
  refused ("Not the cheek again."), one liked often enough is borne longer. The counts fade a step a week.
- StopTouch: a Mantella action the NPC may use while an Awwww scene with them runs (npc file field "awww" = 1, the
  Hub's "awww=1" gate); it ends the scene and starts the no-touch window.
Switches: StorageUtilData/MantellaLivingWorld/touch_settings.json (1 on, 0 off; missing = on), set by the Integration
Hub's Annoyances groups (scenes, favour). The event line about the scene is told by MLWT_Touch, which asks SceneOver
for the note this script adds to it.}

Actor Property PlayerRef Auto

string Property HUB_PLUGIN = "Mantella Living World - Integration Hub.esp" AutoReadOnly
string Property SETTINGS = "MantellaLivingWorld/touch_settings.json" AutoReadOnly
string Property NPC_DIR = "MantellaLivingWorld/npc/" AutoReadOnly
string Property ACTION_STOP = "mantella_mlwt_stop_touch" AutoReadOnly
; Rule refusals last this long (real seconds) and are set again at the next aim or scene start.
float Property REFUSAL_SECONDS = 90.0 AutoReadOnly
; The no-touch window after a scene was ended (too many of one touch, or the NPC said stop).
float Property NO_TOUCH_SECONDS = 120.0 AutoReadOnly
; A new scene this soon after a no (game time in real seconds) counts as trying again.
float Property RETRY_SECONDS = 600.0 AutoReadOnly
; Aiming: only someone this close (Awwww reaches about 2-3 m), and the same NPC at most this often.
float Property AIM_RANGE = 600.0 AutoReadOnly
float Property AIM_EVERY = 10.0 AutoReadOnly
; Onlookers this close who can see the player or the NPC break privacy (about 20 m).
float Property PRIVACY_RANGE = 1400.0 AutoReadOnly
; Learned preferences: a touch's score moves one step per warm (+) or angry (-) scene, within PREF_LIMIT.
int Property PREF_LIMIT = 5 AutoReadOnly
int Property PREF_DISLIKED = -3 AutoReadOnly
int Property PREF_LIKED = 3 AutoReadOnly
float Property PREF_FADE_DAYS = 7.0 AutoReadOnly
; The NPC file's preference fact for the Integration Hub's character sheet (fact_mlwt_ is this module's prefix there),
; naming at most PREFS_SHOWN liked and PREFS_SHOWN disliked touches.
string Property FACT_PREFS = "fact_mlwt_prefs" AutoReadOnly
string Property KEY_PREFS_FACT = "MLWT_PrefsFact" AutoReadOnly  ; on the NPC: the fact as this save wrote it
int Property PREFS_SHOWN = 4 AutoReadOnly
; Relation tiers.
int Property TIER_STRANGER = 0 AutoReadOnly
int Property TIER_FRIEND = 1 AutoReadOnly
int Property TIER_CLOSE = 2 AutoReadOnly
int Property TIER_PARTNER = 3 AutoReadOnly
; Traits.
int Property TRAIT_SHY = 0 AutoReadOnly
int Property TRAIT_NORMAL = 1 AutoReadOnly
int Property TRAIT_BOLD = 2 AutoReadOnly
; Awwww's SKSE plugin version that brought Refuse, Allow and Interrupt (2.2.1, as SKSE.GetPluginVersion gives it).
int Property AWWW_WITH_RULES = 0x02020010 AutoReadOnly
; The touches Awwww's end summary has no count for: told from this script's own list (UncountedTouches).
string Property UNCOUNTED = "caress,ears,hug,sit,feetup,thigh" AutoReadOnly

; Per NPC (StorageUtil): the keys this script refused last, the end of the no-touch window, the last no, the retry
; flag and the note for the scene line, the touches of the scene running, Awwww's last rel= and lover=, the trait.
string Property KEY_REFUSED = "MLWT_RefusedKeys" AutoReadOnly
string Property KEY_NO_TOUCH_UNTIL = "MLWT_NoTouchUntil" AutoReadOnly
string Property KEY_NO_AT = "MLWT_NoAt" AutoReadOnly
string Property KEY_RETRY = "MLWT_Retry" AutoReadOnly
string Property KEY_END_NOTE = "MLWT_EndNote" AutoReadOnly
string Property KEY_SCENE_TOUCHES = "MLWT_SceneTouches" AutoReadOnly
string Property KEY_REL = "MLWT_AwwwRel" AutoReadOnly
string Property KEY_LOVER = "MLWT_AwwwLover" AutoReadOnly
string Property KEY_TRAIT = "MLWT_Trait" AutoReadOnly
string Property KEY_AIMED_AT = "MLWT_AimedAt" AutoReadOnly
string Property KEY_PREF = "MLWT_Pref_" AutoReadOnly
string Property KEY_PREF_AT = "MLWT_PrefAt_" AutoReadOnly
; On None: every NPC this script refused something (cleared after a load, when Awwww forgot them), and the NPC whose
; npc file says "awww" = 1.
string Property LIST_REFUSING = "MLWT_Refusing" AutoReadOnly
string Property KEY_MARKED = "MLWT_AwwwMarked" AutoReadOnly

; Awwww's touch keys and, per key: the tier it needs, whether it is intimate (privacy), allowed on a child, the scene
; count that annoys and the one that ends it (0 = never), the body part (refusal note), what the player did, its noun
; and its plural (lines).
string[] touchKeys
int[] keyTier
bool[] keyIntimate
bool[] keyChildOk
int[] keyAnnoyAt
int[] keyEndAt
string[] keyPart
string[] keyDone
string[] keyNoun
string[] keyPlural
; Awwww's rel= words and their tier.
string[] relNames
int[] relTiers
; Furniture keywords (Skyrim.esm) that mean work: forge, anvil, smelter, tanning rack, wood block, mines, mills...
int[] workKeywordIds

MLWT_Touch Function Touch()
	Return (Self as Quest) as MLWT_Touch
EndFunction

Event OnInit()
	Register()
EndEvent

; On every game load too (MLWT_PlayerAlias): Awwww forgot every refusal, so this script's record of them goes as well.
Function Register()
	RegisterForModEvent("Awww_SceneStarted", "OnAwwwSceneStarted")
	RegisterForModEvent("Awww_TouchStarted", "OnAwwwTouchStarted")
	RegisterForModEvent("MantellaConversation_Advanced_Action_" + ACTION_STOP, "OnStopAdvanced")
	RegisterForModEvent("MantellaConversation_Action_" + ACTION_STOP, "OnStopLegacy")
	RegisterForModEvent("MantellaConversation_NPC_Added", "OnNpcAdded")
	RegisterForCrosshairRef()
	BuildTables()
	ForgetRefusals()
	Actor marked = StorageUtil.GetFormValue(None, KEY_MARKED) as Actor
	If marked
		MarkInScene(marked, false)  ; a scene never survives a load
	EndIf
EndFunction

Function EnsureTables()
	If !touchKeys || !relNames || !workKeywordIds
		BuildTables()
	EndIf
EndFunction

Function BuildTables()
	BuildTouches()
	BuildRelations()
	BuildWork()
EndFunction

Function BuildTouches()
	touchKeys = new string[16]
	keyTier = new int[16]
	keyIntimate = new bool[16]
	keyChildOk = new bool[16]
	keyAnnoyAt = new int[16]
	keyEndAt = new int[16]
	keyPart = new string[16]
	keyDone = new string[16]
	keyNoun = new string[16]
	keyPlural = new string[16]
	;        i  key       tier intimate child annoy end part        done                   noun            plural
	SetTouch(0, "pat", 0, false, true, 20, 40, "head", "patted @'s head", "pat", "head pats")
	SetTouch(1, "kiss", 3, true, false, 0, 0, "lips", "kissed @", "kiss", "kisses")
	SetTouch(2, "french", 3, true, false, 0, 0, "lips", "French-kissed @", "French kiss", "French kisses")
	SetTouch(3, "peck", 3, true, false, 0, 0, "lips", "pecked @ on the lips", "peck", "pecks")
	SetTouch(4, "chin", 3, false, false, 8, 16, "chin", "held @'s chin", "chin touch", "chin touches")
	SetTouch(5, "caress", 1, false, false, 12, 24, "cheek", "caressed @'s cheek", "caress", "cheek caresses")
	SetTouch(6, "poke", 0, false, false, 5, 10, "cheek", "poked @'s cheek", "poke", "cheek pokes")
	SetTouch(7, "pinch", 1, false, false, 3, 6, "cheek", "pinched @'s cheek", "pinch", "cheek pinches")
	SetTouch(8, "flick", 1, false, false, 3, 6, "forehead", "flicked @'s forehead", "flick", "forehead flicks")
	SetTouch(9, "boop", 0, false, true, 5, 10, "nose", "booped @'s nose", "boop", "nose boops")
	SetTouch(10, "ears", 0, false, false, 10, 20, "ears", "scratched @'s ears", "ear scratch", "ear scratches")
	SetTouch(11, "hug", 1, false, true, 0, 0, "", "hugged @", "hug", "hugs")
	SetTouch(12, "lap", 3, true, false, 0, 0, "", "had @ lie in the lap", "lap", "lying in the lap")
	SetTouch(13, "sit", 3, false, false, 0, 0, "", "sat down with @", "seat", "sitting together")
	SetTouch(14, "feetup", 3, true, false, 0, 0, "feet", "had @ put the feet up", "feet up", "feet up in the lap")
	SetTouch(15, "thigh", 3, true, false, 0, 0, "thigh", "touched @'s thigh", "thigh touch", "thigh touches")
EndFunction

Function SetTouch(int aiIndex, string asKey, int aiTier, bool abIntimate, bool abChildOk, int aiAnnoyAt, int aiEndAt, string asPart, string asDone, string asNoun, string asPlural)
	touchKeys[aiIndex] = asKey
	keyTier[aiIndex] = aiTier
	keyIntimate[aiIndex] = abIntimate
	keyChildOk[aiIndex] = abChildOk
	keyAnnoyAt[aiIndex] = aiAnnoyAt
	keyEndAt[aiIndex] = aiEndAt
	keyPart[aiIndex] = asPart
	keyDone[aiIndex] = asDone
	keyNoun[aiIndex] = asNoun
	keyPlural[aiIndex] = asPlural
EndFunction

Function BuildRelations()
	relNames = new string[6]
	relTiers = new int[6]
	relNames[0] = "stranger"
	relTiers[0] = 0
	relNames[1] = "guard"
	relTiers[1] = 0
	relNames[2] = "friend"
	relTiers[2] = 1
	relNames[3] = "follower"
	relTiers[3] = 2
	relNames[4] = "spouse"
	relTiers[4] = 3
	relNames[5] = "wife"
	relTiers[5] = 3
EndFunction

Function BuildWork()
	workKeywordIds = new int[22]
	workKeywordIds[0] = 0x088105   ; CraftingSmithingForge
	workKeywordIds[1] = 0x088108   ; CraftingSmithingSharpeningWheel
	workKeywordIds[2] = 0x0ADB78   ; CraftingSmithingArmorTable
	workKeywordIds[3] = 0x0F46CE   ; CraftingSmithingSkyforge
	workKeywordIds[4] = 0x0A5CCE   ; CraftingSmelter
	workKeywordIds[5] = 0x07866A   ; CraftingTanningRack
	workKeywordIds[6] = 0x0A5CB3   ; CraftingCookpot
	workKeywordIds[7] = 0x0EB60B   ; isBlacksmithAnvil
	workKeywordIds[8] = 0x0CAE0A   ; isBlacksmithForge
	workKeywordIds[9] = 0x0D932E   ; isBlacksmithWorkbench
	workKeywordIds[10] = 0x09C6C3  ; isSmelter
	workKeywordIds[11] = 0x0727A0  ; isTanning
	workKeywordIds[12] = 0x02A40B  ; isAlchemy
	workKeywordIds[13] = 0x06E2A3  ; isEnchanting
	workKeywordIds[14] = 0x09C6DE  ; isGrainMill
	workKeywordIds[15] = 0x068ADA  ; isCookingSpit
	workKeywordIds[16] = 0x072DFB  ; FurnitureWoodChoppingBlock
	workKeywordIds[17] = 0x088107  ; FurnitureResourceObjectSawmill
	workKeywordIds[18] = 0x0A82C3  ; isPickaxeWall
	workKeywordIds[19] = 0x0613A8  ; isPickaxeFloor
	workKeywordIds[20] = 0x0C432A  ; isHammerWall
	workKeywordIds[21] = 0x0C4329  ; isHammerTable
EndFunction

; ---------------------------------------------------------------------------
; When the rules are set
; ---------------------------------------------------------------------------

; The player aims at someone close: their refusals are set before G is pressed (at most every AIM_EVERY seconds each).
Event OnCrosshairRefChange(ObjectReference akRef)
	Actor npc = akRef as Actor
	If !npc || npc == PlayerRef || !AwwwHasRules() || npc.IsDead() || PlayerRef.GetDistance(npc) > AIM_RANGE || !IsPerson(npc)
		Return
	EndIf
	float now = Utility.GetCurrentRealTime()
	float aimed = StorageUtil.GetFloatValue(npc, KEY_AIMED_AT, -1000.0)
	If aimed <= now && now - aimed < AIM_EVERY
		Return
	EndIf
	StorageUtil.SetFloatValue(npc, KEY_AIMED_AT, now)
	ApplyRules(npc, "", false)
EndEvent

; Awwww 2.2.1 or later is there (the aim is heard without it too). A version SKSE cannot tell counts as new enough: the
; child rule must not depend on it.
bool Function AwwwHasRules()
	If !Game.IsPluginInstalled("Awww.esp")
		Return false
	EndIf
	int version = SKSE.GetPluginVersion("Awww")
	Return version < 0 || version >= AWWW_WITH_RULES
EndFunction

; strArg "v=1;rel=<rel>;lover=0|1;seated=0|1;asleep=0|1"
Event OnAwwwSceneStarted(string asEventName, string asArgs, float afNum, Form akSender)
	Actor npc = akSender as Actor
	If !npc || npc == PlayerRef
		Return
	EndIf
	MLWT_Touch touch = Touch()
	string rel = touch.Field(asArgs, "rel")
	bool lover = touch.IntField(asArgs, "lover") > 0
	StorageUtil.SetStringValue(npc, KEY_REL, rel)
	StorageUtil.SetIntValue(npc, KEY_LOVER, lover as int)
	StorageUtil.StringListClear(npc, KEY_SCENE_TOUCHES)
	StorageUtil.UnsetStringValue(npc, KEY_END_NOTE)
	MarkInScene(npc, true)
	NoteRetry(npc)
	string sceneReason = ApplyRules(npc, rel, lover)
	touch.Log("scene start: " + npc.GetDisplayName() + " | " + asArgs + " | scene refused: " + sceneReason)
	If sceneReason != ""
		Awww.Interrupt(npc, sceneReason, true)
	EndIf
EndEvent

; strArg "v=1;touch=<key>;rel=<rel>;lover=0|1;held=0|1;sit=0|1", numArg = how many of that touch so far this scene.
Event OnAwwwTouchStarted(string asEventName, string asArgs, float afCount, Form akSender)
	Actor npc = akSender as Actor
	If !npc || npc == PlayerRef
		Return
	EndIf
	MLWT_Touch touch = Touch()
	string touchKey = touch.Field(asArgs, "touch")
	int count = afCount as int
	If StorageUtil.StringListFind(npc, KEY_SCENE_TOUCHES, touchKey) < 0
		StorageUtil.StringListAdd(npc, KEY_SCENE_TOUCHES, touchKey)
	EndIf
	int i = KeyIndex(touchKey)
	If i < 0
		Return  ; a touch a newer Awwww added: no rule knows it
	ElseIf touch.IsMinor(npc) && !keyChildOk[i]
		Awww.Interrupt(npc, ChildReason())  ; the refusal should have stopped it; this is the safety net
		Return
	EndIf
	If On("touch_escalation")
		Escalate(npc, i, count, touch.Field(asArgs, "rel"), touch.IntField(asArgs, "lover") > 0)
	EndIf
EndEvent

; An NPC who joins a talk while their scene runs gets the field at once (a file that did not exist is made now). The
; preference fact is written anew at every join: the file is shared by every save.
Event OnNpcAdded(Form akActor)
	Actor npc = akActor as Actor
	If !npc || npc == PlayerRef
		Return
	EndIf
	If npc == Touch().AwwwTarget(None)
		MarkInScene(npc, true, true)
	EndIf
	WritePreferences(npc)
EndEvent

; ---------------------------------------------------------------------------
; The rules
; ---------------------------------------------------------------------------

; Sets every refusal for akNpc now (first lifting the ones this script set before) and returns the reason the whole
; scene is refused, "" when it is not. asRel / abLover: Awwww's words when an event sent them, else the last ones.
string Function ApplyRules(Actor akNpc, string asRel, bool abLover)
	EnsureTables()
	MLWT_Touch touch = Touch()
	string[] reasons = new string[16]
	bool minor = touch.IsMinor(akNpc)
	If minor
		SetReasons(reasons, ChildReason(), "child")
	EndIf
	string sceneReason = ""
	If On("touch_busy")
		sceneReason = BusyReason(akNpc)
		SetReasons(reasons, sceneReason, "all")
	EndIf
	int tier = Tier(akNpc, asRel, abLover)
	If !minor && On("touch_consent")
		ConsentReasons(akNpc, reasons, tier)
	EndIf
	If !minor && On("touch_privacy")
		PrivacyReasons(akNpc, reasons, tier)
	EndIf
	If On("touch_preferences")
		PreferenceReasons(akNpc, reasons)
	EndIf
	Refresh(akNpc, reasons, sceneReason)
	float left = NoTouchLeft(akNpc)
	If left > 0.0
		string windowReason = touch.SubjectOf(akNpc) + " has had enough for now."
		Awww.Refuse(akNpc, "all", windowReason, left)
		If sceneReason == ""
			sceneReason = windowReason
		EndIf
	EndIf
	Return sceneReason
EndFunction

; asWhich: "all" every key, "child" every key a child may not have. Only empty slots are filled: the first rule wins.
Function SetReasons(string[] akReasons, string asReason, string asWhich)
	If asReason == ""
		Return
	EndIf
	int i = 0
	While i < touchKeys.Length
		If akReasons[i] == "" && (asWhich == "all" || (asWhich == "child" && !keyChildOk[i]))
			akReasons[i] = asReason
		EndIf
		i += 1
	EndWhile
EndFunction

Function ConsentReasons(Actor akNpc, string[] akReasons, int aiTier)
	string subject = Touch().SubjectOf(akNpc)
	bool crisis = InCrisis(akNpc)
	int i = 0
	While i < touchKeys.Length
		If akReasons[i] == "" && keyTier[i] > aiTier
			akReasons[i] = TierReason(subject, keyTier[i], crisis)
		EndIf
		i += 1
	EndWhile
EndFunction

string Function TierReason(string asSubject, int aiNeeded, bool abCrisis)
	If abCrisis && aiNeeded >= TIER_PARTNER
		Return asSubject + " is too upset with you right now."
	ElseIf aiNeeded >= TIER_PARTNER
		Return asSubject + " isn't that close to you."
	EndIf
	Return asSubject + " doesn't know you well enough."
EndFunction

; Intimate touches still allowed need nobody watching, when the NPC wants privacy (NeedsPrivacy).
Function PrivacyReasons(Actor akNpc, string[] akReasons, int aiTier)
	If !AnyIntimateLeft(akReasons) || !NeedsPrivacy(akNpc, aiTier) || IsPrivate(akNpc)
		Return
	EndIf
	string reason = "Not here, people are watching."
	If Trait(akNpc) == TRAIT_SHY
		reason = Touch().SubjectOf(akNpc) + " is too shy with people around."
	EndIf
	int i = 0
	While i < touchKeys.Length
		If akReasons[i] == "" && keyIntimate[i]
			akReasons[i] = reason
		EndIf
		i += 1
	EndWhile
EndFunction

bool Function AnyIntimateLeft(string[] akReasons)
	int i = 0
	While i < touchKeys.Length
		If keyIntimate[i] && akReasons[i] == ""
			Return true
		EndIf
		i += 1
	EndWhile
	Return false
EndFunction

; Shy: always. Bold: never. Otherwise unless the NPC is the player's spouse or lover.
bool Function NeedsPrivacy(Actor akNpc, int aiTier)
	int trait = Trait(akNpc)
	If trait == TRAIT_SHY
		Return true
	ElseIf trait == TRAIT_BOLD
		Return false
	EndIf
	Return aiTier < TIER_PARTNER
EndFunction

; No person awake (other than the two of them) within PRIVACY_RANGE who can see the player or the NPC; animals do not count.
bool Function IsPrivate(Actor akNpc)
	Actor[] nearby = Touch().LivingAround(PRIVACY_RANGE)
	int i = nearby.Length
	While i > 0
		i -= 1
		Actor onlooker = nearby[i]
		If onlooker && onlooker != PlayerRef && onlooker != akNpc && !onlooker.IsDead() && onlooker.GetSleepState() < 3 \
				&& IsPerson(onlooker) && (onlooker.HasLOS(PlayerRef) || onlooker.HasLOS(akNpc))
			Return false
		EndIf
	EndWhile
	Return true
EndFunction

Function PreferenceReasons(Actor akNpc, string[] akReasons)
	int i = 0
	While i < touchKeys.Length
		If akReasons[i] == "" && Preference(akNpc, touchKeys[i]) <= PREF_DISLIKED
			akReasons[i] = DislikeReason(keyPart[i])
		EndIf
		i += 1
	EndWhile
EndFunction

string Function DislikeReason(string asPart)
	If asPart == ""
		Return "Not that again."
	EndIf
	Return "Not the " + asPart + " again."
EndFunction

string Function ChildReason()
	Return "Only head pats, hugs and boops for a child."
EndFunction

; Lifts what this script refused before, then refuses each group of keys that shares a reason (the whole scene too
; when asSceneReason is set).
Function Refresh(Actor akNpc, string[] akReasons, string asSceneReason)
	string before = StorageUtil.GetStringValue(akNpc, KEY_REFUSED)
	If before != ""
		Awww.Allow(akNpc, before)
	EndIf
	string refused = ""
	int i = 0
	While i < touchKeys.Length
		string reason = akReasons[i]
		If reason != "" && FirstWithReason(akReasons, reason) == i
			string keys = KeysWithReason(akReasons, reason)
			If reason == asSceneReason
				keys += " scene"
			EndIf
			Awww.Refuse(akNpc, keys, reason, REFUSAL_SECONDS)
			refused += " " + keys
		EndIf
		i += 1
	EndWhile
	StorageUtil.SetStringValue(akNpc, KEY_REFUSED, refused)
	If refused != ""
		StorageUtil.FormListAdd(None, LIST_REFUSING, akNpc, false)
		Touch().Log("refused for " + akNpc.GetDisplayName() + ":" + refused)
	EndIf
EndFunction

int Function FirstWithReason(string[] akReasons, string asReason)
	Return akReasons.Find(asReason)
EndFunction

string Function KeysWithReason(string[] akReasons, string asReason)
	string keys = ""
	int i = 0
	While i < touchKeys.Length
		If akReasons[i] == asReason
			If keys != ""
				keys += " "
			EndIf
			keys += touchKeys[i]
		EndIf
		i += 1
	EndWhile
	Return keys
EndFunction

; After a load Awwww holds no refusal: this script's record of them goes too.
Function ForgetRefusals()
	int i = StorageUtil.FormListCount(None, LIST_REFUSING)
	While i > 0
		i -= 1
		Form npc = StorageUtil.FormListGet(None, LIST_REFUSING, i)
		If npc
			StorageUtil.UnsetStringValue(npc, KEY_REFUSED)
		EndIf
	EndWhile
	StorageUtil.FormListClear(None, LIST_REFUSING)
EndFunction

; ---------------------------------------------------------------------------
; Busy
; ---------------------------------------------------------------------------

; Why the NPC is too busy for any touch ("She is fighting."), "" when they are not.
string Function BusyReason(Actor akNpc)
	string what = BusyWith(akNpc)
	If what == ""
		Return ""
	EndIf
	Return Touch().SubjectOf(akNpc) + " is " + what + "."
EndFunction

string Function BusyWith(Actor akNpc)
	If akNpc.IsInCombat()
		Return "fighting"
	ElseIf akNpc.IsBleedingOut()
		Return "hurt"
	ElseIf InOtherScene(akNpc)
		Return "busy"
	ElseIf IsWorking(akNpc)
		Return "working"
	ElseIf OnGuardDuty(akNpc)
		Return "on duty"
	EndIf
	Return ""
EndFunction

; In a scene that is not Awwww's own.
bool Function InOtherScene(Actor akNpc)
	Scene current = akNpc.GetCurrentScene()
	If !current
		Return false
	EndIf
	Quest awwwQuest = Game.GetFormFromFile(0x000800, "Awww.esp") as Quest
	Return !awwwQuest || current.GetOwningQuest() != awwwQuest
EndFunction

; Using a furniture of work: a forge, anvil, smelter, tanning rack, chopping block, a mine...
bool Function IsWorking(Actor akNpc)
	ObjectReference usedFurniture = akNpc.GetFurnitureReference()
	If !usedFurniture
		Return false
	EndIf
	Form base = usedFurniture.GetBaseObject()
	int i = 0
	While i < workKeywordIds.Length
		Keyword work = Game.GetFormFromFile(workKeywordIds[i], "Skyrim.esm") as Keyword
		If work && base.HasKeyword(work)
			Return true
		EndIf
		i += 1
	EndWhile
	Return false
EndFunction

; A guard who is not the player's follower, standing and awake.
bool Function OnGuardDuty(Actor akNpc)
	Return akNpc.IsGuard() && !akNpc.IsPlayerTeammate() && akNpc.GetSitState() == 0 && akNpc.GetSleepState() == 0
EndFunction

; ---------------------------------------------------------------------------
; Who the NPC is to the player
; ---------------------------------------------------------------------------

; Stranger 0, friend 1, close 2, partner 3: Awwww's rel= (else the last one it sent, else the game), lover= and a
; vanilla lover rank make a partner, the Relationships module's "maras" field 2 or 3 (engaged, married) too; a
; marriage in crisis (4) is a friend.
int Function Tier(Actor akNpc, string asRel, bool abLover)
	EnsureTables()
	string rel = asRel
	If rel == ""
		rel = StorageUtil.GetStringValue(akNpc, KEY_REL)
	EndIf
	int tier = GameTier(akNpc)
	int i = relNames.Find(rel)
	If i >= 0 && relTiers[i] > tier  ; the closer of Awwww's word and the game's own state (Awwww can say follower for a spouse)
		tier = relTiers[i]
	EndIf
	If abLover || StorageUtil.GetIntValue(akNpc, KEY_LOVER) > 0 || akNpc.GetRelationshipRank(PlayerRef) >= 4
		tier = TIER_PARTNER
	EndIf
	int maras = NpcFileInt(akNpc, "maras")
	If maras == 2 || maras == 3
		tier = TIER_PARTNER
	ElseIf maras == 4 && tier > TIER_FRIEND
		tier = TIER_FRIEND
	EndIf
	Return tier
EndFunction

int Function GameTier(Actor akNpc)
	int rank = akNpc.GetRelationshipRank(PlayerRef)
	If rank >= 4 || IsSpouse(akNpc)
		Return TIER_PARTNER
	ElseIf akNpc.IsPlayerTeammate()
		Return TIER_CLOSE
	ElseIf rank >= 1
		Return TIER_FRIEND
	EndIf
	Return TIER_STRANGER
EndFunction

; Married to the player in the game (PlayerMarriedFaction), or so the Integration Hub's npc file says.
bool Function IsSpouse(Actor akNpc)
	Faction married = Game.GetFormFromFile(0x0C6472, "Skyrim.esm") as Faction  ; PlayerMarriedFaction
	Return (married && akNpc.IsInFaction(married)) || NpcFileInt(akNpc, "spouse") > 0
EndFunction

bool Function InCrisis(Actor akNpc)
	Return NpcFileInt(akNpc, "maras") == 4
EndFunction

; An int from the NPC's Living World file (the Integration Hub's, filled by the modules); -1 without file or value.
int Function NpcFileInt(Actor akNpc, string asKey)
	string path = NpcPath(akNpc)
	If path == "" || !JsonUtil.JsonExists(path)
		Return -1
	EndIf
	Return JsonUtil.GetIntValue(path, asKey, -1)
EndFunction

; "" without the Integration Hub, and while the file is another NPC's: NPCs of different plugins whose base ids end in
; the same digits share it, and the Hub gives it to the one in the talk ("base_full").
string Function NpcPath(Actor akNpc)
	MLW_Channel channel = Game.GetFormFromFile(0x000823, HUB_PLUGIN) as MLW_Channel
	If !channel
		Return ""
	EndIf
	string path = NPC_DIR + channel.BaseId(akNpc) + ".json"
	string owner = JsonUtil.GetStringValue(path, "base_full")
	If owner != "" && owner != channel.Hex(akNpc.GetActorBase().GetFormID())
		Return ""
	EndIf
	Return path
EndFunction

; Shy, normal or bold, fixed per NPC: Confidence 0-1 shy, 4 bold, else one in six each by the form id. A value set on
; the actor (StorageUtil MLWT_Trait 0, 1 or 2) is kept.
int Function Trait(Actor akNpc)
	int stored = StorageUtil.GetIntValue(akNpc, KEY_TRAIT, -1)
	If stored >= TRAIT_SHY && stored <= TRAIT_BOLD
		Return stored
	EndIf
	int trait = TraitFrom(akNpc.GetActorValue("Confidence") as int, akNpc.GetActorBase().GetFormID())
	StorageUtil.SetIntValue(akNpc, KEY_TRAIT, trait)
	Return trait
EndFunction

int Function TraitFrom(int aiConfidence, int aiFormId)
	If aiConfidence <= 1
		Return TRAIT_SHY
	ElseIf aiConfidence >= 4
		Return TRAIT_BOLD
	EndIf
	int roll = Math.LogicalAnd(aiFormId, 0x7FFFFFFF) % 6
	If roll == 0
		Return TRAIT_SHY
	ElseIf roll == 1
		Return TRAIT_BOLD
	EndIf
	Return TRAIT_NORMAL
EndFunction

; ---------------------------------------------------------------------------
; Escalation, stop and trying again
; ---------------------------------------------------------------------------

; The same touch again and again: at the annoy count the talk the NPC is in hears it at once; at the end count the
; scene ends and the no-touch window starts.
Function Escalate(Actor akNpc, int aiKey, int aiCount, string asRel, bool abLover)
	int annoyAt = keyAnnoyAt[aiKey]
	int endAt = keyEndAt[aiKey]
	If endAt <= 0
		Return
	EndIf
	float scale = EscalationScale(akNpc, aiKey, asRel, abLover)
	annoyAt = Clamp((annoyAt * scale) as int, 1, 1000)
	endAt = Clamp((endAt * scale) as int, 2, 1000)
	If StorageUtil.GetIntValue(akNpc, KEY_RETRY) > 0
		annoyAt = 1
		endAt = Clamp(endAt / 3, 2, 1000)
	EndIf
	If aiCount == endAt
		EndForNow(akNpc, " " + akNpc.GetDisplayName() + " ended it after the " + Ordinal(aiCount) + " " + keyNoun[aiKey] + ".")
	ElseIf aiCount == annoyAt
		Touch().TellLive(akNpc, AnnoyLine(akNpc, aiKey, aiCount))
	EndIf
EndFunction

; A stranger bears half as much, a partner twice as much, a touch they like twice as much again.
float Function EscalationScale(Actor akNpc, int aiKey, string asRel, bool abLover)
	float scale = 1.0
	int tier = Tier(akNpc, asRel, abLover)
	If tier == TIER_STRANGER
		scale = 0.5
	ElseIf tier == TIER_PARTNER
		scale = 2.0
	EndIf
	If On("touch_preferences") && Preference(akNpc, touchKeys[aiKey]) >= PREF_LIKED
		scale *= 2.0
	EndIf
	Return scale
EndFunction

; "Hadvar has poked Lydia's cheek 5 times now. She is getting annoyed." The first touch of a retry: "Hadvar poked
; Lydia's cheek again, soon after being told no. She is annoyed."
string Function AnnoyLine(Actor akNpc, int aiKey, int aiCount)
	MLWT_Touch touch = Touch()
	string player = PlayerRef.GetDisplayName()
	string done = touch.NameRefs(akNpc, keyDone[aiKey])
	string subject = touch.SubjectOf(akNpc)
	If aiCount <= 1
		Return player + " " + done + " again, soon after being told no. " + subject + " is annoyed."
	EndIf
	Return player + " has " + done + " " + aiCount + " times now. " + subject + " is getting annoyed."
EndFunction

; Ends the scene, refuses every touch for NO_TOUCH_SECONDS, counts as a no, and keeps asNote for the scene line.
Function EndForNow(Actor akNpc, string asNote)
	string reason = Touch().SubjectOf(akNpc) + " has had enough for now."
	Awww.Interrupt(akNpc, reason, true)
	StartNoTouch(akNpc, reason)
	RecordNo(akNpc)
	StorageUtil.SetStringValue(akNpc, KEY_END_NOTE, asNote)
	Touch().Log("ended for now: " + akNpc.GetDisplayName() + asNote)
EndFunction

Function StartNoTouch(Actor akNpc, string asReason)
	Awww.Refuse(akNpc, "all", asReason, NO_TOUCH_SECONDS)
	StorageUtil.SetFloatValue(akNpc, KEY_NO_TOUCH_UNTIL, Now() + NO_TOUCH_SECONDS)
EndFunction

; Real seconds left of the no-touch window (game time, so it survives a save and load); 0 when none.
float Function NoTouchLeft(Actor akNpc)
	float left = StorageUtil.GetFloatValue(akNpc, KEY_NO_TOUCH_UNTIL, 0.0) - Now()
	If left <= 0.0 || left > NO_TOUCH_SECONDS
		Return 0.0  ; over, or a stamp from a later save
	EndIf
	Return left
EndFunction

Function RecordNo(Actor akNpc)
	StorageUtil.SetFloatValue(akNpc, KEY_NO_AT, Now())
EndFunction

; A scene that starts soon after a no is a retry: it annoys sooner, ends sooner, is told, and may cost care.
Function NoteRetry(Actor akNpc)
	StorageUtil.UnsetIntValue(akNpc, KEY_RETRY)
	If !On("touch_retry")
		Return
	EndIf
	float noAt = StorageUtil.GetFloatValue(akNpc, KEY_NO_AT, -1.0)
	float since = Now() - noAt
	If noAt < 0.0 || since < 0.0 || since > RETRY_SECONDS
		Return
	EndIf
	StorageUtil.SetIntValue(akNpc, KEY_RETRY, 1)
	If On("touch_upset")
		Touch().Score(akNpc, -1.0)
	EndIf
	Touch().Log("retry soon after a no: " + akNpc.GetDisplayName())
EndFunction

; StopTouch, from the NPC's reply: ends their scene with the player at once.
Event OnStopAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	StopTouch(akSpeaker as Actor)
	ActionDone()
EndEvent

Event OnStopLegacy(Form akSpeaker)
	StopTouch(akSpeaker as Actor)
	ActionDone()
EndEvent

Function StopTouch(Actor akNpc)
	If !akNpc || akNpc != Touch().AwwwTarget(None)
		Touch().Log("stop: no touch scene with " + Touch().NameOf(akNpc))
		Return
	EndIf
	EndForNow(akNpc, " " + akNpc.GetDisplayName() + " told " + PlayerRef.GetDisplayName() + " to stop.")
EndFunction

Function ActionDone()
	int handle = ModEvent.Create("Mantella_ActionResponseCompleted")
	If handle
		ModEvent.PushString(handle, ACTION_STOP)
		ModEvent.Send(handle)
	EndIf
EndFunction

; ---------------------------------------------------------------------------
; The end of a scene (called by MLWT_Touch when Awwww's scene ends)
; ---------------------------------------------------------------------------

; What the player did this scene that Awwww's end summary does not count, with "@" for the NPC ("hugged @"); "" after
; the last one. To be asked before SceneOver, which clears the scene's touches.
string[] Function UncountedTouches(Actor akNpc)
	EnsureTables()
	string[] uncountedKeys = PapyrusUtil.StringSplit(UNCOUNTED, ",")
	string[] done = new string[6]
	int n = 0
	int i = 0
	While i < uncountedKeys.Length
		If StorageUtil.StringListFind(akNpc, KEY_SCENE_TOUCHES, uncountedKeys[i]) >= 0
			done[n] = keyDone[KeyIndex(uncountedKeys[i])]
			n += 1
		EndIf
		i += 1
	EndWhile
	Return done
EndFunction

; Learns from the scene, clears its state and returns the note for the scene line: how it was ended, else that the
; player tried again soon after a no, else a touch newly liked or disliked; "" when none.
string Function SceneOver(Actor akNpc, string asSummary, float afMoodWeight)
	EnsureTables()
	MarkInScene(akNpc, false)
	If Touch().Field(asSummary, "end") == "enough"
		RecordNo(akNpc)
	EndIf
	string note = StorageUtil.GetStringValue(akNpc, KEY_END_NOTE)
	If note == "" && StorageUtil.GetIntValue(akNpc, KEY_RETRY) > 0
		note = " " + PlayerRef.GetDisplayName() + " tried again soon after " + akNpc.GetDisplayName() + " had said no."
	EndIf
	string learned = Learn(akNpc, afMoodWeight)
	If note == ""
		note = learned
	EndIf
	WritePreferences(akNpc)
	StorageUtil.UnsetStringValue(akNpc, KEY_END_NOTE)
	StorageUtil.UnsetIntValue(akNpc, KEY_RETRY)
	StorageUtil.StringListClear(akNpc, KEY_SCENE_TOUCHES)
	Return note
EndFunction

; Each touch of the scene moves one step toward liked (a warm end) or disliked (an angry one). Returns a note when one
; crossed into liked or disliked now.
string Function Learn(Actor akNpc, float afMoodWeight)
	If afMoodWeight == 0.0 || !On("touch_preferences")
		Return ""
	EndIf
	int stepBy = 1
	If afMoodWeight < 0.0
		stepBy = -1
	EndIf
	string note = ""
	int n = StorageUtil.StringListCount(akNpc, KEY_SCENE_TOUCHES)
	int i = 0
	While i < n
		string touchKey = StorageUtil.StringListGet(akNpc, KEY_SCENE_TOUCHES, i)
		int before = Preference(akNpc, touchKey)
		int after = Clamp(before + stepBy, -PREF_LIMIT, PREF_LIMIT)
		StorageUtil.SetIntValue(akNpc, KEY_PREF + touchKey, after)
		StorageUtil.SetFloatValue(akNpc, KEY_PREF_AT + touchKey, Utility.GetCurrentGameTime())
		If note == ""
			note = PreferenceNote(akNpc, touchKey, before, after)
		EndIf
		i += 1
	EndWhile
	Return note
EndFunction

string Function PreferenceNote(Actor akNpc, string asKey, int aiBefore, int aiAfter)
	int i = KeyIndex(asKey)
	If i < 0
		Return ""
	EndIf
	string subject = Touch().SubjectOf(akNpc)
	If aiBefore > PREF_DISLIKED && aiAfter <= PREF_DISLIKED
		Return " " + subject + " has come to dislike " + keyPlural[i] + "."
	ElseIf aiBefore < PREF_LIKED && aiAfter >= PREF_LIKED
		Return " " + subject + " has come to like " + keyPlural[i] + "."
	EndIf
	Return ""
EndFunction

; The preference score for one touch, a step nearer 0 for every PREF_FADE_DAYS since it last changed.
int Function Preference(Actor akNpc, string asKey)
	int score = StorageUtil.GetIntValue(akNpc, KEY_PREF + asKey, 0)
	If score == 0
		Return 0
	EndIf
	float days = Utility.GetCurrentGameTime() - StorageUtil.GetFloatValue(akNpc, KEY_PREF_AT + asKey, 0.0)
	Return Faded(score, days)
EndFunction

int Function Faded(int aiScore, float afDays)
	int steps = 0
	If afDays > 0.0
		steps = (afDays / PREF_FADE_DAYS) as int
	EndIf
	If aiScore > 0
		Return Clamp(aiScore - steps, 0, PREF_LIMIT)
	EndIf
	Return Clamp(aiScore + steps, -PREF_LIMIT, 0)
EndFunction

; ---------------------------------------------------------------------------
; The npc file's preference fact (the Integration Hub's character sheet)
; ---------------------------------------------------------------------------

; Rebuilt from the faded scores at every scene end and join, so a touch newly liked or disliked, or one faded back, shows
; on the sheet. The day is the one this text was first written on in this save. Written only to a file that exists (the NPC has talked); never for a child, removed when nothing is liked or
; disliked or preferences are off.
Function WritePreferences(Actor akNpc)
	string path = NpcPath(akNpc)
	If path == "" || !JsonUtil.JsonExists(path)
		Return
	EndIf
	string text = ""
	If !Touch().IsMinor(akNpc) && On("touch_preferences")
		text = PreferencesText(akNpc)
	EndIf
	string old = JsonUtil.GetStringValue(path, FACT_PREFS, "")
	string fact = PreferencesFact(akNpc, text, old)
	If fact == old
		Return
	ElseIf fact == ""
		JsonUtil.UnsetStringValue(path, FACT_PREFS)
	Else
		JsonUtil.SetStringValue(path, FACT_PREFS, fact)
	EndIf
	JsonUtil.Save(path)
EndFunction

; The fact for asText with the day this save first wrote it, kept on the NPC. asInFile gives the day for a save from
; before it was kept there.
string Function PreferencesFact(Actor akNpc, string asText, string asInFile)
	If asText == ""
		StorageUtil.UnsetStringValue(akNpc, KEY_PREFS_FACT)
		Return ""
	EndIf
	int today = Utility.GetCurrentGameTime() as int
	string fact = StorageUtil.GetStringValue(akNpc, KEY_PREFS_FACT)
	If fact == "" && FactText(asInFile) == asText && (StringUtil.Split(asInFile, "|")[0] as int) <= today
		fact = asInFile
	ElseIf FactText(fact) != asText
		fact = today + "|-1|2|" + asText
	EndIf
	StorageUtil.SetStringValue(akNpc, KEY_PREFS_FACT, fact)
	Return fact
EndFunction

; The text of a "day|expires|priority|text" fact, "" when it has none.
string Function FactText(string asFact)
	If asFact == ""
		Return ""
	EndIf
	string[] parts = StringUtil.Split(asFact, "|")
	If parts.Length < 4
		Return ""
	EndIf
	Return StringUtil.Substring(asFact, StringUtil.GetLength(parts[0] + parts[1] + parts[2]) + 3)
EndFunction

; "Likes head pats and nose boops; dislikes cheek pinches.", "" when nothing is liked or disliked.
string Function PreferencesText(Actor akNpc)
	EnsureTables()
	string liked = PreferenceList(akNpc, true)
	string disliked = PreferenceList(akNpc, false)
	If liked == "" && disliked == ""
		Return ""
	ElseIf liked == ""
		Return "Dislikes " + disliked + "."
	ElseIf disliked == ""
		Return "Likes " + liked + "."
	EndIf
	Return "Likes " + liked + "; dislikes " + disliked + "."
EndFunction

; The plurals of the touches liked (abLiked) or disliked now, in table order, at most PREFS_SHOWN; "" when none.
string Function PreferenceList(Actor akNpc, bool abLiked)
	string[] picked = new string[4]
	int n = 0
	int i = 0
	While i < touchKeys.Length && n < PREFS_SHOWN
		int score = Preference(akNpc, touchKeys[i])
		If (abLiked && score >= PREF_LIKED) || (!abLiked && score <= PREF_DISLIKED)
			picked[n] = keyPlural[i]
			n += 1
		EndIf
		i += 1
	EndWhile
	If n == 0
		Return ""
	EndIf
	Return Touch().JoinParts(picked, n)
EndFunction

; ---------------------------------------------------------------------------
; The npc file's "awww" field (StopTouch is offered while it is 1)
; ---------------------------------------------------------------------------

; Written only to a file that exists (the NPC has talked) unless abCreate; a join writes it anyway.
Function MarkInScene(Actor akNpc, bool abInScene, bool abCreate = false)
	string path = NpcPath(akNpc)
	If path == "" || (!abCreate && !JsonUtil.JsonExists(path))
		Return
	EndIf
	If abInScene
		StorageUtil.SetFormValue(None, KEY_MARKED, akNpc)
	ElseIf StorageUtil.GetFormValue(None, KEY_MARKED) == akNpc
		StorageUtil.UnsetFormValue(None, KEY_MARKED)
	EndIf
	int value = abInScene as int
	If JsonUtil.GetIntValue(path, "awww", -1) == value
		Return
	EndIf
	JsonUtil.SetIntValue(path, "awww", value)
	JsonUtil.Save(path)
EndFunction

; ---------------------------------------------------------------------------
; Helpers
; ---------------------------------------------------------------------------

; A switch in touch_settings.json: 1 on (also when missing), 0 off.
bool Function On(string asKey)
	Return JsonUtil.GetIntValue(SETTINGS, asKey, 1) != 0
EndFunction

int Function KeyIndex(string asKey)
	EnsureTables()
	Return touchKeys.Find(asKey)
EndFunction

bool Function IsPerson(Actor akNpc)
	Keyword person = Game.GetFormFromFile(0x013794, "Skyrim.esm") as Keyword  ; ActorTypeNPC
	Return !person || akNpc.HasKeyword(person)
EndFunction

; Game time in real seconds (days x 86400 / timescale): stamps survive a save and load.
float Function Now()
	GlobalVariable timeScale = Game.GetFormFromFile(0x00003A, "Skyrim.esm") as GlobalVariable
	float scale = 20.0
	If timeScale && timeScale.GetValue() > 0.0
		scale = timeScale.GetValue()
	EndIf
	Return Utility.GetCurrentGameTime() * 86400.0 / scale
EndFunction

int Function Clamp(int aiValue, int aiLow, int aiHigh)
	If aiValue < aiLow
		Return aiLow
	ElseIf aiValue > aiHigh
		Return aiHigh
	EndIf
	Return aiValue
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
