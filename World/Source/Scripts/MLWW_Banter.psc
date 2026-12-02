Scriptname MLWW_Banter extends MLWW_Job
{Mantella Living World - World: party banter. A party member may react to a voiced line said nearby (Serana Dialogue
Add-On, idle chatter), to walking into an inn, to the end of a fight, to arriving in one of the big cities (once per
city in CITY_DAYS) or to a party member coming back to their own town (once per member in CITY_DAYS). The arrivals are
one-offs: no chance roll, but at most ARRIVALS_PER_DAY a game day. The reaction is a short Mantella talk between
two NPCs (no player), ended after one line, two when the other one replies (20%).

Guards: banter on, the chance roll (default 30%), player not sneaking, not fighting and not in a menu, nobody in combat,
and the hub's pacing (MLW_Pace.TrySpeak "banter", priority 1, 2 minutes; the Chattiness setting decides the rest). The roll
happens at once, the reaction 4-8 seconds later, re-checked then: a talk the player started in between wins and the
reaction is dropped. What was said nearby reaches Mantella through said_nearby.json (the listener plugin); the reason
for the talk goes in MantellaLivingWorld/banter.json for the Hub's extension.}

GlobalVariable Property MLWW_BanterOn Auto
GlobalVariable Property MLWW_BanterChance Auto

string Property BANTER_FILE = "MantellaLivingWorld/banter.json" AutoReadOnly
string Property KEY_RECENT = "MLWW_BanterRecent" AutoReadOnly
float Property RADIUS = 1024.0 AutoReadOnly
float Property COOLDOWN = 120.0 AutoReadOnly
float Property AFTER_LOAD_DELAY = 8.0 AutoReadOnly  ; extra seconds after a loading screen: past the Hub's quiet (10 s)
float Property MAX_TALK = 45.0 AutoReadOnly
string Property KEY_ARRIVED = "MLWW_BanterArrivedDay" AutoReadOnly  ; on a city or a party member: the day it was banter
string Property KEY_ARRIVAL_DAY = "MLWW_BanterArrivalDay" AutoReadOnly
string Property KEY_ARRIVALS = "MLWW_BanterArrivals" AutoReadOnly    ; arrival banters on that day
float Property CITY_DAYS = 7.0 AutoReadOnly
int Property ARRIVALS_PER_DAY = 2 AutoReadOnly

Actor pendingA
Actor pendingB
string pendingSeed
bool talking
float pendingAt
int linesWanted
int linesSeen
float talkStarted

Function Register()
	RegisterForModEvent("MLWW_VoicedLine", "OnVoicedLine")
	RegisterForModEvent("MLWW_MantellaLine", "OnMantellaLine")
	RegisterForModEvent("MantellaConversation_Ended", "OnConversationEnded")
	RegisterForModEvent("MLW_ReportRequest", "OnReportRequest")
	; A load ends every talk.
	pendingA = None
	talking = false
	watchingFight = false  ; its check time is real seconds of the old session
	JsonUtil.SetIntValue(BANTER_FILE, "active", 0)
	JsonUtil.Save(BANTER_FILE)
EndFunction

; --- triggers --------------------------------------------------------------------------------------------------------

Event OnVoicedLine(string asEventName, string asText, float afDistance, Form akSpeaker)
	Actor speaker = akSpeaker as Actor
	If !speaker || speaker == PlayerRef || pendingA || talking
		Return
	EndIf
	If !Roll()
		Return
	EndIf
	Actor reactor = PickPartyMember(speaker)
	If reactor
		Plan(reactor, speaker, reactor.GetDisplayName() + " heard " + speaker.GetDisplayName() + " say that. Only " + reactor.GetDisplayName() + " speaks now: one short sentence reacting to it.")
	EndIf
EndEvent

; Location changes arrive while the loading screen is still up: the game counts as in a menu then, so Calm() was
; false and every arrival and inn banter was dropped. Utility.Wait does not count menu time, so this returns once the
; new place is on screen; the banter then starts after the Hub's quiet after a loading screen instead of into it.
Function LocationChanged(Location akOldLoc, Location akNewLoc)
	Utility.Wait(1.0)
	bool planned = pendingA != None  ; a reaction already waiting keeps its own time
	OnArrival(akOldLoc, akNewLoc)
	If pendingA && !planned
		pendingAt += AFTER_LOAD_DELAY
		Schedule()
	EndIf
EndFunction

Function OnArrival(Location akOldLoc, Location akNewLoc)
	Location town = MLWW_Util.TownOf(akNewLoc)
	If town && town != MLWW_Util.TownOf(akOldLoc) && Arrival(town)
		Return
	EndIf
	Keyword inn = Game.GetFormFromFile(0x01CB87, "Skyrim.esm") as Keyword  ; LocTypeInn
	If !akNewLoc || !inn || !akNewLoc.HasKeyword(inn) || (akOldLoc && akOldLoc.HasKeyword(inn))
		Return
	EndIf
	TwoOfTheParty("The party just walked into " + akNewLoc.GetName() + ".")
EndFunction

; Walking into akTown from outside: a party member whose own town it is speaks of being back; else, in a big city
; (LocTypeCity), two of the party speak of arriving. True when a banter was planned.
bool Function Arrival(Location akTown)
	If pendingA || talking || !MLWW_BanterOn || MLWW_BanterOn.GetValueInt() != 1 || !Calm() || !ArrivalAllowed()
		Return false
	EndIf
	Actor local = HomeComer(akTown)
	Actor other = PickPartyMember(local)
	If local && other
		Arrived(local)
		Plan(local, other, local.GetDisplayName() + " is back in " + akTown.GetName() + ", the place " + local.GetDisplayName() + " calls home. Only " + local.GetDisplayName() + " speaks now: one short sentence to " + other.GetDisplayName() + " about being back.")
		Return true
	EndIf
	Keyword city = Game.GetFormFromFile(0x013168, "Skyrim.esm") as Keyword  ; LocTypeCity
	If !city || !akTown.HasKeyword(city) || !Due(akTown)
		Return false
	EndIf
	Actor a = PickPartyMember(None)
	Actor b = PickPartyMember(a)
	If !a || !b
		Return false
	EndIf
	Arrived(akTown)
	Plan(a, b, "The party just arrived in " + akTown.GetName() + ". " + a.GetDisplayName() + " speaks to " + b.GetDisplayName() + " about the city. Only " + a.GetDisplayName() + " speaks now: one short sentence.")
	Return true
EndFunction

; A party member here whose editor location lies in akTown and who has not had this banter in CITY_DAYS, or None.
Actor Function HomeComer(Location akTown)
	Actor[] party = MLWW_Native.Party()
	int i = 0
	While party && i < party.Length
		Actor a = party[i]
		If a && !a.IsInCombat() && Near(a) && Due(a) && MLWW_Util.TownOf(a.GetEditorLocation()) == akTown
			Return a
		EndIf
		i += 1
	EndWhile
	Return None
EndFunction

; Not had an arrival banter in CITY_DAYS (akSubject: a city or a party member).
bool Function Due(Form akSubject)
	Return Utility.GetCurrentGameTime() - StorageUtil.GetFloatValue(akSubject, KEY_ARRIVED, -1000.0) >= CITY_DAYS
EndFunction

; Fewer than ARRIVALS_PER_DAY arrival banters today.
bool Function ArrivalAllowed()
	Return StorageUtil.GetIntValue(None, KEY_ARRIVAL_DAY, -1) != MLWW_Util.Today() || StorageUtil.GetIntValue(None, KEY_ARRIVALS) < ARRIVALS_PER_DAY
EndFunction

; Counts an arrival banter for today and dates it on akSubject. Counted when planned: a dropped one still counts, so a
; busy day never retries.
Function Arrived(Form akSubject)
	int today = MLWW_Util.Today()
	If StorageUtil.GetIntValue(None, KEY_ARRIVAL_DAY, -1) != today
		StorageUtil.SetIntValue(None, KEY_ARRIVAL_DAY, today)
		StorageUtil.SetIntValue(None, KEY_ARRIVALS, 0)
	EndIf
	StorageUtil.AdjustIntValue(None, KEY_ARRIVALS, 1)
	StorageUtil.SetFloatValue(akSubject, KEY_ARRIVED, Utility.GetCurrentGameTime())
EndFunction

; The player alias (MLWW_BanterAlias) passes hits on; while a fight lasts the quest checks every 5 seconds whether it
; is over.
bool watchingFight
bool Function Watching()
	Return watchingFight
EndFunction

Function PlayerHit()
	; a trap, a stray arrow or a friendly spell is no fight; banter off: nothing to watch for
	If !PlayerRef.IsInCombat() || !MLWW_BanterOn || MLWW_BanterOn.GetValueInt() != 1
		Return
	EndIf
	If !watchingFight
		watchingFight = true
		fightCheckAt = Utility.GetCurrentRealTime() + 5.0
		Schedule()
	EndIf
EndFunction

Function FightOver()
	TwoOfTheParty("The fight just ended.")
EndFunction

Function TwoOfTheParty(string asWhat)
	If pendingA || talking || !Roll()  ; the dice first: no party search when nothing would be said
		Return
	EndIf
	Actor a = PickPartyMember(None)
	Actor b = PickPartyMember(a)
	If a && b
		Plan(a, b, asWhat + " " + a.GetDisplayName() + " speaks to " + b.GetDisplayName() + " about it. Only " + a.GetDisplayName() + " speaks now: one short sentence.")
	EndIf
EndFunction

; --- planning and the delayed start ----------------------------------------------------------------------------------

bool Function Roll()
	If !MLWW_BanterOn || MLWW_BanterOn.GetValueInt() != 1 || !Calm()
		Return false
	EndIf
	Return Utility.RandomInt(1, 100) <= MLWW_BanterChance.GetValueInt()
EndFunction

Function Plan(Actor akA, Actor akB, string asSeed)
	pendingA = akA
	pendingB = akB
	pendingSeed = asSeed
	pendingAt = Utility.GetCurrentRealTime() + Utility.RandomFloat(4.0, 8.0)
	Schedule()
EndFunction

; One update timer serves the fight watch, the delayed reaction and the talk end: each update does what is due and
; asks for the next one.
float fightCheckAt
float talkCheckAt

Event OnUpdate()
	float now = Utility.GetCurrentRealTime()
	If watchingFight && now >= fightCheckAt
		If PlayerRef.IsInCombat()
			fightCheckAt = now + 5.0
		Else
			watchingFight = false
			FightOver()
		EndIf
	EndIf
	If talking && now >= talkCheckAt
		CheckTalk()
	ElseIf pendingA && now >= pendingAt
		Fire()
	EndIf
	Schedule()
EndEvent

Function Schedule()
	float now = Utility.GetCurrentRealTime()
	float nextAt = 0.0
	If watchingFight
		nextAt = fightCheckAt
	EndIf
	If talking && (nextAt == 0.0 || talkCheckAt < nextAt)
		nextAt = talkCheckAt
	ElseIf !talking && pendingA && (nextAt == 0.0 || pendingAt < nextAt)
		nextAt = pendingAt
	EndIf
	If nextAt > 0.0
		If nextAt - now < 0.2
			RegisterForSingleUpdate(0.2)
		Else
			RegisterForSingleUpdate(nextAt - now)
		EndIf
	EndIf
EndFunction

Function Fire()
	Actor a = pendingA
	Actor b = pendingB
	string seed = pendingSeed
	pendingA = None
	pendingB = None
	string why = DropReason(a, b)
	If why
		MLWW_Util.Log("banter dropped: " + why)
		Return
	EndIf
	If !MLW_Pace.TrySpeak("banter", 1, a, COOLDOWN)
		MLWW_Util.Log("banter dropped by pacing")
		Return
	EndIf
	MantellaConversation c = Game.GetFormFromFile(0x03D41A, "Mantella.esp") as MantellaConversation
	If !c || c.IsRunning()
		MLW_Pace.Release("banter")  ; no talk started: the claim goes back
		Return
	EndIf
	JsonUtil.SetStringValue(BANTER_FILE, "seed", seed)
	JsonUtil.SetIntValue(BANTER_FILE, "active", 1)
	JsonUtil.Save(BANTER_FILE)
	talking = true
	linesSeen = 0
	linesWanted = 1
	If Utility.RandomInt(1, 100) <= 20
		linesWanted = 2
	EndIf
	talkStarted = Utility.GetCurrentRealTime()
	Actor[] actors = new Actor[2]
	actors[0] = a
	actors[1] = b
	c.Start()
	c.StartConversation(actors)
	Remember(a.GetDisplayName() + " to " + b.GetDisplayName() + ": " + seed)
	MLWW_Util.Log("banter: " + seed)
	talkCheckAt = talkStarted + MAX_TALK
EndFunction

; --- ending the talk -------------------------------------------------------------------------------------------------

Event OnMantellaLine(string asEventName, string asText, float afSeconds, Form akSpeaker)
	If !talking
		Return
	EndIf
	linesSeen += 1
	If linesSeen >= linesWanted
		talkCheckAt = Utility.GetCurrentRealTime() + afSeconds + 0.5
		Schedule()
	EndIf
EndEvent

Function CheckTalk()
	If linesSeen >= linesWanted || Utility.GetCurrentRealTime() - talkStarted >= MAX_TALK
		EndTalk()
	Else
		talkCheckAt = talkStarted + MAX_TALK
	EndIf
EndFunction

Function EndTalk()
	talking = false
	JsonUtil.SetIntValue(BANTER_FILE, "active", 0)
	JsonUtil.Save(BANTER_FILE)
	MantellaConversation c = Game.GetFormFromFile(0x03D41A, "Mantella.esp") as MantellaConversation
	If c && c.IsRunning() && !c.IsPlayerInConversation()
		c.EndConversation()
	EndIf
EndFunction

Event OnConversationEnded()
	If talking
		talking = false
		JsonUtil.SetIntValue(BANTER_FILE, "active", 0)
		JsonUtil.Save(BANTER_FILE)
	EndIf
EndEvent

; --- helpers ---------------------------------------------------------------------------------------------------------

; Why a planned banter can no longer start, or "" when it can.
string Function DropReason(Actor akA, Actor akB)
	If !Calm()
		Return "no longer calm (sneaking, fighting, a menu or a Mantella talk)"
	ElseIf !Near(akA) || !Near(akB)
		Return "a speaker is no longer near"
	ElseIf akA.IsInCombat() || akB.IsInCombat()
		Return "a speaker is fighting"
	ElseIf akA.GetCurrentScene() || akB.GetCurrentScene()
		Return "a speaker is in a scene"
	EndIf
	Return ""
EndFunction

bool Function Calm()
	If PlayerRef.IsSneaking() || PlayerRef.IsInCombat() || Utility.IsInMenuMode()
		Return false
	EndIf
	Quest c = Game.GetFormFromFile(0x03D41A, "Mantella.esp") as Quest
	Return !(c && c.IsRunning())
EndFunction

bool Function Near(Actor akActor)
	Return akActor && !akActor.IsDead() && akActor.Is3DLoaded() && akActor.GetDistance(PlayerRef) <= RADIUS
EndFunction

; A random party member near the player that is not akNot, or None.
Actor Function PickPartyMember(Actor akNot)
	; the plugin's own list of the party here (no reference scan; MiscUtil.ScanCellNPCs crashes the game in Skyrim VR)
	Actor[] near = MLWW_Native.Party()
	Actor[] party = new Actor[16]
	int n = 0
	int i = 0
	While near && i < near.Length && n < 16
		Actor a = near[i]
		If a && a != PlayerRef && a != akNot && !a.IsInCombat() && Near(a)
			party[n] = a
			n += 1
		EndIf
		i += 1
	EndWhile
	If n == 0
		Return None
	EndIf
	Return party[Utility.RandomInt(0, n - 1)]
EndFunction

Function Remember(string asLine)
	StorageUtil.StringListAdd(None, KEY_RECENT, asLine)
	While StorageUtil.StringListCount(None, KEY_RECENT) > 5
		StorageUtil.StringListRemoveAt(None, KEY_RECENT, 0)
	EndWhile
EndFunction

Event OnReportRequest()
	MLW_Hub hub = MLWW_Util.Hub()
	If !hub
		Return
	EndIf
	hub.ReportAdd("world banter", "on " + MLWW_BanterOn.GetValueInt() + ", chance " + MLWW_BanterChance.GetValueInt() + "%, pace: " + MLW_Pace.ReportText())
	int i = 0
	While i < StorageUtil.StringListCount(None, KEY_RECENT)
		hub.ReportAdd("world banter", "recent: " + StorageUtil.StringListGet(None, KEY_RECENT, i))
		i += 1
	EndWhile
EndEvent

; Testing: plan a reaction now, skipping the chance roll (DevBench).
Function TestReact(Actor akReactor, Actor akSpeaker)
	Plan(akReactor, akSpeaker, akReactor.GetDisplayName() + " heard " + akSpeaker.GetDisplayName() + " say that. Only " + akReactor.GetDisplayName() + " speaks now: one short sentence reacting to it.")
EndFunction
