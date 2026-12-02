Scriptname MantellaOSLA_Main extends Quest
{Tells Mantella how aroused the player and the NPCs in a conversation are, using OSL Aroused.
How far an NPC acts on it depends on their temperament: reserved, bold or forward.
For strangers it is only a private mood that has nothing to do with the player; interest in
the player has to be earned (friend or closer), unless the NPC belongs to an open group.
Each NPC also gets an appetite, rated once by Mantella from their bio: how many climaxes
in one session it takes to satisfy them.}

; Mantella mod events (see MantellaInterface.psc). Used by name so this needs no Mantella master.
string Property EVENT_ADD_EVENT = "MantellaAddEvent" AutoReadOnly
string Property EVENT_STARTED = "MantellaConversation_Started" AutoReadOnly
string Property EVENT_ENDED = "MantellaConversation_Ended" AutoReadOnly
string Property EVENT_NPC_ADDED = "MantellaConversation_NPC_Added" AutoReadOnly
string Property EVENT_NPC_REMOVED = "MantellaConversation_NPC_Removed" AutoReadOnly
; OStim climax event, also used by name so this needs no OStim master.
string Property EVENT_OSTIM_ORGASM = "ostim_actor_orgasm" AutoReadOnly

; Mantella actions (data\actions\*.json). Legacy events carry the speaker; advanced ones add conversation + arguments.
string Property ACTION_PREFIX = "MantellaConversation_Action_" AutoReadOnly
string Property ADVANCED_ACTION_PREFIX = "MantellaConversation_Advanced_Action_" AutoReadOnly
string Property ACTION_AROUSE = "mantella_osla_arouse" AutoReadOnly
string Property ACTION_CALM = "mantella_osla_calm" AutoReadOnly
string Property ACTION_RATE = "mantella_osla_rate_appetite" AutoReadOnly
string Property ACTION_CLIMAXES = "mantella_osla_add_climaxes" AutoReadOnly
float Property ActionStep = 10.0 AutoReadOnly

float Property CheckInterval = 30.0 AutoReadOnly
int Property MaxTracked = 10 AutoReadOnly

; Settings and override lists, read with PapyrusUtil from
; Data\SKSE\Plugins\StorageUtilData\MantellaOSLA\settings.json
string Property SETTINGS_FILE = "MantellaOSLA/settings.json" AutoReadOnly
; Temperament defaults and the never-force switch live in the Integration Hub.
string Property HUB_PLUGIN = "Mantella Living World - Integration Hub.esp" AutoReadOnly
; Kept on the actor by StorageUtil.
string Property KEY_PEAK_SINCE = "MantellaOSLA_PeakSince" AutoReadOnly ; game days, first seen at 100
string Property KEY_PEAK_RAISES = "MantellaOSLA_PeakRaises" AutoReadOnly ; need raises applied this peak stretch
string Property KEY_APPETITE = "MantellaOSLA_Appetite" AutoReadOnly ; rated appetite, 1-30
string Property KEY_NEED = "MantellaOSLA_Need" AutoReadOnly ; climaxes needed this session
string Property KEY_CLIMAXES = "MantellaOSLA_Climaxes" AutoReadOnly ; climaxes so far, drains over time
string Property KEY_CLIMAX_TIME = "MantellaOSLA_ClimaxTime" AutoReadOnly ; game days, last drain
string Property KEY_SATISFIED = "MantellaOSLA_Satisfied" AutoReadOnly
string Property KEY_SATISFIED_UNTIL = "MantellaOSLA_SatisfiedUntil" AutoReadOnly ; game days, satisfied lasts at least until then
string Property KEY_OVERWHELMED = "MantellaOSLA_Overwhelmed" AutoReadOnly
; 1 always on duty, -1 never; 0 or unset = judged from guard status and duty_factions.
string Property KEY_ON_DUTY = "MantellaOSLA_OnDuty" AutoReadOnly
; Written for the other modules: 0 stranger, 1 close, 2 open group. Above 0 passes the "close" action gate.
string Property KEY_IS_CLOSE = "MLW_IsClose" AutoReadOnly
; Set above 0 by the Relationships module for NPCs it counts as friend or closer.
string Property KEY_RELATIONSHIPS_CLOSE = "MRB_Close" AutoReadOnly
string Property RELATIONSHIPS_PLUGIN = "Mantella Living World - Relationships.esp" AutoReadOnly
; 1 = Always willing: the player's choice for this NPC on the Hub's hotkey. Close alone never does.
string Property KEY_INTIMATE = "MLW_Intimate" AutoReadOnly
; The Hub's Characters page flags ("<name>|<flag>" = 1), written by its side in Mantella.
string Property HUB_FLAGS = "MantellaLivingWorld/npc_flags.json" AutoReadOnly
; Written for the other modules: the temperament + 1 (1 reserved, 2 bold, 3 forward); 0 or unset = not known yet.
; They ask for a fresh value with the mod event below, so none of them has to name this script.
string Property KEY_TIER = "MLW_Tier" AutoReadOnly
string Property EVENT_TIER_REQUEST = "MLW_TierRequest" AutoReadOnly
; Another module adds climaxes for an NPC (form + count), so the drain is applied before the count goes up.
string Property EVENT_ADD_CLIMAXES = "MLW_AddClimaxes" AutoReadOnly
; The Hub's signal that an NPC's standing may have changed (form pushed with the event).
string Property EVENT_REFRESH_NPC = "MLW_RefreshNpc" AutoReadOnly
; Written for the hub's setup summary: the NPCs Mantella has rated.
string Property KEY_RATED = "MLW_RatedNPCs" AutoReadOnly
; Awwww - Interactive Touch's end of a touch session, heard by name so Awwww is no master.
string Property EVENT_AWWW_ENDED = "Awww_SceneEnded" AutoReadOnly
; Awwww's end moods, as lookup lists: warm ones let kisses raise arousal, angry ones cool it.
string Property WARM_MOODS = ";amused;warming up;relaxed;smiling;melting;blissful;" AutoReadOnly
string Property PEAK_MOODS = ";melting;blissful;" AutoReadOnly
string Property ANGRY_MOODS = ";annoyed;fuming;furious;had enough;pouting;" AutoReadOnly
string Property KEY_KISS_AT = "MantellaOSLA_KissRaiseAt" AutoReadOnly ; game days, last raise from a touch session
float Property KissStep = 5.0 AutoReadOnly
; game days, the last time this module saw the NPC in a fight
string Property KEY_COMBAT_AT = "MantellaOSLA_CombatAt" AutoReadOnly
; game days: grieving until then (for a module that knows about deaths to write; nothing here sets it)
string Property KEY_GRIEF_UNTIL = "MLW_GriefUntil" AutoReadOnly
; 1 once a stranger in a talk has seen the player undressed (told once, ever)
string Property KEY_SEEN_UNDRESSED = "MantellaOSLA_SeenUndressed" AutoReadOnly
; 1 once the NPC climaxed in an OStim scene while the player was in one too: a partner, not someone who walked in
string Property KEY_SCENE_PARTNER = "MantellaOSLA_ScenePartner" AutoReadOnly
; PO3_SKSEFunctions.GetSpellType of a disease
int Property SPELL_TYPE_DISEASE = 1 AutoReadOnly

int Property MaxAppetite = 30 AutoReadOnly
int Property MaxStoryClimaxes = 1000 AutoReadOnly
; Drain rate for an NPC who has climaxed but was never rated.
int Property UnratedAppetite = 10 AutoReadOnly

; Temperaments
int Property TIER_RESERVED = 0 AutoReadOnly
int Property TIER_BOLD = 1 AutoReadOnly
int Property TIER_FORWARD = 2 AutoReadOnly

; How an NPC stands with the player
int Property STANDING_STRANGER = 0 AutoReadOnly
int Property STANDING_CLOSE = 1 AutoReadOnly
int Property STANDING_OPEN = 2 AutoReadOnly
; How far to look for the NPC's own spouse or partner (game units, about 30 m).
float Property SpouseRadius = 1024.0 AutoReadOnly  ; about 15 m: in earshot
; Someone else this close, in the same cell, makes it a public place (settings "public_radius", 0 = off).
float Property PublicRadius = 1024.0 AutoReadOnly  ; about 15 m

Actor[] _actors
int[] _bands
int[] _tiers
int[] _standing
bool[] _peakLongSent
bool[] _rateAsked
; The arousal cause already told in this talk, per slot ("" none).
string[] _causes
; The "in no mood" reason already told in this talk, per slot ("" none).
string[] _blockSent
; Couples already told in this talk: ";<formID>-<formID>;" each.
string _couplesSent = ""
; Children in the conversation (never tracked above). While any is there, no arousal line is sent at all.
Actor[] _minors
int _playerBand = -1
bool _inConversation = false
bool _climaxLock = false

Event OnInit()
	AllocateTracked()
	RegisterEvents()
EndEvent

Function RegisterEvents()
	RegisterForModEvent(EVENT_STARTED, "OnMantellaStarted")
	RegisterForModEvent(EVENT_ENDED, "OnMantellaEnded")
	RegisterForModEvent(EVENT_NPC_ADDED, "OnMantellaNpcAdded")
	RegisterForModEvent(EVENT_NPC_REMOVED, "OnMantellaNpcRemoved")
	RegisterForModEvent(ACTION_PREFIX + ACTION_AROUSE, "OnArouseLegacy")
	RegisterForModEvent(ADVANCED_ACTION_PREFIX + ACTION_AROUSE, "OnArouseAdvanced")
	RegisterForModEvent(ACTION_PREFIX + ACTION_CALM, "OnCalmLegacy")
	RegisterForModEvent(ADVANCED_ACTION_PREFIX + ACTION_CALM, "OnCalmAdvanced")
	; Only the advanced form carries the number these two need.
	RegisterForModEvent(ADVANCED_ACTION_PREFIX + ACTION_RATE, "OnRateAdvanced")
	RegisterForModEvent(ADVANCED_ACTION_PREFIX + ACTION_CLIMAXES, "OnClimaxesAdvanced")
	RegisterForModEvent(EVENT_OSTIM_ORGASM, "OnOStimOrgasm")
	RegisterForModEvent(EVENT_TIER_REQUEST, "OnTierRequest")
	RegisterForModEvent(EVENT_ADD_CLIMAXES, "OnAddClimaxesEvent")
	RegisterForModEvent(EVENT_REFRESH_NPC, "OnLivingWorldRefresh")
	RegisterForModEvent("MLW_Cheat", "OnCheat")
	RegisterForModEvent(EVENT_AWWW_ENDED, "OnAwwwEnded")
EndFunction

; The Integration Hub MCM's cheats page (testing): sets the target's arousal; "reset" puts back the value from before
; the first cheat, but only while the arousal is still what the last cheat set (within 1). If it has changed since,
; it is left as it is. Either way the snapshot is dropped.
Event OnCheat(Form akNpc, string asWhat, float afValue)
	Actor npc = akNpc as Actor
	if !npc || npc == Game.GetPlayer() || IsMinor(npc) || !OSLLoaded()
		return
	endif
	if asWhat == "arousal"
		if !StorageUtil.HasFloatValue(npc, "MantellaOSLA_CheatArousal")
			StorageUtil.SetFloatValue(npc, "MantellaOSLA_CheatArousal", OSLArousedNative.GetArousal(npc))
		endif
		SetArousalNow(npc, afValue)
		StorageUtil.SetFloatValue(npc, "MantellaOSLA_CheatArousalSet", afValue)
	elseif asWhat == "reset"
		if !StorageUtil.HasFloatValue(npc, "MantellaOSLA_CheatArousal")
			return
		endif
		float before = StorageUtil.GetFloatValue(npc, "MantellaOSLA_CheatArousal")
		float setTo = StorageUtil.GetFloatValue(npc, "MantellaOSLA_CheatArousalSet", -100.0)
		float diff = OSLArousedNative.GetArousalNoSideEffects(npc) - setTo
		StorageUtil.UnsetFloatValue(npc, "MantellaOSLA_CheatArousal")
		StorageUtil.UnsetFloatValue(npc, "MantellaOSLA_CheatArousalSet")
		if diff > 1.0 || diff < -1.0
			Debug.Notification(npc.GetDisplayName() + ": arousal changed since the debug menu set it, left as it is.")
			return
		endif
		SetArousalNow(npc, before)
	else
		return
	endif
	RecheckActor(npc, false)
EndEvent

; Children are never close, never rated, never aroused. Some mods clear the child flag, so the race is checked too.
bool Function IsMinor(Actor akActor)
	if akActor.IsChild()
		return true
	endif
	Race actorRace = akActor.GetRace()
	return actorRace && StringUtil.Find(MiscUtil.GetRaceEditorID(actorRace), "Child") >= 0
EndFunction

; Another module asks for an NPC's temperament (form pushed with the event).
Event OnTierRequest(Form akForm)
	Actor npc = akForm as Actor
	if npc && npc != Game.GetPlayer()
		PublishTier(npc, GetTier(npc))
	endif
EndEvent

; An NPC's standing may have changed mid-talk (Relationships wrote MRB_Close, a follower joined): re-read it for a
; tracked NPC. Sends no MLW_RefreshNpc itself, since this script's own NPC-added handler sends one.
Actor _selfRefreshNpc
float _selfRefreshAt

Event OnLivingWorldRefresh(Form akForm)
	Actor npc = akForm as Actor
	if !npc || npc == Game.GetPlayer() || !_actors || !_inConversation
		return
	endif
	; The refresh the NPC-added handler sent right after working this NPC out (one-shot, at most 10 s old).
	if npc == _selfRefreshNpc
		_selfRefreshNpc = None
		float age = Utility.GetCurrentRealTime() - _selfRefreshAt
		if age >= 0.0 && age < 10.0
			return
		endif
	endif
	int slot = _actors.Find(npc)
	if slot < 0
		return
	endif
	int standing = GetStanding(npc)
	int tier = TierFor(npc, standing)
	; The slot may have been freed or reused while the checks ran.
	if _actors[slot] != npc
		return
	endif
	if standing != _standing[slot]
		_bands[slot] = -1 ; the next check describes her the new way
	endif
	_standing[slot] = standing
	_tiers[slot] = tier
	PublishTier(npc, tier)
	StorageUtil.SetIntValue(npc, KEY_IS_CLOSE, standing)
EndEvent

Function PublishTier(Actor akActor, int aiTier)
	StorageUtil.SetIntValue(akActor, KEY_TIER, aiTier + 1)
EndFunction

; Saves made before temperaments or appetite existed only have the earlier arrays.
Function AllocateTracked()
	if !_actors
		_actors = new Actor[10]
		_bands = new int[10]
	endif
	if !_tiers
		_tiers = new int[10]
		_peakLongSent = new bool[10]
	endif
	if !_rateAsked
		_rateAsked = new bool[10]
	endif
	if !_standing
		_standing = new int[10]
	endif
	if !_minors
		_minors = new Actor[10]
	endif
	if !_causes
		_causes = new string[10]
		_blockSent = new string[10]
	endif
EndFunction

bool Function MinorInTalk()
	if !_minors
		return false
	endif
	int i = 0
	while i < MaxTracked
		if _minors[i]
			return true
		endif
		i += 1
	endWhile
	return false
EndFunction

; The first child joined: every tracked NPC is reserved from now on (sent to the other modules too).
Function OnMinorJoined()
	int i = 0
	while i < MaxTracked
		if _actors[i]
			_tiers[i] = TIER_RESERVED
			PublishTier(_actors[i], TIER_RESERVED)
		endif
		i += 1
	endWhile
EndFunction

; The last child left: tiers are worked out again and every level is described afresh at the next check.
Function OnLastMinorLeft()
	_playerBand = -1
	int i = 0
	while i < MaxTracked
		Actor npc = _actors[i]
		if npc
			int tier = TierFor(npc, _standing[i])
			; The slot may have been freed or reused while the checks ran.
			if _actors[i] == npc
				_tiers[i] = tier
				_bands[i] = -1
				PublishTier(npc, tier)
			endif
		endif
		i += 1
	endWhile
EndFunction

; 0 calm, 1 a little flushed, 2 noticeably aroused, 3 intensely aroused, 4 peak (100).
; OSL blends toward a baseline, so an NPC set to 100 reads back around 99.
int Function GetBand(Actor akActor)
	if !OSLLoaded()
		return 0
	endif
	float arousal = OSLArousedNative.GetArousalNoSideEffects(akActor)
	if arousal >= 98.0
		return 4
	elseif arousal >= 80.0
		return 3
	elseif arousal >= 50.0
		return 2
	elseif arousal >= 20.0
		return 1
	endif
	return 0
EndFunction

; ---------------------------------------------------------------------------
; Temperament. On duty, with their own spouse nearby, or in public (someone
; else awake within about 15 m in the same cell, the player's party left out):
; reserved, always. OSL exhibitionists are the one exception to the public rule.
; Strangers are reserved and their arousal is a private mood. Open groups
; (settings open_races / open_factions / open_keywords) are forward even as
; strangers. Close NPCs (friend or above) weigh lusty (high appetite, or before
; rating the OSL arousal multiplier or exhibitionist) and intimate (vanilla Lover
; rank, M.A.R.A.S engaged, married or lover): both = forward, either = bold, neither =
; reserved. The settings file can force a name to "forward" (or the old
; "insatiable") or "reserved". Neither that nor the Hub's per-NPC choice makes
; anyone close: they only set how an NPC who is already close or open behaves.
; ---------------------------------------------------------------------------

int Function GetTier(Actor akActor)
	return TierFor(akActor, GetStanding(akActor))
EndFunction

int Function TierFor(Actor akActor, int aiStanding)
	; A child in the same conversation keeps everyone in it reserved.
	if IsMinor(akActor) || (MinorInTalk() && _actors && _actors.Find(akActor) >= 0)
		return TIER_RESERVED
	elseif IsOnDuty(akActor) || SpouseNearby(akActor) || PublicHushes(akActor)
		return TIER_RESERVED
	elseif aiStanding == STANDING_STRANGER
		return TIER_RESERVED
	endif
	; The Integration Hub's per-NPC choice (1 reserved, 2 bold, 3 forward) beats the rest.
	int override = StorageUtil.GetIntValue(akActor, "MLW_TemperOverride", 0)
	if override > 0
		return override - 1
	endif
	string name = akActor.GetDisplayName()
	if IsNamedForward(akActor)
		return TIER_FORWARD
	elseif JsonUtil.StringListHas(SETTINGS_FILE, "reserved", name)
		return TIER_RESERVED
	endif
	if aiStanding == STANDING_OPEN
		return TIER_FORWARD
	endif
	; ... then its default for close NPCs, unless that is Auto (0).
	GlobalVariable defaultTier = Game.GetFormFromFile(0x000802, HUB_PLUGIN) as GlobalVariable
	if defaultTier && defaultTier.GetValueInt() > 0
		return defaultTier.GetValueInt() - 1
	endif
	bool lusty = IsLusty(akActor)
	bool intimate = IsIntimate(akActor)
	if lusty && intimate
		return TIER_FORWARD
	elseif lusty || intimate
		return TIER_BOLD
	endif
	return TIER_RESERVED
EndFunction

bool Function IsNamedForward(Actor akActor)
	string name = akActor.GetDisplayName()
	return JsonUtil.StringListHas(SETTINGS_FILE, "forward", name) || JsonUtil.StringListHas(SETTINGS_FILE, "insatiable", name)
EndFunction

; Closeness is earned: friend or above, a follower or the Relationships module's
; say. Temperament never makes anyone close. An open group counts only while off duty.
int Function GetStanding(Actor akActor)
	if IsMinor(akActor)
		return STANDING_STRANGER
	elseif IsClose(akActor)
		return STANDING_CLOSE
	elseif IsOpen(akActor) && !IsOnDuty(akActor)
		return STANDING_OPEN
	endif
	return STANDING_STRANGER
EndFunction

; Guards and the listed duty factions (soldiers, knights, Thalmor) are on duty
; unless they travel with the player.
bool Function IsOnDuty(Actor akActor)
	int flag = StorageUtil.GetIntValue(akActor, KEY_ON_DUTY, 0)
	if flag != 0
		return flag > 0
	endif
	if akActor.IsPlayerTeammate()
		return false
	endif
	return akActor.IsGuard() || InListedFaction(akActor, "duty_factions")
EndFunction

; Their own living spouse (vanilla Spouse association) close by.
bool Function SpouseNearby(Actor akActor)
	Actor partner = SpouseOf(akActor)
	return partner && !partner.IsDead() && partner.Is3DLoaded() && partner.GetDistance(akActor) <= SpouseRadius
EndFunction

; In public everyone keeps it private, except an NPC OSL Aroused marks as an exhibitionist (settings
; "exhibitionists_in_public", 1 by default): a crowd does not hush them. Duty and a spouse nearby still do (TierFor).
; akAlso: one more person who does not count as a bystander (the other half of a couple).
bool Function PublicHushes(Actor akActor, Actor akAlso = None)
	if IsExhibitionist(akActor) && JsonUtil.GetIntValue(SETTINGS_FILE, "exhibitionists_in_public", 1) != 0
		return false
	endif
	return InPublic(akActor, akAlso)
EndFunction

bool Function IsExhibitionist(Actor akActor)
	return OSLLoaded() && OSLArousedNative.IsActorExhibitionist(akActor)
EndFunction

; Public: another living, awake person in the same cell within public_radius who could see them. The player and
; the player's party do not count; other people in the conversation do, except akAlso.
bool Function InPublic(Actor akActor, Actor akAlso = None)
	float radius = JsonUtil.GetFloatValue(SETTINGS_FILE, "public_radius", PublicRadius)
	if radius <= 0.0
		return false
	endif
	; One native search for the people within the radius (form type 62 = placed actor), usually none to a few.
	ObjectReference[] near = PO3_SKSEFunctions.FindAllReferencesOfFormType(akActor, 62, radius)
	if !near || near.Length == 0
		return false
	endif
	Cell here = akActor.GetParentCell()
	Actor player = Game.GetPlayer()
	; Only people count (ActorTypeNPC), not animals or creatures.
	Keyword npcType = Game.GetFormFromFile(0x013794, "Skyrim.esm") as Keyword
	int i = near.Length
	while i > 0
		i -= 1
		Actor other = near[i] as Actor
		if other && other != akActor && other != player && other != akAlso && other.HasKeyword(npcType) && !other.IsDisabled() && !other.IsDead() && !other.IsPlayerTeammate() && other.GetSleepState() != 3 && other.GetParentCell() == here
			return true
		endif
	endwhile
	return false
EndFunction

; The spouse's base record comes from the Spouse relationship (one native call; unmarried NPCs stop there). Cell
; scans miss persistent NPCs such as Alvor and Sigrid, so the spouse's reference is found among the loaded actors
; and remembered once found.
Actor Function SpouseOf(Actor akActor)
	Form known = StorageUtil.GetFormValue(akActor, "MantellaOSLA_Spouse")
	if known
		return known as Actor
	endif
	AssociationType spouse = Game.GetFormFromFile(0x0142CA, "Skyrim.esm") as AssociationType
	ActorBase[] partners = PO3_SKSEFunctions.GetRelationships(akActor.GetActorBase(), spouse)
	if !spouse || !partners || partners.Length == 0
		return None
	endif
	; A spouse not found among the loaded actors is not searched for again for one game hour (the scan is slow and
	; GetTier asks on every check). A clock set back starts the search over.
	float now = Utility.GetCurrentGameTime()
	float missed = StorageUtil.GetFloatValue(akActor, "MantellaOSLA_SpouseMiss", -1.0)
	if missed >= 0.0 && now >= missed && now - missed < 1.0 / 24.0
		return None
	endif
	Actor[] loaded = PO3_SKSEFunctions.GetActorsByProcessingLevel(0)
	int i = loaded.Length
	while i > 0
		i -= 1
		Actor other = loaded[i]
		if other && other != akActor && partners.Find(other.GetActorBase()) >= 0
			StorageUtil.SetFormValue(akActor, "MantellaOSLA_Spouse", other)
			StorageUtil.UnsetFloatValue(akActor, "MantellaOSLA_SpouseMiss")
			return other
		endif
	endWhile
	StorageUtil.SetFloatValue(akActor, "MantellaOSLA_SpouseMiss", now)
	return None
EndFunction

; Open groups, for NPCs whose nature is to be forward with anyone (succubi,
; courtesans). Races by name or form, factions by form, keywords by EditorID or form.
bool Function IsOpen(Actor akActor)
	Race actorRace = akActor.GetRace()
	int i = JsonUtil.StringListCount(SETTINGS_FILE, "open_races")
	while i > 0
		i -= 1
		string entry = JsonUtil.StringListGet(SETTINGS_FILE, "open_races", i)
		if actorRace && (entry == actorRace.GetName() || ResolveForm(entry) == actorRace)
			return true
		endif
	endWhile
	if InListedFaction(akActor, "open_factions")
		return true
	endif
	i = JsonUtil.StringListCount(SETTINGS_FILE, "open_keywords")
	while i > 0
		i -= 1
		string entry = JsonUtil.StringListGet(SETTINGS_FILE, "open_keywords", i)
		Keyword kw = ResolveForm(entry) as Keyword
		if !kw
			kw = Keyword.GetKeyword(entry)
		endif
		if kw && (akActor.HasKeyword(kw) || (actorRace && actorRace.HasKeyword(kw)))
			return true
		endif
	endWhile
	return false
EndFunction

bool Function InListedFaction(Actor akActor, string asList)
	Form[] facs = ListedFactions(asList)
	int i = facs.Length
	while i > 0
		i -= 1
		if facs[i] && akActor.IsInFaction(facs[i] as Faction)
			return true
		endif
	endWhile
	return false
EndFunction

; The factions of a settings list, resolved once and again only when the list's text changes (resolving asks the game
; for each plugin and form, many calls per entry).
string _dutySig = "-"
Form[] _dutyFacs
string _openSig = "-"
Form[] _openFacs

Form[] Function ListedFactions(string asList)
	int count = JsonUtil.StringListCount(SETTINGS_FILE, asList)
	string sig = count + ":"
	int i = 0
	while i < count
		sig += JsonUtil.StringListGet(SETTINGS_FILE, asList, i) + ";"
		i += 1
	endWhile
	if asList == "duty_factions" && sig == _dutySig && _dutyFacs
		return _dutyFacs
	elseif asList == "open_factions" && sig == _openSig && _openFacs
		return _openFacs
	endif
	Form[] facs = Utility.CreateFormArray(count)
	i = 0
	while i < count && i < 128
		facs[i] = ResolveForm(JsonUtil.StringListGet(SETTINGS_FILE, asList, i)) as Faction
		i += 1
	endWhile
	if asList == "duty_factions"
		_dutySig = sig
		_dutyFacs = facs
	elseif asList == "open_factions"
		_openSig = sig
		_openFacs = facs
	endif
	return facs
EndFunction

; "0x00C90C|Some Mod.esp" (the plugin's own FormID, written the way PapyrusUtil
; writes forms) -> the form; None when the entry is no form or the plugin is not loaded.
Form Function ResolveForm(string asEntry)
	int bar = StringUtil.Find(asEntry, "|")
	if bar <= 0
		return None
	endif
	string plugin = StringUtil.Substring(asEntry, bar + 1)
	int lightIndex = Game.GetLightModByName(plugin)
	if Game.GetModByName(plugin) == 255 && (lightIndex < 0 || lightIndex >= 4096)
		return None
	endif
	return Game.GetFormFromFile(ParseHex(StringUtil.Substring(asEntry, 0, bar)), plugin)
EndFunction

; "0x00C90C" or "00C90C" -> 51468. Stops at the first character that is not a hex digit.
int Function ParseHex(string asText)
	; Upper and lower case both map to their value, whether Find matches case or not.
	string digits = "0123456789abcdef0123456789ABCDEF"
	int textLength = StringUtil.GetLength(asText)
	int i = 0
	if textLength >= 2 && StringUtil.Substring(asText, 0, 2) == "0x"
		i = 2
	endif
	int value = 0
	while i < textLength
		int digit = StringUtil.Find(digits, StringUtil.GetNthChar(asText, i))
		if digit < 0
			return value
		endif
		value = value * 16 + digit % 16
		i += 1
	endWhile
	return value
EndFunction

; OSL libido is one value shared by every NPC, so it cannot tell NPCs apart.
; The arousal multiplier and the exhibitionist flag are per NPC.
bool Function IsLusty(Actor akActor)
	; The hub's setup can tell Auto to ignore the appetite rating and use OSL values only.
	GlobalVariable source = Game.GetFormFromFile(0x000803, HUB_PLUGIN) as GlobalVariable
	int appetite = 0
	if !source || source.GetValueInt() == 0
		appetite = GetAppetite(akActor)
	endif
	if appetite > 0
		return appetite >= JsonUtil.GetIntValue(SETTINGS_FILE, "lusty_appetite", 15)
	endif
	if !OSLLoaded()
		return false
	endif
	float threshold = JsonUtil.GetFloatValue(SETTINGS_FILE, "multiplier_threshold", 1.5)
	return OSLArousedNative.GetArousalMultiplier(akActor) >= threshold || IsExhibitionist(akActor)
EndFunction

; Friend or above (vanilla rank 1+), a follower, the Relationships module's close
; status, or engaged/married/lover.
bool Function IsClose(Actor akActor)
	if IsMinor(akActor)
		return false
	endif
	if akActor.GetRelationshipRank(Game.GetPlayer()) >= 1 || akActor.IsPlayerTeammate()
		return true
	endif
	if RelationshipsLoaded() && StorageUtil.GetIntValue(akActor, KEY_RELATIONSHIPS_CLOSE, 0) > 0
		return true
	endif
	return IsIntimate(akActor)
EndFunction

; Without OSL Aroused there is no arousal to read: no checks run and no lines are sent.
bool Function OSLLoaded()
	return PluginLoaded("OSLAroused.esp")
EndFunction

; MRB_Close is only cleared by the Relationships module, so it is trusted only while that module is installed.
bool Function RelationshipsLoaded()
	return PluginLoaded(RELATIONSHIPS_PLUGIN)
EndFunction

; A full plugin (255 = not loaded) or a light one (65535 = not loaded) of this name is loaded.
bool Function PluginLoaded(string asPlugin)
	return Game.GetModByName(asPlugin) != 255 || Game.GetLightModByName(asPlugin) != 65535
EndFunction

; The same test as the Hub's "intimate" action gate. With the Integration Hub its Intimacy setting and per-NPC choice
; decide first (HubIntimacy). Otherwise, or on the Hub's Lovers only with no choice for this NPC: a lover (vanilla Lover
; rank, M.A.R.A.S engaged, married or lover, the Relationships module's dating or closer), an open group off duty, or
; the player's own "Always willing" for this NPC (StorageUtil MLW_Intimate = 1, set with the Hub's hotkey). Never a child.
bool Function AllowsIntimacy(Actor akActor)
	if IsMinor(akActor)
		return false
	endif
	int hub = HubIntimacy(akActor)
	if hub >= 0
		return hub == 1
	endif
	if StorageUtil.GetIntValue(akActor, KEY_INTIMATE, 0) == 1 || IsIntimate(akActor)
		return true
	endif
	if RelationshipsLoaded() && StorageUtil.GetIntValue(akActor, KEY_RELATIONSHIPS_CLOSE, 0) > 0
		return true
	endif
	return IsOpen(akActor) && !IsOnDuty(akActor)
EndFunction

; The Integration Hub's say, read without naming any Hub script so this module needs no Hub: its Intimacy setting
; (global MLW_IntimacyCheck: 0 Lovers only, 1 or an older 2 NPC decides), its Characters page flags (npc_flags.json)
; and the hotkey's Always willing (MLW_Intimate). 0 no: Intimacy: never, which nothing overrides. 1 yes: Always willing,
; an absolute command in force (as the Hub's IntimateValue), or NPC decides (they say yes or no in the talk).
; -1 the Hub does not decide: no Hub, or Lovers only with no choice for this NPC. The caller rules out children first.
int Function HubIntimacy(Actor akActor)
	GlobalVariable mode = Game.GetFormFromFile(0x00080E, HUB_PLUGIN) as GlobalVariable
	if !mode
		return -1
	endif
	string name = akActor.GetDisplayName()
	if JsonUtil.GetIntValue(HUB_FLAGS, name + "|never_intimate", 0) == 1
		return 0
	endif
	if StorageUtil.GetIntValue(akActor, KEY_INTIMATE, 0) == 1 || JsonUtil.GetIntValue(HUB_FLAGS, name + "|bypass_intimacy", 0) == 1
		return 1
	endif
	if StorageUtil.GetFloatValue(akActor, "MLW_CommandUntil", 0.0) > Utility.GetCurrentGameTime() && JsonUtil.GetIntValue(HUB_FLAGS, name + "|ignore_commands", 0) != 1
		return 1
	endif
	if mode.GetValueInt() != 0
		return 1
	endif
	return -1
EndFunction

; Vanilla Lover rank, or M.A.R.A.S engaged, married or lover.
bool Function IsIntimate(Actor akActor)
	Actor player = Game.GetPlayer()
	if akActor.GetRelationshipRank(player) >= 4
		return true
	endif
	if PluginLoaded("TT_MARAS.esp")
		return MantellaOSLA_MARAS.IsIntimateStatus(akActor)
	endif
	return false
EndFunction

; ---------------------------------------------------------------------------
; Appetite: a fixed rating, this session's need (raised by long peaks), and a
; climax count that drains by the full rating every recovery_days game days.
; ---------------------------------------------------------------------------

; 0 = not rated yet. A settings override ("int": {"appetite_<Name>": n}) wins.
int Function GetAppetite(Actor akActor)
	int value = JsonUtil.GetIntValue(SETTINGS_FILE, "appetite_" + akActor.GetDisplayName(), 0)
	if value <= 0
		value = StorageUtil.GetIntValue(akActor, KEY_APPETITE, 0)
	endif
	if value > MaxAppetite
		value = MaxAppetite
	endif
	return value
EndFunction

float Function GetNeed(Actor akActor)
	float appetite = GetAppetite(akActor) as float
	float need = StorageUtil.GetFloatValue(akActor, KEY_NEED, 0.0)
	if need < appetite
		need = appetite
	endif
	return need
EndFunction

; Current count after draining for the time since the last change.
float Function GetClimaxes(Actor akActor)
	float count = StorageUtil.GetFloatValue(akActor, KEY_CLIMAXES, 0.0)
	if count <= 0.0
		; No climaxes to drain: a need raised by a peak that has since ended goes back to the plain rating.
		if StorageUtil.GetFloatValue(akActor, KEY_PEAK_SINCE, 0.0) <= 0.0
			StorageUtil.UnsetFloatValue(akActor, KEY_NEED)
		endif
		return 0.0
	endif
	float now = Utility.GetCurrentGameTime()
	float last = StorageUtil.GetFloatValue(akActor, KEY_CLIMAX_TIME, now)
	if now < last
		; The game clock was set back: no drain (a negative one would raise the count); recovery counts from now.
		last = now
	endif
	float days = RecoveryDays()
	int rate = GetAppetite(akActor)
	if rate <= 0
		rate = UnratedAppetite
	endif
	count -= (rate as float) * (now - last) / days
	if count <= 0.0
		; Fully recovered: back to the plain rating.
		StorageUtil.UnsetFloatValue(akActor, KEY_CLIMAXES)
		StorageUtil.UnsetFloatValue(akActor, KEY_CLIMAX_TIME)
		StorageUtil.UnsetFloatValue(akActor, KEY_NEED)
		return 0.0
	endif
	StorageUtil.SetFloatValue(akActor, KEY_CLIMAXES, count)
	StorageUtil.SetFloatValue(akActor, KEY_CLIMAX_TIME, now)
	return count
EndFunction

; abCap: story climaxes stop one past the overwhelm limit, so a big number cannot keep her overwhelmed for weeks.
Function AddClimaxes(Actor akActor, int aiCount, bool abCap = false)
	; Climax events for the same NPC can interleave: wait for the other one (at most 5 s).
	int tries = 0
	while _climaxLock && tries < 50
		Utility.Wait(0.1)
		tries += 1
	endWhile
	_climaxLock = true
	float before = GetClimaxes(akActor)
	float count = before + (aiCount as float)
	if abCap
		float cap = (OverwhelmLimit(akActor) + 1) as float
		if before > cap
			count = before
		elseif count > cap
			count = cap
		endif
	endif
	StorageUtil.SetFloatValue(akActor, KEY_CLIMAXES, count)
	StorageUtil.SetFloatValue(akActor, KEY_CLIMAX_TIME, Utility.GetCurrentGameTime())
	_climaxLock = false
EndFunction

; The count drains a little between any two events, so it is compared and shown rounded.
int Function WholeClimaxes(Actor akActor)
	return Math.Floor(GetClimaxes(akActor) + 0.5)
EndFunction

bool Function IsSatisfied(Actor akActor)
	return StorageUtil.GetIntValue(akActor, KEY_SATISFIED, 0) == 1
EndFunction

bool Function IsOverwhelmed(Actor akActor)
	return StorageUtil.GetIntValue(akActor, KEY_OVERWHELMED, 0) == 1
EndFunction

; Climaxes at which she is overwhelmed: overwhelm_ratio (1.5) times the need.
int Function OverwhelmLimit(Actor akActor)
	return Math.Ceiling(GetNeed(akActor) * JsonUtil.GetFloatValue(SETTINGS_FILE, "overwhelm_ratio", 1.5))
EndFunction

; recovery_days (game days in which the count drains by the full rating; 1 by default).
float Function RecoveryDays()
	float days = JsonUtil.GetFloatValue(SETTINGS_FILE, "recovery_days", 1.0)
	if days <= 0.0
		days = 1.0
	endif
	return days
EndFunction

; How long satisfied lasts, in game days: one recovery period at appetite 10, twice that at 5 or less, half at 20 or more.
float Function SatisfiedDays(Actor akActor)
	float scale = 1.0
	int appetite = GetAppetite(akActor)
	if appetite > 0
		scale = 10.0 / (appetite as float)
	endif
	if scale < 0.5
		scale = 0.5
	elseif scale > 2.0
		scale = 2.0
	endif
	return RecoveryDays() * scale
EndFunction

; Flips the satisfied and overwhelmed flags when the count crosses the need or
; the overwhelm limit. Returns the line to send when one was just reached, else "".
string Function UpdateSatisfied(Actor akActor)
	if GetAppetite(akActor) <= 0
		return ""
	endif
	int count = WholeClimaxes(akActor)
	int need = Math.Ceiling(GetNeed(akActor))
	int limit = OverwhelmLimit(akActor)
	bool was = IsSatisfied(akActor)
	bool wasOver = IsOverwhelmed(akActor)
	string line = ""
	float now = Utility.GetCurrentGameTime()
	if count >= need && !was
		StorageUtil.SetIntValue(akActor, KEY_SATISFIED, 1)
		StorageUtil.SetFloatValue(akActor, KEY_SATISFIED_UNTIL, now + SatisfiedDays(akActor))
		SetArousalNow(akActor, 0.0)
		StorageUtil.UnsetFloatValue(akActor, KEY_PEAK_SINCE)
		StorageUtil.UnsetIntValue(akActor, KEY_PEAK_RAISES)
		line = akActor.GetDisplayName() + " is completely satisfied for now."
	elseif count >= need && was
		; Satisfied again after the time ran out (the flag was never cleared, the count stayed up): a new time.
		; A time still running is not extended.
		if now >= StorageUtil.GetFloatValue(akActor, KEY_SATISFIED_UNTIL, 0.0)
			StorageUtil.SetFloatValue(akActor, KEY_SATISFIED_UNTIL, now + SatisfiedDays(akActor))
		endif
	elseif count < need && was
		; Satisfied lasts until its time is up, even once the count has drained below the need. Saves from before
		; the time existed read 0: the old rule.
		float untilTime = StorageUtil.GetFloatValue(akActor, KEY_SATISFIED_UNTIL, 0.0)
		if untilTime - now > RecoveryDays() * 2.0
			; The game clock was set back: the time starts over from now.
			untilTime = now + SatisfiedDays(akActor)
			StorageUtil.SetFloatValue(akActor, KEY_SATISFIED_UNTIL, untilTime)
		endif
		if now >= untilTime
			StorageUtil.UnsetIntValue(akActor, KEY_SATISFIED)
			StorageUtil.UnsetFloatValue(akActor, KEY_SATISFIED_UNTIL)
		endif
	endif
	if count >= limit && !wasOver
		StorageUtil.SetIntValue(akActor, KEY_OVERWHELMED, 1)
		string name = akActor.GetDisplayName()
		line = name + " has climaxed " + count + " times, far past the " + need + " that satisfies " + Objective(akActor) + "; " + name + " is overwhelmed and keeps begging the player to stop and let " + Objective(akActor) + " rest."
	elseif count < limit && wasOver
		StorageUtil.UnsetIntValue(akActor, KEY_OVERWHELMED)
	endif
	return line
EndFunction

; Every peak_minutes at 100 raises this session's need by peak_raise of the
; rating (rounded up, at least 1), up to double the rating.
Function ApplyPeakRaises(Actor akActor)
	int appetite = GetAppetite(akActor)
	if appetite <= 0
		return
	endif
	float minutes = JsonUtil.GetFloatValue(SETTINGS_FILE, "peak_minutes", 5.0)
	if minutes <= 0.0
		return
	endif
	int due = Math.Floor(PeakRealMinutes(akActor) / minutes)
	int applied = StorageUtil.GetIntValue(akActor, KEY_PEAK_RAISES, 0)
	if due <= applied
		return
	endif
	int step = Math.Ceiling((appetite as float) * JsonUtil.GetFloatValue(SETTINGS_FILE, "peak_raise", 0.2))
	if step < 1
		step = 1
	endif
	float need = GetNeed(akActor) + ((due - applied) * step) as float
	float cap = (appetite * 2) as float
	if need > cap
		need = cap
	endif
	StorageUtil.SetFloatValue(akActor, KEY_NEED, need)
	StorageUtil.SetIntValue(akActor, KEY_PEAK_RAISES, due)
EndFunction

string Function ProgressText(Actor akActor)
	int need = Math.Ceiling(GetNeed(akActor))
	int count = WholeClimaxes(akActor)
	; Papyrus shares one copy of strings that differ only in case, so a capitalised
	; pronoun can come out lowercase; start the sentence with the name instead.
	string name = akActor.GetDisplayName()
	if count <= 0
		return " Right now it would take about " + need + " climaxes to satisfy " + Objective(akActor) + "."
	elseif count == 1
		return " " + name + " has climaxed once so far; it would take about " + need + " to satisfy " + Objective(akActor) + "."
	endif
	return " " + name + " has climaxed " + count + " times so far; it would take about " + need + " to satisfy " + Objective(akActor) + "."
EndFunction

; ---------------------------------------------------------------------------
; Peak timer
; ---------------------------------------------------------------------------

Function UpdatePeak(Actor akActor, int band)
	if band == 4
		if StorageUtil.GetFloatValue(akActor, KEY_PEAK_SINCE, 0.0) <= 0.0
			StorageUtil.SetFloatValue(akActor, KEY_PEAK_SINCE, Utility.GetCurrentGameTime())
		endif
	else
		StorageUtil.UnsetFloatValue(akActor, KEY_PEAK_SINCE)
		StorageUtil.UnsetIntValue(akActor, KEY_PEAK_RAISES)
	endif
EndFunction

; Real minutes spent at 100, from game time and the timescale.
float Function PeakRealMinutes(Actor akActor)
	float since = StorageUtil.GetFloatValue(akActor, KEY_PEAK_SINCE, 0.0)
	if since <= 0.0
		return 0.0
	endif
	float timescale = 20.0
	GlobalVariable timescaleGlobal = Game.GetFormFromFile(0x00003A, "Skyrim.esm") as GlobalVariable
	if timescaleGlobal && timescaleGlobal.GetValue() > 0.0
		timescale = timescaleGlobal.GetValue()
	endif
	float now = Utility.GetCurrentGameTime()
	if now < since
		; The game clock was set back: the time at 100 counts from now.
		StorageUtil.SetFloatValue(akActor, KEY_PEAK_SINCE, now)
		StorageUtil.UnsetIntValue(akActor, KEY_PEAK_RAISES)
		return 0.0
	endif
	return (now - since) * 1440.0 / timescale
EndFunction

; The "right here, right now" line, once per conversation, for forward NPCs
; who have been at 100 long enough and are not yet satisfied.
string Function PeakLongLine(int slot)
	Actor npc = _actors[slot]
	if _tiers[slot] != TIER_FORWARD || _bands[slot] != 4 || _peakLongSent[slot] || IsSatisfied(npc)
		return ""
	endif
	float minutes = JsonUtil.GetFloatValue(SETTINGS_FILE, "peak_minutes", 5.0)
	if PeakRealMinutes(npc) < minutes
		return ""
	endif
	_peakLongSent[slot] = true
	; The hub's "Never force-start a scene" (default on): she begs, but leaves it to the player.
	GlobalVariable neverForce = Game.GetFormFromFile(0x000804, HUB_PLUGIN) as GlobalVariable
	if !neverForce || neverForce.GetValueInt() == 1
		return npc.GetDisplayName() + " has been at peak arousal for a long while and can't hold back any more; " + Pronoun(npc) + " begs the player for sex right here, right now, but does not start anything without the player's yes."
	endif
	return npc.GetDisplayName() + " has been at peak arousal for a long while and can't hold back any more; " + Pronoun(npc) + " insists on having sex with the player right here, right now."
EndFunction

; ---------------------------------------------------------------------------
; Lines
; ---------------------------------------------------------------------------

; The leveled base: a templated NPC's sex comes from the template.
bool Function IsFemale(Actor akActor)
	return akActor.GetLeveledActorBase().GetSex() == 1
EndFunction

string Function Pronoun(Actor akActor)
	if IsFemale(akActor)
		return "she"
	endif
	return "he"
EndFunction

string Function Objective(Actor akActor)
	if IsFemale(akActor)
		return "her"
	endif
	return "him"
EndFunction


; The player's own level. Calm is only mentioned when it follows a higher level.
string Function Describe(Actor akActor, int band, int aiOldBand)
	string name = akActor.GetDisplayName()
	if band >= 3
		return name + " is intensely aroused."
	elseif band == 2
		return name + " seems noticeably aroused."
	elseif band == 1
		return name + " looks a little flushed."
	elseif aiOldBand >= 1
		return name + " has calmed down."
	endif
	return ""
EndFunction

; A stranger's level: a private mood, never aimed at the player. Nothing below noticeably aroused.
string Function PrivateMood(Actor akActor, int band, int aiOldBand)
	string name = akActor.GetDisplayName()
	if band >= 3
		return name + " is in a strongly sensual mood today, a private feeling not about anyone here; " + Pronoun(akActor) + " keeps it to " + Reflexive(akActor) + " and acts as usual."
	elseif band == 2
		return name + " is in a warm, restless mood today, a private feeling not about anyone here; " + Pronoun(akActor) + " keeps it to " + Reflexive(akActor) + "."
	elseif aiOldBand >= 2
		return name + "'s restless mood has passed."
	endif
	return ""
EndFunction

; An NPC's level, phrased by temperament. A stranger (not close, not in an open group) gets no line: a private mood
; sent to every stranger read as the same template for several people in a row (live test), and it is none of the
; talk's business. PrivateMood is kept for a later, rarer use.
string Function DescribeNpc(Actor akActor, int band, int tier, int aiStanding, int aiOldBand)
	string name = akActor.GetDisplayName()
	string p = Pronoun(akActor)
	if aiStanding == STANDING_STRANGER  ; satisfied or not: a stranger's sexual state is none of the talk's business
		return ""
	elseif band == 0  ; calm is only mentioned when it follows a higher level
		if aiOldBand >= 1
			return name + " has calmed down."
		endif
		return ""
	elseif band == 1
		return name + " looks a little flushed."
	elseif IsSatisfied(akActor)
		return name + " is still a little aroused, but satisfied for now and in no hurry."
	elseif tier == TIER_RESERVED
		if band == 2
			return name + " seems noticeably aroused, though " + p + " keeps it to " + Reflexive(akActor) + "."
		endif
		return name + " is intensely aroused; " + p + " lets it show and drops a hint or two, but won't make the first move."
	elseif band == 2
		return name + " is noticeably aroused and doesn't hide it; " + p + " may bring it up openly."
	elseif band == 3
		return name + " is intensely aroused and is actively trying to get the player into bed."
	endif
	return name + "'s arousal is at its peak; " + p + " asks the player directly for sex, but accepts a refusal."
EndFunction

string Function Reflexive(Actor akActor)
	if IsFemale(akActor)
		return "herself"
	endif
	return "himself"
EndFunction

Function SendLine(string text)
	if text == "" || MinorInTalk()
		return
	endif
	int handle = ModEvent.Create(EVENT_ADD_EVENT)
	if handle
		ModEvent.PushString(handle, text)
		ModEvent.Send(handle)
	endif
EndFunction

Function ClearTracked()
	AllocateTracked()
	Actor[] old = new Actor[10]
	int i = 0
	while i < MaxTracked
		old[i] = _actors[i]
		_actors[i] = None
		_bands[i] = -1
		_tiers[i] = TIER_RESERVED
		_peakLongSent[i] = false
		_rateAsked[i] = false
		_standing[i] = STANDING_STRANGER
		_minors[i] = None
		_causes[i] = ""
		_blockSent[i] = ""
		i += 1
	endWhile
	_couplesSent = ""
	_playerBand = -1
	; The peak timer counts within one talk; left over, the next talk would see days at 100.
	i = 0
	while i < MaxTracked
		if old[i]
			StorageUtil.UnsetFloatValue(old[i], KEY_PEAK_SINCE)
			StorageUtil.UnsetIntValue(old[i], KEY_PEAK_RAISES)
		endif
		i += 1
	endWhile
EndFunction

; The player's own level goes only to NPCs who know the player well (close or
; open), never to strangers. With strangers in the group it says who notices.
; Waits until someone close is in the conversation.
Function UpdatePlayerLine()
	; Nothing while a child is in the talk; the band is sent once the child has left.
	if MinorInTalk() || !OSLLoaded()
		return
	endif
	Actor player = Game.GetPlayer()
	int band = GetBand(player)
	if band == _playerBand
		return
	endif
	int aware = 0
	bool strangers = false
	int i = 0
	while i < MaxTracked
		if _actors[i]
			if _standing[i] == STANDING_STRANGER
				strangers = true
			else
				aware += 1
			endif
		endif
		i += 1
	endWhile
	if aware == 0
		return
	endif
	int oldBand = _playerBand
	_playerBand = band
	string line = Describe(player, band, oldBand)
	if line == ""
		return
	endif
	if strangers
		string names = AwareNames(aware)
		if aware == 1
			line += " Only " + names + " knows the player well enough to notice."
		else
			line += " Only " + names + " know the player well enough to notice."
		endif
	endif
	SendLine(line)
EndFunction

; The names of the tracked NPCs who are not strangers, as "A", "A and B" or "A, B and C"; aiAware: how many there are.
string Function AwareNames(int aiAware)
	string names = ""
	int added = 0
	int i = 0
	while i < MaxTracked
		if _actors[i] && _standing[i] != STANDING_STRANGER
			if added > 0
				if added == aiAware - 1
					names += " and "
				else
					names += ", "
				endif
			endif
			names += _actors[i].GetDisplayName()
			added += 1
		endif
		i += 1
	endWhile
	return names
EndFunction

; ---------------------------------------------------------------------------
; Conversation events
; ---------------------------------------------------------------------------

Event OnMantellaStarted()
	TimingRow("OnMantellaStarted_start")
	; Saves made before the actions existed only registered the conversation events in OnInit.
	RegisterEvents()
	; The faction lists are resolved again once per talk, so a faction from a mod installed mid-playthrough is found.
	_dutySig = "-"
	_openSig = "-"
	AllocateTracked()
	if !_inConversation
		ClearTracked()
		_inConversation = true
	endif
	UpdatePlayerLine()
	if OSLLoaded()
		RegisterForSingleUpdate(CheckInterval)
	endif
	TimingRow("OnMantellaStarted_end")
EndEvent

; Speed testing (off by default): one stage-time row for this script.
Function TimingRow(string asStage)
	if StorageUtil.GetIntValue(None, "MLW_TimingOn", 0) == 1
		MiscUtil.WriteToFile("Data/SKSE/Plugins/StorageUtilData/MantellaLivingWorld/timing_game.csv", StorageUtil.GetIntValue(None, "MLW_TimingTalk", 0) + "," + Utility.GetCurrentRealTime() + ",MantellaOSLA_Main," + asStage + ",\n", true, false)
	endif
EndFunction

Event OnMantellaEnded()
	_inConversation = false
	UnregisterForUpdate()
	ClearTracked()
EndEvent

Event OnMantellaNpcAdded(Form akForm)
	Actor npc = akForm as Actor
	if !npc || npc == Game.GetPlayer()
		return
	endif
	AllocateTracked()
	if !_inConversation
		ClearTracked()
		_inConversation = true
		if OSLLoaded()
			RegisterForSingleUpdate(CheckInterval)
		endif
	else
		DropLeftovers()  ; an earlier talk whose Ended never came: its people and children are not in this one
	endif
	if _actors.Find(npc) >= 0
		return
	endif
	if IsMinor(npc)
		if _minors.Find(npc) < 0
			bool first = !MinorInTalk()
			int free = _minors.Find(None)
			if free >= 0
				_minors[free] = npc
			endif
			if first
				OnMinorJoined()
			endif
		endif
		bool minorChanged = StorageUtil.GetIntValue(npc, KEY_IS_CLOSE, -99) != STANDING_STRANGER
		StorageUtil.SetIntValue(npc, KEY_IS_CLOSE, STANDING_STRANGER)
		PublishTier(npc, TIER_RESERVED)
		if minorChanged  ; the Hub rewrites the file only when what it reads from here changed
			RefreshLivingWorldNpc(npc)
		endif
		return
	endif
	int slot = _actors.Find(None)
	if slot < 0
		return
	endif
	_actors[slot] = npc
	_bands[slot] = -1
	; A peak timer left from an earlier talk (or from outside one) starts over with this talk.
	StorageUtil.UnsetFloatValue(npc, KEY_PEAK_SINCE)
	StorageUtil.UnsetIntValue(npc, KEY_PEAK_RAISES)
	_standing[slot] = GetStanding(npc)
	_tiers[slot] = TierFor(npc, _standing[slot])
	PublishTier(npc, _tiers[slot])
	bool changed = StorageUtil.GetIntValue(npc, KEY_IS_CLOSE, -99) != _standing[slot]
	StorageUtil.SetIntValue(npc, KEY_IS_CLOSE, _standing[slot])
	if changed  ; the Hub rewrites the file only when what it reads from here changed
		; Standing and tier were just worked out: this script's own handler skips that one refresh.
		_selfRefreshNpc = npc
		_selfRefreshAt = Utility.GetCurrentRealTime()
		RefreshLivingWorldNpc(npc)
	endif
	_peakLongSent[slot] = false
	_rateAsked[slot] = false
	_causes[slot] = ""
	_blockSent[slot] = ""
	CheckSlot(slot)
	UpdatePlayerLine()
EndEvent

; Slots and children of actors no longer in Mantella's running talk.
Function DropLeftovers()
	; Mantella puts everyone in its running talk in this faction and takes them out when it ends
	Faction talk = Game.GetFormFromFile(0x06FE24, "Mantella.esp") as Faction  ; MantellaConversationParticipantsFaction
	if !talk
		return
	endif
	int i = _actors.Length
	while i > 0
		i -= 1
		if _actors[i] && !_actors[i].IsInFaction(talk)
			_actors[i] = None
			_bands[i] = -1
		endif
	endWhile
	bool hadMinor = MinorInTalk()
	i = _minors.Length
	while i > 0
		i -= 1
		if _minors[i] && !_minors[i].IsInFaction(talk)
			_minors[i] = None
		endif
	endWhile
	if hadMinor && !MinorInTalk()
		OnLastMinorLeft()
	endif
EndFunction

Event OnMantellaNpcRemoved(Form akForm)
	Actor npc = akForm as Actor
	if !npc || !_actors
		return
	endif
	int slot = _actors.Find(npc)
	if slot >= 0
		_actors[slot] = None
		_bands[slot] = -1
	endif
	if _minors
		int minorSlot = _minors.Find(npc)
		if minorSlot >= 0
			_minors[minorSlot] = None
			if !MinorInTalk()
				OnLastMinorLeft()
			endif
		endif
	endif
EndEvent

Event OnArouseLegacy(Form akSpeaker)
	ShiftArousal(akSpeaker as Actor, ActionStep)
EndEvent

Event OnArouseAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	ShiftArousal(akSpeaker as Actor, ActionStep)
EndEvent

Event OnCalmLegacy(Form akSpeaker)
	ShiftArousal(akSpeaker as Actor, -ActionStep)
EndEvent

Event OnCalmAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	ShiftArousal(akSpeaker as Actor, -ActionStep)
EndEvent

; Mantella's one-time rating of the speaker's appetite. Ignored once rated.
Event OnRateAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	Actor npc = akSpeaker as Actor
	if !npc || npc == Game.GetPlayer() || GetAppetite(npc) > 0 || IsMinor(npc)
		return
	endif
	int value = SKSE_HTTP.getInt(aiArguments, "appetite", 0)
	if value <= 0
		return
	endif
	if value > MaxAppetite
		value = MaxAppetite
	endif
	StorageUtil.SetIntValue(npc, KEY_APPETITE, value)
	StorageUtil.FormListAdd(None, KEY_RATED, npc, false)
	if !_actors
		return
	endif
	int slot = _actors.Find(npc)
	if slot >= 0
		_tiers[slot] = TierFor(npc, _standing[slot])
		PublishTier(npc, _tiers[slot])
	endif
EndEvent

; Climaxes the player describes in the story.
Event OnClimaxesAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	Actor npc = akSpeaker as Actor
	; Offered only on the "intimate" gate; checked here too for installs without the Hub's action filter.
	if !npc || npc == Game.GetPlayer() || !AllowsIntimacy(npc)
		return
	endif
	int count = SKSE_HTTP.getInt(aiArguments, "count", 0)
	if count <= 0
		return
	endif
	if count > MaxStoryClimaxes
		count = MaxStoryClimaxes
	endif
	bool wasOver = IsOverwhelmed(npc)
	AddClimaxes(npc, count, true)
	RecheckActor(npc, wasOver)
EndEvent

; Climaxes another module counts (OStim Expansion's skipped scenes): form + count pushed with the event.
Event OnAddClimaxesEvent(Form akNpc, int aiCount)
	Actor npc = akNpc as Actor
	if !npc || npc == Game.GetPlayer() || IsMinor(npc) || aiCount <= 0
		return
	endif
	bool wasOver = IsOverwhelmed(npc)
	AddClimaxes(npc, aiCount)
	RecheckActor(npc, wasOver)
EndEvent

; Real OStim climaxes, for any NPC, in or out of a conversation.
Event OnOStimOrgasm(string asEventName, string asSceneID, float afThreadID, Form akSender)
	Actor npc = akSender as Actor
	if !npc || npc == Game.GetPlayer() || IsMinor(npc)
		return
	endif
	if OSLLoaded() && OSLArousedNative.IsInScene(Game.GetPlayer())
		StorageUtil.SetIntValue(npc, KEY_SCENE_PARTNER, 1)
	endif
	bool wasOver = IsOverwhelmed(npc)
	AddClimaxes(npc, 1)
	RecheckActor(npc, wasOver)
EndEvent

; Reports a change right away if the NPC is in the conversation; otherwise just
; updates the flags for later. Already overwhelmed and still climaxing: she begs again.
Function RecheckActor(Actor npc, bool abWasOverwhelmed)
	int slot = -1
	if _actors && _inConversation
		slot = _actors.Find(npc)
	endif
	if slot >= 0
		CheckSlot(slot)
		if abWasOverwhelmed && IsOverwhelmed(npc) && _standing[slot] != STANDING_STRANGER
			SendLine(npc.GetDisplayName() + " climaxed again past " + Objective(npc) + " limit and begs the player even harder to let " + Objective(npc) + " rest.")
		endif
	else
		UpdateSatisfied(npc)
	endif
EndFunction

; The Integration Hub rewrites this NPC's file for Mantella's side (how close they are), now that it is known.
Function RefreshLivingWorldNpc(Actor npc)
	int handle = ModEvent.Create("MLW_RefreshNpc")
	if handle
		ModEvent.PushForm(handle, npc)
		ModEvent.Send(handle)
	endif
EndFunction

; Changes the speaker's arousal and reports a level change right away instead of at the next check. Only an NPC
; who passes the "intimate" gate has their arousal raised by an action: the Become Aroused action is only offered to
; them, so any other raise came from a stray "Aroused:" in the text or a model that named a hidden action (and with
; the Hub's action filter off, nothing else stops it).
; OSL Aroused's OSL mode does not reset its "last checked" time on SetArousal, so the next read moves the new value
; toward the baseline for all the time since the last check again (and away from it, without limit, if the game clock
; was set back). GetArousal (with side effects) first stores the value for right now, so the set value is what is read.
Function SetArousalNow(Actor akActor, float afValue)
	if !OSLLoaded()
		return
	endif
	OSLArousedNative.GetArousal(akActor)
	OSLArousedNative.SetArousal(akActor, afValue)
EndFunction

; Returns true when the arousal was changed. While the NPC is not in the mood (MoodBlocker) a raise is smaller, not
; refused: they are reluctant, and persuasion still works.
bool Function ShiftArousal(Actor npc, float amount)
	if !npc || npc == Game.GetPlayer() || IsMinor(npc) || !OSLLoaded()
		return false
	endif
	if amount > 0.0 && !AllowsIntimacy(npc)
		return false
	endif
	if amount > 0.0
		amount = ReluctantRaise(npc, amount)
	endif
	; SetArousal instead of ModifyArousal, which scales by the actor's arousal multiplier.
	float value = OSLArousedNative.GetArousal(npc) + amount  ; GetArousal also brings OSL's stored value up to now
	if value > 100.0
		value = 100.0
	elseif value < 0.0
		value = 0.0
	endif
	OSLArousedNative.SetArousal(npc, value)
	if !_actors
		return true
	endif
	int slot = _actors.Find(npc)
	if slot >= 0
		CheckSlot(slot)
	endif
	return true
EndFunction

; Re-reads one tracked NPC and sends a line if they just became satisfied, their
; level changed or the peak timer ran out. Asks NPCs who are not strangers for a
; rating once they are aroused; a stranger's appetite is none of the conversation's business.
Function CheckSlot(int slot)
	if !OSLLoaded()
		return
	endif
	Actor npc = _actors[slot]
	bool stranger = _standing[slot] == STANDING_STRANGER
	string line = UpdateSatisfied(npc)
	if stranger  ; the satisfied flag is kept up, but a stranger's satisfied or overwhelmed line is never sent
		line = ""
	endif
	int band = GetBand(npc)
	UpdatePeak(npc, band)
	ApplyPeakRaises(npc)
	; With a child in the talk only the counts are kept up; the level is described once the child has left.
	if MinorInTalk()
		return
	endif
	string blocker = ""
	if stranger
		NoteSeenUndressed(slot)
	else
		blocker = MoodBlocker(npc)
	endif
	if line != ""
		_bands[slot] = band
	elseif blocker != ""
		line = BlockedLine(slot, band, blocker)
	elseif band != _bands[slot] || _blockSent[slot] != ""
		line = LevelLine(slot, band)
	endif
	string peakLine = ""
	if blocker == ""
		peakLine = PeakLongLine(slot)
	endif
	if peakLine != ""
		line = peakLine
	endif
	SendLine(line)
	if !stranger && band >= 2 && !_rateAsked[slot] && GetAppetite(npc) <= 0
		_rateAsked[slot] = true
		; the rating may only be the action's number: seen live, "I'm rating Sven's appetite" and "I'm rating her appetite
		; quietly as a succubus, very high." were spoken with the call; say what must not be spoken and that the talk goes on
		SendLine(npc.GetDisplayName() + "'s sexual appetite has not been rated yet. Give the rating only as the number in the RateAppetite action: never say, hint at or describe it, or mention this note; the spoken reply goes on with the talk exactly as it would without it.")
	endif
EndFunction

; The line for a level that changed, or for any level once an "in no mood" reason has passed. On a rise to noticeably
; aroused or above it says what set it off; with a rating, how many climaxes it would take.
string Function LevelLine(int slot, int band)
	Actor npc = _actors[slot]
	int oldBand = _bands[slot]
	string passed = ""
	if _blockSent[slot] != ""
		_blockSent[slot] = ""
		oldBand = -1  ; described afresh
		if _standing[slot] != STANDING_STRANGER  ; one who became a stranger mid-talk gets no line at all
			passed = npc.GetDisplayName() + "'s earlier reason for not being in the mood has passed."
		endif
	endif
	_bands[slot] = band
	string line = DescribeNpc(npc, band, _tiers[slot], _standing[slot], oldBand)
	if line == ""
		return passed
	elseif _standing[slot] != STANDING_STRANGER && band >= 2 && !IsSatisfied(npc)
		if band > oldBand
			line += CauseText(slot)
		endif
		if GetAppetite(npc) > 0
			line += ProgressText(npc)
		endif
	endif
	if passed != ""
		return passed + " " + line
	endif
	return line
EndFunction

; ---------------------------------------------------------------------------
; Why: what set the arousal off, and what keeps an NPC from being in the mood
; ---------------------------------------------------------------------------

; " Lydia's arousal comes from watching a couple nearby." from OSL Aroused's own explainers, read once on a rise;
; "" when none is true or the same cause was already told in this talk.
string Function CauseText(int slot)
	Actor npc = _actors[slot]
	string cause = ArousalCause(npc)
	if cause == "" || cause == _causes[slot]
		return ""
	endif
	_causes[slot] = cause
	return " " + npc.GetDisplayName() + "'s arousal comes from " + cause + "."
EndFunction

; The first of OSL Aroused's explainers that is true for the NPC, as the end of "comes from ...".
string Function ArousalCause(Actor akNpc)
	if OSLArousedNative.IsInScene(akNpc)
		return "being in an intimate scene"
	elseif OSLArousedNative.IsViewingScene(akNpc)
		return "watching a couple nearby"
	elseif OSLArousedNative.IsViewingNaked(akNpc)
		if PlayerSeenNaked(akNpc)
			return "seeing the player undressed"
		endif
		return "seeing someone undressed nearby"
	elseif OSLArousedNative.IsWearingEroticArmor(akNpc)
		return "wearing revealing clothes"
	endif
	return ""
EndFunction

; The player is naked and the NPC can see the player.
bool Function PlayerSeenNaked(Actor akNpc)
	Actor player = Game.GetPlayer()
	return OSLArousedNative.IsNaked(player) && akNpc.HasLOS(player)
EndFunction

; Why an NPC is in no mood for anything intimate right now, as the end of "<name> ...", or "" when nothing stands in
; the way. Only what anyone could see: a fight now or within combat_hours (0.5 game hours by default; a fight counts
; when this module saw the NPC in it), badly hurt (under half health), ill (a disease not in disease_ignore), or
; grieving (KEY_GRIEF_UNTIL, written by a module that knows about deaths). Settings "mood_blockers" 0 turns it off.
string Function MoodBlocker(Actor akNpc)
	if JsonUtil.GetIntValue(SETTINGS_FILE, "mood_blockers", 1) == 0
		return ""
	endif
	float now = Utility.GetCurrentGameTime()
	if akNpc.IsInCombat()
		StorageUtil.SetFloatValue(akNpc, KEY_COMBAT_AT, now)
		return "is in the middle of a fight"
	elseif SinceStamp(akNpc, KEY_COMBAT_AT, now) < JsonUtil.GetFloatValue(SETTINGS_FILE, "combat_hours", 0.5) / 24.0
		return "has just come out of a fight"
	elseif akNpc.GetActorValuePercentage("Health") < 0.5
		return "is badly hurt"
	endif
	string disease = DiseaseName(akNpc)
	if disease != ""
		return "is ill with " + disease
	endif
	float griefLeft = StorageUtil.GetFloatValue(akNpc, KEY_GRIEF_UNTIL, 0.0) - now
	if griefLeft > 0.0 && griefLeft < 30.0  ; a time far ahead comes from a game clock set back
		return "is grieving a recent death"
	endif
	return ""
EndFunction

; A raise for an NPC who is not in the mood: settings mood_raise_share of it (0.5 by default, kept within 0 to 1);
; the whole raise otherwise.
float Function ReluctantRaise(Actor akNpc, float afAmount)
	if MoodBlocker(akNpc) == ""
		return afAmount
	endif
	float share = JsonUtil.GetFloatValue(SETTINGS_FILE, "mood_raise_share", 0.5)
	if share < 0.0
		share = 0.0
	elseif share > 1.0
		share = 1.0
	endif
	return afAmount * share
EndFunction

; Game days since the time stored under asKey; a large number when there is none or the clock was set back past it.
float Function SinceStamp(Actor akNpc, string asKey, float afNow)
	float at = StorageUtil.GetFloatValue(akNpc, asKey, -1.0)
	if at < 0.0 || afNow < at
		return 100000.0
	endif
	return afNow - at
EndFunction

; The name of the first disease the NPC has caught (a Disease-type spell added to them), else "". Settings
; disease_ignore lists names no onlooker would notice (Sanguinare Vampiris by default).
string Function DiseaseName(Actor akNpc)
	int i = akNpc.GetSpellCount()
	while i > 0
		i -= 1
		Spell caught = akNpc.GetNthSpell(i)
		if caught && PO3_SKSEFunctions.GetSpellType(caught) == SPELL_TYPE_DISEASE
			string disease = caught.GetName()
			if disease != "" && !JsonUtil.StringListHas(SETTINGS_FILE, "disease_ignore", disease)
				return disease
			endif
		endif
	endWhile
	return ""
EndFunction

; While a close NPC is in no mood their level is not described: the reason is told instead, once per reason, and only
; once they are aroused at all (a calm NPC needs no reason).
string Function BlockedLine(int slot, int band, string asBlocker)
	_bands[slot] = band
	if band < 1 || asBlocker == _blockSent[slot]
		return ""
	endif
	_blockSent[slot] = asBlocker
	Actor npc = _actors[slot]
	return npc.GetDisplayName() + " " + asBlocker + ", so " + Pronoun(npc) + " is not much in the mood for anything intimate right now and would need some persuading."
EndFunction

; ---------------------------------------------------------------------------
; Seen undressed: kept once per stranger
; ---------------------------------------------------------------------------

; A stranger in the talk who sees the player undressed (the player naked, the NPC looking at nudity with a line of sight
; to the player, neither of them in a scene with the other) is told once, ever, so the talk's summary keeps it. Friends,
; lovers, spouses, followers and open groups are not strangers; scene partners are left out too. Settings
; "seen_undressed" 0 turns it off.
Function NoteSeenUndressed(int slot)
	Actor npc = _actors[slot]
	if StorageUtil.GetIntValue(npc, KEY_SEEN_UNDRESSED, 0) == 1 || StorageUtil.GetIntValue(npc, KEY_SCENE_PARTNER, 0) == 1
		return
	elseif JsonUtil.GetIntValue(SETTINGS_FILE, "seen_undressed", 1) == 0 || OSLArousedNative.IsInScene(npc)
		return
	elseif !OSLArousedNative.IsViewingNaked(npc) || !PlayerSeenNaked(npc)
		return
	endif
	StorageUtil.SetIntValue(npc, KEY_SEEN_UNDRESSED, 1)
	SendLine(npc.GetDisplayName() + " has seen the player undressed" + PlaceText(Game.GetPlayer()) + ".")
EndFunction

; " in Riverwood", or "" where the place has no name.
string Function PlaceText(Actor akActor)
	Location here = akActor.GetCurrentLocation()
	if here && here.GetName() != ""
		return " in " + here.GetName()
	endif
	return ""
EndFunction

; ---------------------------------------------------------------------------
; Couples: two NPCs in the talk who want each other
; ---------------------------------------------------------------------------

; Married or lovers, both noticeably aroused, neither on duty, hurt or otherwise in no mood, and not in front of others
; (unless both are exhibitionists): one line naming both, once per talk. Settings "couple_glances" 0 turns it off.
Function CheckCouples()
	if JsonUtil.GetIntValue(SETTINGS_FILE, "couple_glances", 1) == 0 || MinorInTalk()
		return
	endif
	int i = 0
	while i < MaxTracked
		if CoupleReady(i)
			int j = i + 1
			while j < MaxTracked
				if CoupleReady(j)
					CheckCouple(_actors[i], _actors[j])
				endif
				j += 1
			endWhile
		endif
		i += 1
	endWhile
EndFunction

bool Function CoupleReady(int slot)
	return _actors[slot] && _bands[slot] >= 2 && _blockSent[slot] == ""
EndFunction

Function CheckCouple(Actor akFirst, Actor akSecond)
	string pair = ";" + akFirst.GetFormID() + "-" + akSecond.GetFormID() + ";"
	if StringUtil.Find(_couplesSent, pair) >= 0 || !AreCouple(akFirst, akSecond)
		return
	elseif IsOnDuty(akFirst) || IsOnDuty(akSecond) || PublicHushes(akFirst, akSecond) || PublicHushes(akSecond, akFirst)
		return
	endif
	_couplesSent += pair
	SendLine(akFirst.GetDisplayName() + " and " + akSecond.GetDisplayName() + " are both aroused and keep glancing at each other.")
EndFunction

; Married to each other (the vanilla Spouse relationship) or lovers (vanilla Lover rank between them).
bool Function AreCouple(Actor akFirst, Actor akSecond)
	return akFirst.GetRelationshipRank(akSecond) >= 4 || SpouseOf(akFirst) == akSecond
EndFunction

; ---------------------------------------------------------------------------
; Touch: kisses from Awwww - Interactive Touch move real arousal
; ---------------------------------------------------------------------------

; The end of an Awwww touch session ("kisses=2;french=1;mood=melting;..."). A warm end raises a close NPC's arousal
; (TouchArousal), at most once a game hour, so patting cannot max it out; an angry end cools it. The raise goes through
; ShiftArousal, so the intimacy check and the "in no mood" reasons apply. Strangers and children are left alone.
; Settings "touch_arousal" 0 turns it off.
Event OnAwwwEnded(string asEventName, string asSummary, float afNum, Form akSender)
	if JsonUtil.GetIntValue(SETTINGS_FILE, "touch_arousal", 1) == 0 || !OSLLoaded()
		return
	endif
	Actor npc = AwwwTarget(akSender)
	if !npc || IsMinor(npc) || GetStanding(npc) == STANDING_STRANGER
		return
	endif
	float amount = TouchArousal(asSummary)
	float now = Utility.GetCurrentGameTime()
	if amount < 0.0
		ShiftArousal(npc, amount)
	elseif amount > 0.0 && SinceStamp(npc, KEY_KISS_AT, now) >= 1.0 / 24.0 && ShiftArousal(npc, amount)
		StorageUtil.SetFloatValue(npc, KEY_KISS_AT, now)
	endif
EndEvent

; +5 for kisses or pecks, +5 for a French kiss, +5 more when it ended melting or blissful; 0 without a kiss or a warm
; end. An angry end: -10.
float Function TouchArousal(string asSummary)
	string mood = ";" + SummaryField(asSummary, "mood") + ";"
	if StringUtil.Find(ANGRY_MOODS, mood) >= 0
		return -2.0 * KissStep
	elseif StringUtil.Find(WARM_MOODS, mood) < 0
		return 0.0
	endif
	float amount = 0.0
	if SummaryInt(asSummary, "kisses") + SummaryInt(asSummary, "pecks") > 0
		amount += KissStep
	endif
	if SummaryInt(asSummary, "french") > 0
		amount += KissStep
	endif
	if amount > 0.0 && StringUtil.Find(PEAK_MOODS, mood) >= 0
		amount += KissStep
	endif
	return amount
EndFunction

; One "key=value" from Awwww's summary ("" when missing).
string Function SummaryField(string asSummary, string asKey)
	string text = ";" + asSummary + ";"
	string token = ";" + asKey + "="
	int at = StringUtil.Find(text, token)
	if at < 0
		return ""
	endif
	int start = at + StringUtil.GetLength(token)
	return StringUtil.Substring(text, start, StringUtil.Find(text, ";", start) - start)
EndFunction

int Function SummaryInt(string asSummary, string asKey)
	return SummaryField(asSummary, asKey) as int
EndFunction

; Who the session was with: the event's sender, else the actor in Awwww's scene alias (quest 0x800, alias 0).
Actor Function AwwwTarget(Form akSender)
	Actor player = Game.GetPlayer()
	Actor sender = akSender as Actor
	if sender && sender != player
		return sender
	endif
	Quest awww = Game.GetFormFromFile(0x000800, "Awww.esp") as Quest
	if !awww
		return None
	endif
	ReferenceAlias patee = awww.GetAlias(0) as ReferenceAlias
	if !patee || patee.GetActorReference() == player
		return None
	endif
	return patee.GetActorReference()
EndFunction

Event OnUpdate()
	if !_inConversation || !OSLLoaded()
		return
	endif
	; the Ended event can be missed: no running talk means it is over
	Quest talk = Game.GetFormFromFile(0x03D41A, "Mantella.esp") as Quest
	if talk && !talk.IsRunning()
		_inConversation = false
		ClearTracked()
		return
	endif
	UpdatePlayerLine()
	int i = 0
	while i < MaxTracked
		if _actors[i]
			CheckSlot(i)
		endif
		i += 1
	endWhile
	CheckCouples()
	RegisterForSingleUpdate(CheckInterval)
EndEvent
