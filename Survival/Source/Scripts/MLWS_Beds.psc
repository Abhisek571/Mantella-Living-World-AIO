Scriptname MLWS_Beds extends MLWS_Job
{Mantella Living World - Survival: where the player sleeps decides, and party members near the player share that night.
Kept on each actor. All of it is told to the party only:
  last bed (1 day, replaced at the next sleep); best bed by kind, hours and place (a bedroll or better), lasting; days since a real bed;
  follower rest: not slept in days, or only a few hours last time.
Kinds: 6 the player's home, 5 an inn, 4 a house or other lived-in place, 3 another bed, 2 a bedroll, 1 no bed found.
The bed is the furniture in use (SKSE's Actor.GetFurnitureReference), or what the player last sat on just now.
A night cut short (OnSleepStop's abInterrupted before the hour asked for) says so, and "by an attack" when the player is
in combat on waking or at one look 3 real seconds after waking (not repeated).
Also from the night, each for 2 days: party members who stood awake outdoors kept watch; the owner of a bed the player
used, if near, knows (a lover, or a bed taken without asking); the innkeeper knows of the first few nights at the inn;
after a heavy night of drinking the party knows where, for the morning (those who drank too: that they drank together).
With Sleep in Bed SKSE only (it lets the player lie down awake and sends followers and a spouse to bed): a spouse or
party member asleep in a bed near the player's remembers sleeping beside them (any NPC, not only the party); one still
lying in the player's bed on waking may say a line, once a night (setting woke_together); and while the player lies in
bed, or just got up and is not in armour, anyone sees that as the reason.}

float Property SIT_WINDOW = 0.02 AutoReadOnly   ; half an hour of game time
float Property SHARE_RADIUS = 4096.0 AutoReadOnly
float Property MIN_HOURS = 0.25 AutoReadOnly
int Property REAL_BED_KIND = 3 AutoReadOnly
float Property REST_POLL_HOURS = 1.0 AutoReadOnly     ; game hours between looks for party members asleep on their own
float Property LOADED_RADIUS = 100000.0 AutoReadOnly  ; any party member loaded near the player
float Property AWAY_DAYS = 2.0 AutoReadOnly           ; a longer gap with the party: they slept wherever they were
int Property ASLEEP = 3 AutoReadOnly                  ; GetSleepState(): asleep
string Property KEY_ASLEEP_FROM = "MLWS_AsleepFrom" AutoReadOnly
string Property KEY_WITH_PARTY_AT = "MLWS_WithPartyAt" AutoReadOnly
string Property KEY_BACK_AT = "MLWS_BackAt" AutoReadOnly
string Property KEY_CUT = "MLWS_BedCut" AutoReadOnly          ; 0 a full night, 1 cut short, 2 cut short by an attack
string Property KEY_WOKE_AT = "MLWS_WokeAt" AutoReadOnly       ; the player's last waking
string Property KEY_MATES = "MLWS_Mates" AutoReadOnly          ; form list on this quest: who slept near the player tonight
string Property KEY_MATE_SAME = "MLWS_MateSame" AutoReadOnly   ; on the NPC: 1 when in the player's own bed tonight
string Property KEY_GUEST_NIGHTS = "MLWS_GuestNights" AutoReadOnly  ; on an innkeeper: nights the player spent there
string Property KEY_LINE_AT = "MLWS_WokeLineAt" AutoReadOnly   ; the last line on waking
; remembered moments, <name>At and <name>Text on the actor (Remember, MemoryAt, MemoryText)
string Property MEM_BESIDE = "MLWS_Beside" AutoReadOnly
string Property MEM_WATCH = "MLWS_Watch" AutoReadOnly
string Property MEM_DRANK = "MLWS_Drank" AutoReadOnly
string Property MEM_MY_BED = "MLWS_MyBed" AutoReadOnly
string Property MEM_GUEST = "MLWS_Guest" AutoReadOnly
float Property MEMORY_DAYS = 2.0 AutoReadOnly
float Property MORNING_DAYS = 0.25 AutoReadOnly       ; a heavy night is told for six hours after waking
float Property DRINK_WINDOW = 0.25 AutoReadOnly       ; drinks in the six hours before bed make the night
float Property CUT_SLACK = 0.0105 AutoReadOnly        ; a quarter hour: waking this close to the hour asked for is no cut
float Property WAKE_LOOK = 3.0 AutoReadOnly           ; real seconds after waking: the attack check and the line on waking
float Property OWNER_RADIUS = 4096.0 AutoReadOnly
float Property LINE_GAP_DAYS = 0.5 AutoReadOnly       ; once a night
float Property PACE_COOLDOWN = 600.0 AutoReadOnly
string Property SIB_PLUGIN = "SleepInBedSKSE" AutoReadOnly  ; Sleep in Bed SKSE: a DLL with no plugin file

ObjectReference lastSat
float lastSatAt = -1.0
float startAt = -1.0
int startKind
string startPlace
Actor[] sharers
float desiredEnd = -1.0
ObjectReference startBed
Actor[] watchers        ; party members awake and on their feet outdoors at sleep start
int heavyDrinks         ; the player's drinks before bed, 0 when not a heavy night
string drinkPlace
Actor[] lastSleepers    ; who shared the last night, for the look after waking
float lastStopAt = -1.0
bool lookForAttack
Actor wokeMate          ; who may say the line on waking

bool Function WantsSleep()
	Return true
EndFunction

Function Register()
	RegisterForSingleUpdateGameTime(REST_POLL_HOURS)
EndFunction

; ---------------------------------------------------------------------------
; Party members' own sleep: a follower who goes to bed on their own (sandboxing at an inn or at home) slept too, not
; only when the player sleeps beside them.
; ---------------------------------------------------------------------------

Event OnUpdateGameTime()
	CheckPartyRest(Utility.GetCurrentGameTime())
	RegisterForSingleUpdateGameTime(REST_POLL_HOURS)
EndEvent

Function CheckPartyRest(float afNow)
	Actor[] party = MLWS_Native.PartyNear(LOADED_RADIUS)
	int i = 0
	While party && i < party.Length
		If party[i]
			NoteRest(party[i], afNow)
		EndIf
		i += 1
	EndWhile
EndFunction

Function NoteRest(Actor akWho, float afNow)
	ReturnFromAway(akWho, afNow)
	If akWho.GetSleepState() != ASLEEP
		StorageUtil.UnsetFloatValue(akWho, KEY_ASLEEP_FROM)
		Return
	EndIf
	; first seen asleep: they may have lain down up to one look earlier
	If !StorageUtil.HasFloatValue(akWho, KEY_ASLEEP_FROM)
		StorageUtil.SetFloatValue(akWho, KEY_ASLEEP_FROM, afNow - REST_POLL_HOURS / 24.0)
	EndIf
	float hours = (afNow - StorageUtil.GetFloatValue(akWho, KEY_ASLEEP_FROM)) * 24.0
	Location here = akWho.GetCurrentLocation()
	string place = ""
	If here
		place = here.GetName()
	EndIf
	Apply(akWho, KindOf(akWho.GetFurnitureReference(), here), place, hours, afNow)
EndFunction

; Back with the party after days apart (or first looked at, as in a save from before this check): the days away are no
; days without sleep, so the sleep clock starts again here. Only the clock: no bed is made up.
Function ReturnFromAway(Actor akWho, float afNow)
	bool known = StorageUtil.HasFloatValue(akWho, KEY_WITH_PARTY_AT)
	float lastWith = StorageUtil.GetFloatValue(akWho, KEY_WITH_PARTY_AT, afNow)
	StorageUtil.SetFloatValue(akWho, KEY_WITH_PARTY_AT, afNow)
	If !known || afNow - lastWith > AWAY_DAYS
		StorageUtil.SetFloatValue(akWho, KEY_BACK_AT, afNow)
	EndIf
EndFunction

; Whole days without sleep: since the last bed, or since coming back to the party if that was later.
int Function DaysAwake(Actor akWho, float afNow)
	int sinceBed = MLWS_Util.DaysSince(akWho, "MLWS_BedAt", afNow)
	If !StorageUtil.HasFloatValue(akWho, KEY_BACK_AT)
		Return sinceBed
	EndIf
	int sinceBack = (afNow - StorageUtil.GetFloatValue(akWho, KEY_BACK_AT)) as int
	If sinceBack < sinceBed
		Return sinceBack
	EndIf
	Return sinceBed
EndFunction

Function Sat(ObjectReference akFurniture)
	lastSat = akFurniture
	lastSatAt = Utility.GetCurrentGameTime()
EndFunction

Function SleepStart(float afStart, float afDesiredEnd)
	startAt = Utility.GetCurrentGameTime()
	desiredEnd = afDesiredEnd
	ObjectReference bed = PlayerRef.GetFurnitureReference()
	If !bed && lastSat && startAt - lastSatAt <= SIT_WINDOW
		bed = lastSat
	EndIf
	startBed = bed
	Location here = PlayerRef.GetCurrentLocation()
	startKind = KindOf(bed, here)
	startPlace = ""
	If here
		startPlace = here.GetName()
	EndIf
	sharers = MLWS_Native.PartyNear(SHARE_RADIUS)
	watchers = None
	If !PlayerRef.IsInInterior() && startKind <= 2 && MLWS_Util.SettingInt("night_watch", 1) == 1
		watchers = OnTheirFeet(sharers)
	EndIf
	heavyDrinks = 0
	int drinks = DrinksBefore(PlayerRef, startAt)
	If drinks >= MLWS_Util.SettingInt("drunk_drinks", 3)
		heavyDrinks = drinks
		drinkPlace = StorageUtil.GetStringValue(PlayerRef, "MLWS_DrinkPlace")
	EndIf
	StorageUtil.FormListClear(self, KEY_MATES)
	If SleepInBedLoaded()
		NoteBedmates(startBed, true)
	EndIf
EndFunction

Function SleepStop(bool abInterrupted)
	If startAt < 0.0
		Return
	EndIf
	float now = Utility.GetCurrentGameTime()
	float from = startAt
	float hours = (now - from) * 24.0
	startAt = -1.0
	StorageUtil.SetFloatValue(PlayerRef, KEY_WOKE_AT, now)
	If hours < MIN_HOURS
		Return
	EndIf
	int cut = CutKind(abInterrupted, now)
	Apply(PlayerRef, startKind, startPlace, hours, now)
	StorageUtil.SetIntValue(PlayerRef, KEY_CUT, cut)
	int i = 0
	While sharers && i < sharers.Length
		If sharers[i]
			Apply(sharers[i], startKind, startPlace, hours, now)
			StorageUtil.SetIntValue(sharers[i], KEY_CUT, cut)
			; still in bed at the next hourly look: it counts on from this night's start (NoteRest)
			If StorageUtil.GetFloatValue(sharers[i], KEY_ASLEEP_FROM, now) > from
				StorageUtil.SetFloatValue(sharers[i], KEY_ASLEEP_FROM, from)
			EndIf
		EndIf
		i += 1
	EndWhile
	string player = PlayerRef.GetDisplayName()
	NoteWatch(now, hours, player)
	NoteDrinks(from, now, player)
	NoteOwner(now, hours, player)
	wokeMate = None
	If SleepInBedLoaded()
		NoteBedmates(startBed, false)
		wokeMate = RememberBedmates(now, hours, player, cut == 0)
	EndIf
	lastSleepers = sharers
	lastStopAt = now
	lookForAttack = cut == 1
	sharers = None
	watchers = None
	If lookForAttack || wokeMate
		RegisterForSingleUpdate(WAKE_LOOK)
	EndIf
EndFunction

; 0 a full night, 1 cut short, 2 cut short by an attack. The engine reports interrupted also for a wake at the hour asked
; for, so only an earlier one is a cut.
int Function CutKind(bool abInterrupted, float afNow)
	If !abInterrupted || desiredEnd <= 0.0 || afNow >= desiredEnd - CUT_SLACK
		Return 0
	EndIf
	If PlayerRef.IsInCombat()
		Return 2
	EndIf
	Return 1
EndFunction

; One look 3 real seconds after waking: an attack that woke the player shows as combat only now; then the line on waking.
Event OnUpdate()
	If lookForAttack && PlayerRef.IsInCombat()
		MarkAttack()
	EndIf
	lookForAttack = false
	Actor mate = wokeMate
	wokeMate = None
	If mate && !PlayerRef.IsInCombat()
		SayOnWaking(mate)
	EndIf
EndEvent

; The last night was cut short by an attack: for the player and everyone who shared it, unless a later night replaced it.
Function MarkAttack()
	If StorageUtil.GetFloatValue(PlayerRef, "MLWS_BedAt", -1.0) != lastStopAt
		Return
	EndIf
	StorageUtil.SetIntValue(PlayerRef, KEY_CUT, 2)
	int i = 0
	While lastSleepers && i < lastSleepers.Length
		If lastSleepers[i] && StorageUtil.GetFloatValue(lastSleepers[i], "MLWS_BedAt", -1.0) == lastStopAt
			StorageUtil.SetIntValue(lastSleepers[i], KEY_CUT, 2)
		EndIf
		i += 1
	EndWhile
EndFunction

string Function CutWords(Actor akWho)
	int cut = StorageUtil.GetIntValue(akWho, KEY_CUT)
	If cut == 2
		Return ", cut short by an attack"
	ElseIf cut == 1
		Return ", cut short"
	EndIf
	Return ""
EndFunction

; ---------------------------------------------------------------------------
; What a night leaves behind: watch, drinks, a bed's owner, the innkeeper, and (Sleep in Bed) who slept beside the player
; ---------------------------------------------------------------------------

; A moment remembered on an actor and told for a while (Recall).
Function Remember(Actor akWho, string asName, float afAt, string asText)
	StorageUtil.SetFloatValue(akWho, asName + "At", afAt)
	StorageUtil.SetStringValue(akWho, asName + "Text", asText)
EndFunction

float Function MemoryAt(Actor akWho, string asName)
	Return StorageUtil.GetFloatValue(akWho, asName + "At", -1.0)
EndFunction

string Function MemoryText(Actor akWho, string asName)
	Return StorageUtil.GetStringValue(akWho, asName + "Text")
EndFunction

; Writes the remembered moment as a dated fact while it is under afDays old, else clears it.
Function Recall(Actor akNpc, string asPath, string asName, string asFact, float afNow, float afDays)
	float at = MemoryAt(akNpc, asName)
	If at < 0.0 || afNow - at > afDays
		MLWS_Util.ClearFact(asPath, asFact)
		Return
	EndIf
	MLWS_Util.SetFact(asPath, asFact, at as int, (at + afDays) as int, 2, MemoryText(akNpc, asName))
EndFunction

bool Function SleepInBedLoaded()
	Return SKSE.GetPluginVersion(SIB_PLUGIN) >= 0
EndFunction

; Party members awake and not in furniture: standing, not sitting or lying down.
Actor[] Function OnTheirFeet(Actor[] akParty)
	Actor[] out = PapyrusUtil.ActorArray(0)
	int i = 0
	While akParty && i < akParty.Length
		If akParty[i] && akParty[i].GetSleepState() != ASLEEP && !akParty[i].GetFurnitureReference()
			out = PapyrusUtil.PushActor(out, akParty[i])
		EndIf
		i += 1
	EndWhile
	Return out
EndFunction

; Outdoors without a real bed, party members who stood awake from the start to the end of the night kept watch.
Function NoteWatch(float afNow, float afHours, string asPlayer)
	Actor[] still = OnTheirFeet(watchers)
	string text = "You kept watch while " + asPlayer + " slept " + Describe(startKind, startPlace, (afHours + 0.5) as int, asPlayer)
	int i = 0
	While still && i < still.Length
		Remember(still[i], MEM_WATCH, afNow, text)
		i += 1
	EndWhile
EndFunction

; Drinks in the hours before afAt (Survival's drink list keeps a run of drinks within two hours of each other).
int Function DrinksBefore(Actor akWho, float afAt)
	int count = 0
	int i = StorageUtil.FloatListCount(akWho, "MLWS_Drinks")
	While i > 0
		i -= 1
		float at = StorageUtil.FloatListGet(akWho, "MLWS_Drinks", i)
		If at <= afAt && afAt - at <= DRINK_WINDOW
			count += 1
		EndIf
	EndWhile
	Return count
EndFunction

; After a heavy night the party knows it for the morning; those who drank too, that they drank together.
Function NoteDrinks(float afFrom, float afNow, string asPlayer)
	If heavyDrinks <= 0
		Return
	EndIf
	string where = ""
	If drinkPlace != ""
		where = " at " + drinkPlace
	EndIf
	int i = 0
	While sharers && i < sharers.Length
		If sharers[i]
			If DrinksBefore(sharers[i], afFrom) > 0
				Remember(sharers[i], MEM_DRANK, afNow, "You and " + asPlayer + " drank together last night" + where + "; " + asPlayer + " had " + heavyDrinks + " drinks.")
			Else
				Remember(sharers[i], MEM_DRANK, afNow, asPlayer + " drank heavily last night" + where + ", " + heavyDrinks + " drinks.")
			EndIf
		EndIf
		i += 1
	EndWhile
EndFunction

; The owner of the bed, when near and not in the party, knows: a lover that the player stayed the night, anyone else
; that their bed was taken without asking. Inn beds are rented, never taken: the innkeeper hears of the stay instead.
Function NoteOwner(float afNow, float afHours, string asPlayer)
	int hours = (afHours + 0.5) as int
	string where = ""
	If startPlace != ""
		where = " at " + startPlace
	EndIf
	ActorBase owner = None
	If startBed && startKind != 6
		owner = startBed.GetActorOwner()
	EndIf
	If owner && owner != PlayerRef.GetActorBase() && startKind != 5
		Actor host = NearByBase(owner, startBed)
		If host && !MLWS_Util.IsParty(host)
			If host.GetRelationshipRank(PlayerRef) >= MLWS_Util.SettingInt("close_rank", 4)
				Remember(host, MEM_MY_BED, afNow, asPlayer + " stayed the night in your bed" + where + ", " + hours + " hours.")
			Else
				Remember(host, MEM_MY_BED, afNow, asPlayer + " slept in your bed" + where + " without asking, " + hours + " hours.")
			EndIf
		EndIf
	EndIf
	If startKind == 5
		NoteGuest(afNow, hours, asPlayer)
	EndIf
EndFunction

; The living NPC of that base near the bed, or None.
Actor Function NearByBase(ActorBase akBase, ObjectReference akCenter)
	Actor[] near = MLWS_Util.LivingAround(akCenter, OWNER_RADIUS)
	int i = 0
	While near && i < near.Length
		If near[i].GetActorBase() == akBase
			Return near[i]
		EndIf
		i += 1
	EndWhile
	Return None
EndFunction

; The inn's innkeeper hears of the first few nights (innkeeper_nights), and of any night after heavy drinking there.
Function NoteGuest(float afNow, int aiHours, string asPlayer)
	Faction innkeepers = Game.GetFormFromFile(0x05091B, "Skyrim.esm") as Faction  ; JobInnkeeperFaction
	If !innkeepers
		Return
	EndIf
	Actor[] near = MLWS_Util.LivingAround(PlayerRef, OWNER_RADIUS)
	Actor host = None
	int i = 0
	While near && i < near.Length && !host
		If near[i].GetFactionRank(innkeepers) >= 0 && !MLWS_Util.IsParty(near[i])
			host = near[i]
		EndIf
		i += 1
	EndWhile
	If !host
		Return
	EndIf
	int nights = StorageUtil.GetIntValue(host, KEY_GUEST_NIGHTS) + 1
	StorageUtil.SetIntValue(host, KEY_GUEST_NIGHTS, nights)
	bool drank = heavyDrinks > 0 && drinkPlace == startPlace
	If nights > MLWS_Util.SettingInt("innkeeper_nights", 3) && !drank
		Return  ; a routine stay is no news after the first few
	EndIf
	string text = asPlayer + " spent the night at your inn, " + aiHours + " hours"
	If drank
		text += ", after drinking heavily here (" + heavyDrinks + " drinks)"
	EndIf
	Remember(host, MEM_GUEST, afNow, text + ".")
EndFunction

; Sleep in Bed: spouses (close_rank) and party members asleep in a bed near the player's, kept in a list on this quest
; for the night with whether they lie in the player's own bed. Looked at sleep start and on waking: followers may reach
; their bed only after the player lay down.
Function NoteBedmates(ObjectReference akBed, bool abStart)
	ObjectReference center = akBed
	If !center
		center = PlayerRef
	EndIf
	Actor[] near = MLWS_Util.LivingAround(center, MLWS_Util.SettingFloat("beside_radius", 1024.0))
	int rank = MLWS_Util.SettingInt("close_rank", 4)
	int i = 0
	While near && i < near.Length
		Actor who = near[i]
		If who && who != PlayerRef && who.GetSleepState() == ASLEEP && (MLWS_Util.IsParty(who) || who.GetRelationshipRank(PlayerRef) >= rank)
			bool same = akBed && who.GetFurnitureReference() == akBed
			If StorageUtil.FormListFind(self, KEY_MATES, who) < 0
				StorageUtil.FormListAdd(self, KEY_MATES, who)
				StorageUtil.SetIntValue(who, KEY_MATE_SAME, same as int)
			ElseIf same
				StorageUtil.SetIntValue(who, KEY_MATE_SAME, 1)
			EndIf
		EndIf
		i += 1
	EndWhile
EndFunction

; Each bedmate remembers the night. Returns one still lying in the player's bed after a full night, for the line on waking.
Actor Function RememberBedmates(float afNow, float afHours, string asPlayer, bool abFullNight)
	string night = Describe(startKind, startPlace, (afHours + 0.5) as int, asPlayer)
	Actor speaker = None
	int i = StorageUtil.FormListCount(self, KEY_MATES)
	While i > 0
		i -= 1
		Actor mate = StorageUtil.FormListGet(self, KEY_MATES, i) as Actor
		If mate && !mate.IsDead()
			If StorageUtil.GetIntValue(mate, KEY_MATE_SAME) == 1
				Remember(mate, MEM_BESIDE, afNow, "You slept beside " + asPlayer + " in the same bed, " + night)
				If abFullNight && startBed && mate.GetSleepState() == ASLEEP && mate.GetFurnitureReference() == startBed
					speaker = mate
				EndIf
			Else
				Remember(mate, MEM_BESIDE, afNow, "You slept near " + asPlayer + ", in another bed, " + night)
			EndIf
		EndIf
	EndWhile
	StorageUtil.FormListClear(self, KEY_MATES)
	Return speaker
EndFunction

; One short line from the bedmate on waking, once a night, through the Hub's pacing (setting woke_together).
Function SayOnWaking(Actor akMate)
	If MLWS_Util.SettingInt("woke_together", 1) != 1 || akMate.IsDead() || !akMate.Is3DLoaded()
		Return
	EndIf
	float now = Utility.GetCurrentGameTime()
	If now - StorageUtil.GetFloatValue(None, KEY_LINE_AT, -1000.0) < LINE_GAP_DAYS
		Return
	EndIf
	string line = MLWS_Util.PlayerName() + " wakes up beside " + akMate.GetDisplayName() + ", who is still lying in the same bed."
	If MLWS_Util.SayToPlayer(akMate, line, PACE_COOLDOWN, 2)
		StorageUtil.SetFloatValue(None, KEY_LINE_AT, now)
	EndIf
EndFunction

; Sleep in Bed: lying in bed, or just up and not in armour, is the plain reason for no armour; anyone can see it.
Function BedtimeFact(string asPath, float afNow, int aiToday, string asPlayer)
	Armor body = PlayerRef.GetWornForm(0x00000004) as Armor
	If !SleepInBedLoaded() || (body && body.GetWeightClass() <= 1)  ; 0 light, 1 heavy armour; 2 clothing
		MLWS_Util.ClearFact(asPath, "fact_surv_bedtime")
		Return
	EndIf
	string dress = ", out of armour"
	If !body
		dress = ", undressed"
	EndIf
	If PlayerRef.GetSleepState() == ASLEEP
		MLWS_Util.SetNowFact(asPath, "fact_surv_bedtime", aiToday, 3, asPlayer + " is lying in bed for the night" + dress + ".")
	ElseIf afNow - StorageUtil.GetFloatValue(PlayerRef, KEY_WOKE_AT, -1000.0) <= MLWS_Util.SettingFloat("dressed_for_bed_hours", 2.0) / 24.0
		MLWS_Util.SetNowFact(asPath, "fact_surv_bedtime", aiToday, 3, asPlayer + " has just got out of bed" + dress + ".")
	Else
		MLWS_Util.ClearFact(asPath, "fact_surv_bedtime")
	EndIf
EndFunction

Function Apply(Actor akWho, int aiKind, string asPlace, float afHours, float afNow)
	int hours = (afHours + 0.5) as int  ; rounded: the difference of two game times reads 7.9999 for 8 hours
	StorageUtil.SetIntValue(akWho, "MLWS_BedKind", aiKind)
	StorageUtil.SetStringValue(akWho, "MLWS_BedPlace", asPlace)
	StorageUtil.SetFloatValue(akWho, "MLWS_BedAt", afNow)
	StorageUtil.SetIntValue(akWho, "MLWS_BedHours", hours)
	StorageUtil.SetIntValue(akWho, KEY_CUT, 0)  ; the player's night sets it again after this
	If aiKind >= REAL_BED_KIND
		StorageUtil.SetFloatValue(akWho, "MLWS_RealBedAt", afNow)
	EndIf
	int score = Score(aiKind, asPlace, afHours)
	If aiKind >= 2 && score > StorageUtil.GetIntValue(akWho, "MLWS_BestScore", 0)
		StorageUtil.SetIntValue(akWho, "MLWS_BestScore", score)
		StorageUtil.SetIntValue(akWho, "MLWS_BestKind", aiKind)
		StorageUtil.SetStringValue(akWho, "MLWS_BestPlace", asPlace)
		StorageUtil.SetIntValue(akWho, "MLWS_BestHours", hours)
	EndIf
EndFunction

int Function Score(int aiKind, string asPlace, float afHours)
	float h = afHours
	If h > 8.0
		h = 8.0
	EndIf
	int score = aiKind * 100 + (h * 5.0) as int
	If asPlace != ""
		score += 10
	EndIf
	Return score
EndFunction

int Function KindOf(ObjectReference akBed, Location akHere)
	If !akBed
		Return 1
	EndIf
	Keyword roll = Game.GetFormFromFile(0x0E4AD6, "Skyrim.esm") as Keyword  ; FurnitureBedRoll
	Form base = akBed.GetBaseObject()
	If roll && (akBed.HasKeyword(roll) || (base && base.HasKeyword(roll)))
		Return 2
	EndIf
	If !akHere
		Return 3
	EndIf
	If HasLocType(akHere, 0x0FC1A3)     ; LocTypePlayerHouse
		Return 6
	ElseIf HasLocType(akHere, 0x01CB87) ; LocTypeInn
		Return 5
	ElseIf HasLocType(akHere, 0x01CB85) || HasLocType(akHere, 0x01CD57) || HasLocType(akHere, 0x01CD5A) \
		|| HasLocType(akHere, 0x01CD56) || HasLocType(akHere, 0x01CB86) || HasLocType(akHere, 0x01CD55)  ; house, castle, guild, temple, store, barracks
		Return 4
	EndIf
	Return 3
EndFunction

bool Function HasLocType(Location akHere, int aiKeyword)
	Keyword k = Game.GetFormFromFile(aiKeyword, "Skyrim.esm") as Keyword
	Return k && akHere.HasKeyword(k)
EndFunction

string Function Describe(int aiKind, string asPlace, int aiHours, string asPlayer)
	string where = ""
	If asPlace != ""
		where = " at " + asPlace
	EndIf
	string out
	If aiKind == 6
		out = "in " + asPlayer + "'s home" + where
	ElseIf aiKind == 5
		out = "at an inn" + where
	ElseIf aiKind >= 3
		out = "in a bed" + where
	ElseIf aiKind == 2
		out = "in a bedroll" + where
	Else
		out = "without a bed" + where
	EndIf
	Return out + ", " + aiHours + " hours"
EndFunction

Function WriteFacts(Actor akNpc, string asPath, bool abParty, float afNow, bool abSurvivalOn, bool abPlayerVampire, string asPlayer)
	string player = asPlayer
	int today = afNow as int
	BedtimeFact(asPath, afNow, today, player)
	If !abParty
		MLWS_Util.ClearFact(asPath, "fact_surv_bed")
		MLWS_Util.ClearFact(asPath, "fact_surv_best_bed")
		MLWS_Util.ClearFact(asPath, "fact_surv_road")
		MLWS_Util.ClearFact(asPath, "fact_surv_rest")
		MLWS_Util.ClearFact(asPath, "fact_surv_drank")
		; a spouse at home, a bed's owner, an innkeeper
		Recall(akNpc, asPath, MEM_BESIDE, "fact_surv_beside", afNow, MEMORY_DAYS)
		If MLWS_Util.SettingInt("bed_owner", 1) != 0  ; Annoyances, "Grudges" off: the owner does not hold their bed against the player
			Recall(akNpc, asPath, MEM_MY_BED, "fact_surv_my_bed", afNow, MEMORY_DAYS)
		Else
			MLWS_Util.ClearFact(asPath, "fact_surv_my_bed")
		EndIf
		Recall(akNpc, asPath, MEM_GUEST, "fact_surv_guest", afNow, MEMORY_DAYS)
		Return
	EndIf
	MLWS_Util.ClearFact(asPath, "fact_surv_my_bed")
	MLWS_Util.ClearFact(asPath, "fact_surv_guest")
	Recall(akNpc, asPath, MEM_DRANK, "fact_surv_drank", afNow, MORNING_DAYS)

	float mine = StorageUtil.GetFloatValue(akNpc, "MLWS_BedAt", -1.0)
	float theirs = StorageUtil.GetFloatValue(PlayerRef, "MLWS_BedAt", -1.0)
	bool besideTold = false
	If mine >= 0.0 && mine >= theirs
		; the same night told once: beside the player, or on watch, or shared
		string text
		If MemoryAt(akNpc, MEM_BESIDE) == mine
			text = MemoryText(akNpc, MEM_BESIDE) + CutWords(akNpc)
			besideTold = true
		ElseIf MemoryAt(akNpc, MEM_WATCH) == mine
			text = MemoryText(akNpc, MEM_WATCH) + CutWords(akNpc)
		Else
			text = "You slept "
			If mine == theirs
				text = "You and " + player + " slept "
			EndIf
			text += Describe(StorageUtil.GetIntValue(akNpc, "MLWS_BedKind"), StorageUtil.GetStringValue(akNpc, "MLWS_BedPlace"), StorageUtil.GetIntValue(akNpc, "MLWS_BedHours"), player) + CutWords(akNpc)
		EndIf
		MLWS_Util.SetFact(asPath, "fact_surv_bed", mine as int, (mine as int) + 1, 2, text)
	ElseIf theirs >= 0.0
		MLWS_Util.SetFact(asPath, "fact_surv_bed", theirs as int, (theirs as int) + 1, 2, player + " slept " + Describe(StorageUtil.GetIntValue(PlayerRef, "MLWS_BedKind"), StorageUtil.GetStringValue(PlayerRef, "MLWS_BedPlace"), StorageUtil.GetIntValue(PlayerRef, "MLWS_BedHours"), player) + CutWords(PlayerRef))
	Else
		MLWS_Util.ClearFact(asPath, "fact_surv_bed")
	EndIf
	If besideTold
		MLWS_Util.ClearFact(asPath, "fact_surv_beside")
	Else
		Recall(akNpc, asPath, MEM_BESIDE, "fact_surv_beside", afNow, MEMORY_DAYS)
	EndIf

	If StorageUtil.GetIntValue(akNpc, "MLWS_BestScore", 0) > 0
		MLWS_Util.SetFact(asPath, "fact_surv_best_bed", -1, -1, 1, "The best bed you have had with " + player + ": " + Describe(StorageUtil.GetIntValue(akNpc, "MLWS_BestKind"), StorageUtil.GetStringValue(akNpc, "MLWS_BestPlace"), StorageUtil.GetIntValue(akNpc, "MLWS_BestHours"), player) + ".")
	Else
		MLWS_Util.ClearFact(asPath, "fact_surv_best_bed")
	EndIf

	; The player's clock starts at the first night tracked, like a party member's at first seen.
	If !StorageUtil.HasFloatValue(PlayerRef, "MLWS_SeenAt")
		StorageUtil.SetFloatValue(PlayerRef, "MLWS_SeenAt", afNow)
	EndIf
	int road = MLWS_Util.DaysSince(PlayerRef, "MLWS_RealBedAt", afNow)
	If road >= 2
		MLWS_Util.SetNowFact(asPath, "fact_surv_road", today, 2, player + " has gone " + road + " days without a real bed.")
	Else
		MLWS_Util.ClearFact(asPath, "fact_surv_road")
	EndIf

	int awake = DaysAwake(akNpc, afNow)
	int most = MLWS_Util.SettingInt("follower_hungry_max", 7)  ; days apart from the party count too, so capped like food
	If MLWS_Util.SettingInt("follower_needs", 1) == 0  ; Annoyances, "Follower remarks" off: no complaints about sleep
		MLWS_Util.ClearFact(asPath, "fact_surv_rest")
	ElseIf awake > most && awake >= 2
		MLWS_Util.SetNowFact(asPath, "fact_surv_rest", today, 3, "You have not slept in over " + most + " days.")
	ElseIf awake >= 2
		MLWS_Util.SetNowFact(asPath, "fact_surv_rest", today, 3, "You have not slept in " + awake + " days.")
	ElseIf mine >= 0.0 && afNow - mine <= 1.0 && StorageUtil.GetIntValue(akNpc, "MLWS_BedHours") < 4
		MLWS_Util.SetNowFact(asPath, "fact_surv_rest", today, 3, "You slept only " + StorageUtil.GetIntValue(akNpc, "MLWS_BedHours") + " hours last time.")
	Else
		MLWS_Util.ClearFact(asPath, "fact_surv_rest")
	EndIf
EndFunction
