Scriptname MRB_Family extends Quest
{Tells Mantella each conversation NPC's family and ties from the game's own
relationship records, through Relations Finder: parents, children, siblings,
cousins, spouse, partner, boss, workers and enemies. The lines need the
Relations Finder SKSE plugin. Kept in its own script so the other parts work
without it.
With Mantella Living World - World installed, a relative who died during the
playthrough gets the day, close family who died in the last 30 days are
grieved, and close family the player struck in that time are mentioned (World
keeps both days on the relative: MLWW_DiedDay, MLWW_StruckDay).
Also writes each NPC seen in a talk to ties.json (once a game day per NPC) for
the Integration Hub: name, home and ties, from powerofthree's Papyrus Extender
(base records, so relatives need not be loaded) and Relations Finder. With
neither installed nothing is written.}

Actor Property PlayerRef Auto

int Property MAX_NAMES = 4 AutoReadOnly  ; per kind of tie
float Property RECENT_DAYS = 30.0 AutoReadOnly
string Property TIES_FILE = "MantellaLivingWorld/ties.json" AutoReadOnly
string Property PO3_PLUGIN = "powerofthree's Papyrus Extender" AutoReadOnly
int Property MAX_TIES = 128 AutoReadOnly  ; per NPC in ties.json
string Property DIR = "MantellaLivingWorld/npc/" AutoReadOnly
string Property FACT_ADOPTED = "fact_maras_adopted" AutoReadOnly  ; fact_maras_ is this module's prefix in the Hub
string Property FACT_KIN = "fact_maras_kin_" AutoReadOnly  ; + the base id of the relative whose status changed

Event OnInit()
	Register()
EndEvent

Function Register()
	RegisterForModEvent("MantellaConversation_NPC_Added", "OnNpcAdded")
	RegisterForModEvent("maras_status_changed", "OnMarasStatusChanged")
	registeredVersion = REGISTER_VERSION
EndFunction

; Raised when Register() gains an event: older saves register again at the next join.
int Property REGISTER_VERSION = 2 AutoReadOnly
int registeredVersion = 0

Event OnNpcAdded(Form akActor)
	If StorageUtil.GetIntValue(None, "MLW_TimingOn", 0) == 1  ; speed testing (off by default): one stage-time row
		MiscUtil.WriteToFile("Data/SKSE/Plugins/StorageUtilData/MantellaLivingWorld/timing_game.csv", StorageUtil.GetIntValue(None, "MLW_TimingTalk", 0) + "," + Utility.GetCurrentRealTime() + ",MRB_Family,OnNpcAdded_start,\n", true, false)
	EndIf
	If registeredVersion != REGISTER_VERSION
		Register()
	EndIf
	Actor npc = akActor as Actor
	If !npc || npc == PlayerRef
		Return
	EndIf
	bool finder = SKSE.GetPluginVersion("RelationsFinder") >= 0
	If finder && PlayerInTalk()
		SendTies(npc)
	EndIf
	WriteAdoptedFact(npc)  ; also in a talk between NPCs: the file may hold another save's facts
	WriteKinFacts(npc)
	WriteTies(npc, finder)  ; last, so nothing is held up by it
	If StorageUtil.GetIntValue(None, "MLW_TimingOn", 0) == 1  ; speed testing (off by default): one stage-time row
		MiscUtil.WriteToFile("Data/SKSE/Plugins/StorageUtilData/MantellaLivingWorld/timing_game.csv", StorageUtil.GetIntValue(None, "MLW_TimingTalk", 0) + "," + Utility.GetCurrentRealTime() + ",MRB_Family,OnNpcAdded_end,\n", true, false)
	EndIf
EndEvent

Function SendTies(Actor npc)
	string ties = ""
	; Filled by Tie on the NPC itself: two NPCs joining one talk run this side by side.
	StorageUtil.UnsetStringValue(npc, "MRB_Grieving")
	StorageUtil.UnsetStringValue(npc, "MRB_Struck")
	; M.A.R.A.S makes an NPC the player's spouse or fiance without touching the game's own spouse records: the game's
	; spouse stays their husband or wife (no divorce between them ever happened), whom they left for the player.
	Actor[] spouses = TTRF_RelationsFinder.GetNpcRelationships(npc, "Spouse")
	string after = ""
	If MarasLoaded()
		If MARAS.IsNPCStatus(npc, "married")
			after = ", whom " + npc.GetDisplayName() + " left to marry the player"
		ElseIf MARAS.IsNPCStatus(npc, "engaged")
			after = ", though " + npc.GetDisplayName() + " is now engaged to the player"
		EndIf
	EndIf
	ties = Tie(npc, ties, "parent", TTRF_RelationsFinder.GetNpcRelationships(npc, "ParentChild", "primary"))
	ties = Tie(npc, ties, "child", TTRF_RelationsFinder.GetNpcRelationships(npc, "ParentChild", "secondary"))
	ties = Tie(npc, ties, "sibling", TTRF_RelationsFinder.GetNpcRelationships(npc, "Siblings"))
	ties = Tie(npc, ties, "cousin", TTRF_RelationsFinder.GetNpcRelationships(npc, "Cousins"))
	string withoutSpouse = ties
	ties = Tie(npc, ties, SpouseWord(spouses), spouses, after)
	If ties != withoutSpouse  ; the M.A.R.A.S note goes on the first of the spouse and partner ties only
		after = ""
	EndIf
	ties = Tie(npc, ties, "partner", TTRF_RelationsFinder.GetNpcRelationships(npc, "Courting"), after)
	ties = Tie(npc, ties, "works for", TTRF_RelationsFinder.GetNpcRelationships(npc, "BossEmployee", "primary"))
	ties = Tie(npc, ties, "employs", TTRF_RelationsFinder.GetNpcRelationships(npc, "BossEmployee", "secondary"))
	ties = Tie(npc, ties, "enemy of", TTRF_RelationsFinder.GetNpcRelationships(npc, "", "any", -4, -3))
	ties = Tie(npc, ties, "sworn enemy of", TTRF_RelationsFinder.GetNpcRelationships(npc, "", "any", -4, -4))
	If ties != ""
		AddMantellaEvent(npc.GetDisplayName() + "'s ties: " + ties + ".")
	EndIf
	string grieving = StorageUtil.GetStringValue(npc, "MRB_Grieving")
	string struckKin = StorageUtil.GetStringValue(npc, "MRB_Struck")
	StorageUtil.UnsetStringValue(npc, "MRB_Grieving")
	StorageUtil.UnsetStringValue(npc, "MRB_Struck")
	If !MRB_Text.FamilyGriefOn()  ; Integration Hub Annoyances, "Grudges" off
		grieving = ""
		struckKin = ""
	EndIf
	If grieving != ""
		AddMantellaEvent(npc.GetDisplayName() + " is grieving: " + grieving + ".")
	EndIf
	If struckKin != ""
		AddMantellaEvent(npc.GetDisplayName() + " knows that " + PlayerRef.GetDisplayName() + " struck " + struckKin + ".")
	EndIf
EndFunction

; "husband" or "wife" from the first spouse's sex, "spouse" when that is unknown.
string Function SpouseWord(Actor[] akSpouses)
	int i = 0
	While akSpouses && i < akSpouses.Length
		If akSpouses[i] && akSpouses[i] != PlayerRef
			int sex = akSpouses[i].GetActorBase().GetSex()
			If sex == 0
				Return "husband"
			ElseIf sex == 1
				Return "wife"
			EndIf
			Return "spouse"
		EndIf
		i += 1
	EndWhile
	Return "spouse"
EndFunction

bool Function MarasLoaded()
	Return Game.GetModByName("TT_MARAS.esp") != 255 || Game.GetLightModByName("TT_MARAS.esp") != 65535
EndFunction

; Mantella also sends NPC_Added for radiant talks between NPCs; those get no lines.
bool Function PlayerInTalk()
	MantellaConversation talk = Game.GetFormFromFile(0x03D41A, "Mantella.esp") as MantellaConversation
	Return talk && talk.IsRunning() && talk.IsPlayerInConversation()
EndFunction

; SpouseWord names a spouse "husband" or "wife": those are close too.
bool Function IsCloseKind(string asKind)
	Return asKind == "parent" || asKind == "child" || asKind == "sibling" || asKind == "spouse" || asKind == "husband" \
		|| asKind == "wife" || asKind == "partner" || asKind == "former spouse" || asKind == "former partner"
EndFunction

; "today", "yesterday" or "N days ago".
string Function DaysAgo(float afDay, float afNow)
	int days = (afNow as int) - (afDay as int)
	If days <= 0
		Return "today"
	ElseIf days == 1
		Return "yesterday"
	EndIf
	Return days + " days ago"
EndFunction

; Adds "their sibling Sven, who died 3 days ago" style text to a list.
string Function AddTo(string asList, string asText)
	If asList != ""
		Return asList + "; " + asText
	EndIf
	Return asText
EndFunction

; Adds "kind A, B (dead)" (then asAfter) to the list and grief or struck kin to akNpc's MRB_Grieving / MRB_Struck; the player is left out (Relationships' MARAS part covers them).
string Function Tie(Actor akNpc, string asTies, string asKind, Actor[] akActors, string asAfter = "")
	string names = ""
	int count = 0
	float now = Utility.GetCurrentGameTime()
	bool close = IsCloseKind(asKind)
	int i = 0
	While akActors && i < akActors.Length && count < MAX_NAMES
		Actor a = akActors[i]
		If a && a != PlayerRef
			string name = a.GetDisplayName()
			If a.IsDead()
				float died = StorageUtil.GetFloatValue(a, "MLWW_DiedDay", -1.0)
				If died >= 0.0
					name += " (died " + DaysAgo(died, now) + ")"
					If close && now - died <= RECENT_DAYS
						StorageUtil.SetStringValue(akNpc, "MRB_Grieving", AddTo(StorageUtil.GetStringValue(akNpc, "MRB_Grieving"), "their " + asKind + " " + a.GetDisplayName() + ", who died " + DaysAgo(died, now)))
					EndIf
				Else
					name += " (dead)"
				EndIf
			ElseIf close
				float struck = StorageUtil.GetFloatValue(a, "MLWW_StruckDay", -1.0)
				If struck >= 0.0 && now - struck <= RECENT_DAYS
					StorageUtil.SetStringValue(akNpc, "MRB_Struck", AddTo(StorageUtil.GetStringValue(akNpc, "MRB_Struck"), "their " + asKind + " " + a.GetDisplayName() + " " + DaysAgo(struck, now)))
				EndIf
			EndIf
			If names != ""
				names += ", "
			EndIf
			names += name
			count += 1
		EndIf
		i += 1
	EndWhile
	If names == ""
		Return asTies
	ElseIf asTies != ""
		asTies += "; "
	EndIf
	Return asTies + asKind + " " + names + asAfter
EndFunction

; Sends one event line to the running Mantella conversation and keeps the last ten (MRB_Sent) for troubleshooting.
Function AddMantellaEvent(string asText)
	int handle = ModEvent.Create("MantellaAddEvent")
	If handle
		ModEvent.PushString(handle, asText)
		ModEvent.Send(handle)
	EndIf
	StorageUtil.StringListAdd(None, "MRB_Sent", asText)
	While StorageUtil.StringListCount(None, "MRB_Sent") > 10
		StorageUtil.StringListRemoveAt(None, "MRB_Sent", 0)
	EndWhile
EndFunction

; ---- ties.json ----

; Writes akNpc's name, home and ties into ties.json under their base id, at most once a game day per NPC. Merged with
; what the file holds: a relative who is not loaded now is never dropped. po3 reads the base records (relatives need
; not be loaded) but cannot tell a parent from a child or a boss from a worker; Relations Finder tells those for
; loaded relatives, and a child or elder race tells the rest of parent and child. A tie neither can place is left out
; until one can.
Function WriteTies(Actor akNpc, bool abFinder)
	bool po3 = SKSE.GetPluginVersion(PO3_PLUGIN) >= 0
	int today = Utility.GetCurrentGameTime() as int
	If (!po3 && !abFinder) || StorageUtil.GetIntValue(akNpc, "MRB_TiesDay", -1) == today
		Return
	EndIf
	StorageUtil.SetIntValue(akNpc, "MRB_TiesDay", today)  ; first, so a second join the same moment skips
	ActorBase base = akNpc.GetActorBase()
	string id = "." + MRB_Text.Id6(base.GetFormID())
	string[] kinds = new string[128]
	string[] bases = new string[128]
	string[] names = new string[128]
	int n = 0
	int count = JsonUtil.PathCount(TIES_FILE, id + ".ties")
	int i = 0
	While i < count && n < MAX_TIES
		string row = id + ".ties[" + i + "]"
		kinds[n] = JsonUtil.GetPathStringValue(TIES_FILE, row + ".kind")
		bases[n] = JsonUtil.GetPathStringValue(TIES_FILE, row + ".base")
		names[n] = JsonUtil.GetPathStringValue(TIES_FILE, row + ".name")
		If kinds[n] != "" && bases[n] != ""
			n += 1
		EndIf
		i += 1
	EndWhile
	Actor[] parents
	Actor[] children
	If abFinder
		parents = TTRF_RelationsFinder.GetNpcRelationships(akNpc, "ParentChild", "primary")
		children = TTRF_RelationsFinder.GetNpcRelationships(akNpc, "ParentChild", "secondary")
		n = AddActors(kinds, bases, names, n, "parent", parents)
		n = AddActors(kinds, bases, names, n, "child", children)
		n = AddActors(kinds, bases, names, n, "sibling", TTRF_RelationsFinder.GetNpcRelationships(akNpc, "Siblings"))
		n = AddActors(kinds, bases, names, n, "cousin", TTRF_RelationsFinder.GetNpcRelationships(akNpc, "Cousins"))
		n = AddActors(kinds, bases, names, n, "spouse", TTRF_RelationsFinder.GetNpcRelationships(akNpc, "Spouse"))
		n = AddActors(kinds, bases, names, n, "courting", TTRF_RelationsFinder.GetNpcRelationships(akNpc, "Courting"))
		n = AddActors(kinds, bases, names, n, "works_for", TTRF_RelationsFinder.GetNpcRelationships(akNpc, "BossEmployee", "primary"))
		n = AddActors(kinds, bases, names, n, "employs", TTRF_RelationsFinder.GetNpcRelationships(akNpc, "BossEmployee", "secondary"))
		n = AddActors(kinds, bases, names, n, "enemy", TTRF_RelationsFinder.GetNpcRelationships(akNpc, "", "any", -4, -3))
		n = AddActors(kinds, bases, names, n, "enemy", TTRF_RelationsFinder.GetNpcRelationships(akNpc, "", "any", -4, -4))  ; the exact rank wins: -4 needs its own call
	EndIf
	If po3
		n = AddBases(kinds, bases, names, n, "spouse", PO3_SKSEFunctions.GetRelationships(base, Association(0x0142CA)))
		n = AddBases(kinds, bases, names, n, "courting", PO3_SKSEFunctions.GetRelationships(base, Association(0x01EE23)))
		n = AddBases(kinds, bases, names, n, "sibling", PO3_SKSEFunctions.GetRelationships(base, Association(0x0142C5)))
		n = AddBases(kinds, bases, names, n, "cousin", PO3_SKSEFunctions.GetRelationships(base, Association(0x0142C8)))
		ActorBase[] family = PO3_SKSEFunctions.GetRelationships(base, Association(0x0142C6))  ; ParentChild, either way
		i = 0
		While family && i < family.Length
			n = AddTie(kinds, bases, names, n, ParentOrChild(base, family[i], parents, children), family[i], "")
			i += 1
		EndWhile
	EndIf
	string home = ""
	Location place = akNpc.GetEditorLocation()
	If place && IsHome(place)
		home = place.GetName()
		If po3 && IsHousehold(place)
			n = AddHousehold(kinds, bases, names, n, akNpc, place)
		EndIf
	EndIf
	If home == ""
		home = JsonUtil.GetPathStringValue(TIES_FILE, id + ".home")
	EndIf
	string raw = "{\"name\":" + MRB_Text.Quote(akNpc.GetDisplayName()) + ",\"home\":" + MRB_Text.Quote(home) + ",\"day\":" + today + ",\"ties\":["
	i = 0
	While i < n
		If i > 0
			raw += ","
		EndIf
		raw += "{\"kind\":\"" + kinds[i] + "\",\"base\":\"" + bases[i] + "\",\"name\":" + MRB_Text.Quote(names[i]) + "}"
		i += 1
	EndWhile
	If JsonUtil.SetRawPathValue(TIES_FILE, id, raw + "]}")
		JsonUtil.Save(TIES_FILE)
	Else
		StorageUtil.UnsetIntValue(akNpc, "MRB_TiesDay")  ; try again at the next talk
	EndIf
EndFunction

AssociationType Function Association(int aiFormId)
	Return Game.GetFormFromFile(aiFormId, "Skyrim.esm") as AssociationType
EndFunction

; Adds a tie unless the same kind and base id is there; a known one gets the name it has now. Returns the new count.
int Function AddTie(string[] akKinds, string[] akBases, string[] akNames, int aiCount, string asKind, ActorBase akBase, string asName)
	If asKind == "" || !akBase || akBase == PlayerRef.GetActorBase()
		Return aiCount
	EndIf
	string id = MRB_Text.Id6(akBase.GetFormID())
	string name = asName
	If name == ""
		name = akBase.GetName()
	EndIf
	int i = 0
	While i < aiCount
		If akBases[i] == id && akKinds[i] == asKind
			If name != ""
				akNames[i] = name
			EndIf
			Return aiCount
		EndIf
		i += 1
	EndWhile
	If aiCount >= MAX_TIES
		Return aiCount
	EndIf
	akKinds[aiCount] = asKind
	akBases[aiCount] = id
	akNames[aiCount] = name
	Return aiCount + 1
EndFunction

int Function AddActors(string[] akKinds, string[] akBases, string[] akNames, int aiCount, string asKind, Actor[] akActors)
	int n = aiCount
	int i = 0
	While akActors && i < akActors.Length
		If akActors[i] && akActors[i] != PlayerRef
			n = AddTie(akKinds, akBases, akNames, n, asKind, akActors[i].GetActorBase(), akActors[i].GetDisplayName())
		EndIf
		i += 1
	EndWhile
	Return n
EndFunction

int Function AddBases(string[] akKinds, string[] akBases, string[] akNames, int aiCount, string asKind, ActorBase[] akList)
	int n = aiCount
	int i = 0
	While akList && i < akList.Length
		n = AddTie(akKinds, akBases, akNames, n, asKind, akList[i], "")
		i += 1
	EndWhile
	Return n
EndFunction

; "parent" or "child" for a ParentChild relative of akBase, "" when that cannot be told: Relations Finder's answer
; for a loaded relative first, then a child race on one side, then an elder race on one side.
string Function ParentOrChild(ActorBase akBase, ActorBase akRelative, Actor[] akParents, Actor[] akChildren)
	If !akRelative
		Return ""
	ElseIf HasBase(akParents, akRelative)
		Return "parent"
	ElseIf HasBase(akChildren, akRelative)
		Return "child"
	EndIf
	string own = RaceId(akBase)
	string theirs = RaceId(akRelative)
	bool ownChild = StringUtil.Find(own, "Child") >= 0
	bool theirChild = StringUtil.Find(theirs, "Child") >= 0
	If theirChild && !ownChild
		Return "child"
	ElseIf ownChild && !theirChild
		Return "parent"
	EndIf
	bool ownElder = StringUtil.Find(own, "Elder") >= 0
	bool theirElder = StringUtil.Find(theirs, "Elder") >= 0
	If theirElder && !ownElder
		Return "parent"
	ElseIf ownElder && !theirElder
		Return "child"
	EndIf
	Return ""
EndFunction

string Function RaceId(ActorBase akBase)
	Race r = akBase.GetRace()
	If r
		Return MiscUtil.GetRaceEditorID(r)
	EndIf
	Return ""
EndFunction

bool Function HasBase(Actor[] akActors, ActorBase akBase)
	int i = 0
	While akActors && i < akActors.Length
		If akActors[i] && akActors[i].GetActorBase() == akBase
			Return true
		EndIf
		i += 1
	EndWhile
	Return false
EndFunction

; A place someone lives: a house, dwelling, farm, inn, castle or the player's house (Skyrim.esm location types).
bool Function IsHome(Location akPlace)
	Return IsHousehold(akPlace) || HasLocType(akPlace, 0x01CB87) || HasLocType(akPlace, 0x01CD57)  ; Inn, Castle
EndFunction

; A home small enough that everyone placed in it lives together: house, dwelling, farm or the player's house. Inns and
; castles are left out (guests, guards and the court are not a household).
bool Function IsHousehold(Location akPlace)
	Return HasLocType(akPlace, 0x01CB85) || HasLocType(akPlace, 0x0130DC) || HasLocType(akPlace, 0x018EF0) \
		|| HasLocType(akPlace, 0x0FC1A3)  ; House, Dwelling, Farm, PlayerHouse
EndFunction

bool Function HasLocType(Location akPlace, int aiKeyword)
	Keyword k = Game.GetFormFromFile(aiKeyword, "Skyrim.esm") as Keyword
	Return k && akPlace.HasKeyword(k)
EndFunction

; Other people loaded now whose editor location is the same home (po3's high-process actor list, usually a few
; dozen). People living there who are not loaded now are added on a later day, when they are.
int Function AddHousehold(string[] akKinds, string[] akBases, string[] akNames, int aiCount, Actor akNpc, Location akPlace)
	Keyword npcType = Game.GetFormFromFile(0x013794, "Skyrim.esm") as Keyword  ; ActorTypeNPC
	Actor[] loaded = PO3_SKSEFunctions.GetActorsByProcessingLevel(0)
	int n = aiCount
	int i = 0
	While loaded && i < loaded.Length
		Actor other = loaded[i]
		If other && other != akNpc && other != PlayerRef && other.HasKeyword(npcType) && other.GetEditorLocation() == akPlace
			n = AddTie(akKinds, akBases, akNames, n, "household", other.GetActorBase(), other.GetDisplayName())
		EndIf
		i += 1
	EndWhile
	Return n
EndFunction

; ---- Adopted children (Hearthfire) ----

; Hearthfire's adoption quest (BYOHRelationshipAdoption) holds the player's adopted children (Child1, Child2), the
; spouse who lives with them (Spouse) and the house they live in (CurrentHomeHouse). An adopted child is told who
; their parents are and where home is; that spouse is told their children by name. Written into the NPC's file as a
; fact (it changes rarely, so it stays cached), saved only when it changed; "" removes it.
Function WriteAdoptedFact(Actor akNpc)
	If !akNpc.GetActorBase().IsUnique()
		Return  ; a generic NPC shares the file with every actor of that base
	EndIf
	string path = DIR + MRB_Text.Id6(akNpc.GetActorBase().GetFormID()) + ".json"
	string fact = AdoptedFact(akNpc)
	If JsonUtil.GetStringValue(path, FACT_ADOPTED) == fact
		Return
	ElseIf fact == ""
		JsonUtil.UnsetStringValue(path, FACT_ADOPTED)
	Else
		JsonUtil.SetStringValue(path, FACT_ADOPTED, fact)
	EndIf
	JsonUtil.Save(path)
EndFunction

string Function AdoptedFact(Actor akNpc)
	Quest adoption = Game.GetFormFromFile(0x0042B4, "HearthFires.esm") as Quest  ; BYOHRelationshipAdoption
	If !adoption || !adoption.IsRunning()
		Return ""
	EndIf
	Actor first = AliasActor(adoption, "Child1")
	Actor second = AliasActor(adoption, "Child2")
	Actor spouse = AliasActor(adoption, "Spouse")
	string home = ""
	LocationAlias house = adoption.GetAliasByName("CurrentHomeHouse") as LocationAlias
	If house && house.GetLocation()
		home = house.GetLocation().GetName()
	EndIf
	string line = ""
	If akNpc == first || akNpc == second
		line = ChildLine(akNpc, spouse, home)
	ElseIf akNpc == spouse
		line = SpouseLine(akNpc, first, second, home)
	EndIf
	If line == ""
		Return ""
	EndIf
	Return "-1|-1|2|" + line
EndFunction

; "Lucia was adopted by Hadvar and Ysolda, her parents; home is Breezehome."
string Function ChildLine(Actor akChild, Actor akSpouse, string asHome)
	string parents = PlayerRef.GetDisplayName()
	If akSpouse && !akSpouse.IsDead()
		parents += " and " + akSpouse.GetDisplayName()
	EndIf
	string line = akChild.GetDisplayName() + " was adopted by " + parents + ", who are their parents now"
	If asHome != ""
		line += "; home is " + asHome
	EndIf
	Return line + "."
EndFunction

; "Ysolda and the player have adopted Lucia and Sofie; they live at Breezehome." or "" with no living child.
string Function SpouseLine(Actor akSpouse, Actor akFirst, Actor akSecond, string asHome)
	string children = ""
	If akFirst && !akFirst.IsDead()
		children = akFirst.GetDisplayName()
	EndIf
	If akSecond && !akSecond.IsDead()
		children = MRB_Text.ListAdd(children, akSecond.GetDisplayName(), children != "")
	EndIf
	If children == ""
		Return ""
	EndIf
	string line = akSpouse.GetDisplayName() + " and the player have adopted " + children
	If asHome != ""
		line += "; the family lives at " + asHome
	EndIf
	Return line + "."
EndFunction

Actor Function AliasActor(Quest akQuest, string asName)
	ReferenceAlias found = akQuest.GetAliasByName(asName) as ReferenceAlias
	If found
		Return found.GetActorReference()
	EndIf
	Return None
EndFunction

; ---- Family hears of a marriage (M.A.R.A.S) ----

; When an NPC's M.A.R.A.S status with the player changes to engaged, married, divorced or jilted, their parents,
; children and siblings get one fact in their own file (fact_maras_kin_<that NPC's base id>), replaced on the next
; change, so a mother knows her daughter married the player. From powerofthree's Papyrus Extender (base records:
; relatives need not be loaded), else Relations Finder (loaded relatives). WriteKinFacts writes them anew as the
; relative joins a talk.
Event OnMarasStatusChanged(string asEventName, string asStatus, float afStatusEnum, Form akNpc)
	Actor npc = akNpc as Actor
	string news = KinNews(asStatus)
	If !npc || npc == PlayerRef || news == "" || asStatus != MARAS.GetNpcStatusName(npc)
		Return  ; also a tie between two other NPCs (2.x), not the status with the player
	EndIf
	ActorBase base = npc.GetActorBase()
	int today = Utility.GetCurrentGameTime() as int
	string factKey = FACT_KIN + MRB_Text.Id6(base.GetFormID())
	ActorBase[] kin = new ActorBase[12]
	string[] kinds = new string[12]
	int n = KinOf(npc, kin, kinds)
	int i = 0
	While i < n
		If kin[i] && kin[i].IsUnique() && kin[i] != PlayerRef.GetActorBase()
			string path = DIR + MRB_Text.Id6(kin[i].GetFormID()) + ".json"
			If !MRB_Text.FileIsOthers(kin[i], path)
				JsonUtil.SetStringValue(path, factKey, today + "|-1|2|" + KinText(npc, kinds[i], news))
				JsonUtil.Save(path)
			EndIf
		EndIf
		i += 1
	EndWhile
EndEvent

; asKind: what akPartner is to the relative who hears it.
string Function KinText(Actor akPartner, string asKind, string asNews)
	Return akPartner.GetDisplayName() + ", their " + KinWord(asKind, akPartner.GetActorBase()) + ", " + asNews + " the player"
EndFunction

; The file is shared by every save: akNpc's kin facts are made what M.A.R.A.S knows in this one (its few partners and
; exes of the player), and any other (another character's marriage, or one from after this save) is removed.
Function WriteKinFacts(Actor akNpc)
	string path = DIR + MRB_Text.Id6(akNpc.GetActorBase().GetFormID()) + ".json"
	If !akNpc.GetActorBase().IsUnique() || MRB_Text.FileIsOthers(akNpc.GetActorBase(), path)
		Return
	EndIf
	string[] factKeys = new string[12]
	string[] facts = new string[12]
	int count = 0
	If MarasLoaded()
		count = KinFacts(akNpc, path, factKeys, facts)
	EndIf
	bool changed = false
	string[] inFile = JsonUtil.PathMembers(path, ".string")  ; where JsonUtil keeps string values
	int i = 0
	While inFile && i < inFile.Length
		If StringUtil.Find(inFile[i], FACT_KIN) == 0 && factKeys.Find(inFile[i]) < 0
			JsonUtil.UnsetStringValue(path, inFile[i])
			changed = true
		EndIf
		i += 1
	EndWhile
	i = 0
	While i < count
		If JsonUtil.GetStringValue(path, factKeys[i]) != facts[i]
			JsonUtil.SetStringValue(path, factKeys[i], facts[i])
			changed = true
		EndIf
		i += 1
	EndWhile
	If changed
		JsonUtil.Save(path)
	EndIf
EndFunction

; Fills in the kin facts that are true for akNpc in this save; returns how many.
int Function KinFacts(Actor akNpc, string asPath, string[] akKeys, string[] akFacts)
	string[] statuses = KinStatuses()
	ActorBase[] kin = new ActorBase[12]
	string[] kinds = new string[12]
	bool looked = false
	int n = 0
	int s = 0
	While s < statuses.Length
		Actor[] partners = MARAS.GetNPCsByStatus(statuses[s])
		int i = 0
		While partners && i < partners.Length && n < akKeys.Length
			Actor partner = partners[i]
			If partner && partner != akNpc && partner != PlayerRef
				If !looked  ; most saves have no partner, or only a few: the relatives are looked up only then, once
					looked = true
					KinOf(akNpc, kin, kinds)
				EndIf
				string factKey = FACT_KIN + MRB_Text.Id6(partner.GetActorBase().GetFormID())
				string fact = KinFact(partner, statuses[s], kin, kinds, JsonUtil.GetStringValue(asPath, factKey))
				If fact != ""
					akKeys[n] = factKey
					akFacts[n] = fact
					n += 1
				EndIf
			EndIf
			i += 1
		EndWhile
		s += 1
	EndWhile
	Return n
EndFunction

; The fact about one partner for the NPC whose relatives are akKin (akKinds: what that NPC is to each), "" for none.
; asInFile: what the file says now; it stands for a relative that cannot be looked up here (Relations Finder finds only
; loaded ones), when it names the status of this save. A change nothing dated (from before this module) is not told,
; unless the file has it.
string Function KinFact(Actor akPartner, string asStatus, ActorBase[] akKin, string[] akKinds, string asInFile)
	string text = ""
	int bar = StringUtil.Find(asInFile, "|-1|2|")
	If bar >= 0
		text = StringUtil.Substring(asInFile, bar + 6)
	EndIf
	bool told = text != "" && StringUtil.Find(text, ", " + KinNews(asStatus) + " the player") >= 0
	int at = akKin.Find(akPartner.GetActorBase())
	If at >= 0
		text = KinText(akPartner, Inverse(akKinds[at]), KinNews(asStatus))
	ElseIf !told
		Return ""
	EndIf
	int day = StatusDay(akPartner, asStatus)
	If day < 0 && told
		day = StringUtil.Substring(asInFile, 0, bar) as int
		If day > Utility.GetCurrentGameTime() as int
			day = -1  ; another save's day
		EndIf
	ElseIf day < 0
		Return ""
	EndIf
	Return day + "|-1|2|" + text
EndFunction

; The game day akPartner's status with the player began, -1 when not known: MRB_MARAS keeps the wedding and engagement
; day, M.A.R.A.S the break-up time.
int Function StatusDay(Actor akPartner, string asStatus)
	If asStatus == "married"
		Return StorageUtil.GetIntValue(akPartner, "MRB_WeddingDay", -1)
	ElseIf asStatus == "engaged"
		Return StorageUtil.GetIntValue(akPartner, "MRB_EngagedDay", -1)
	EndIf
	Return StorageUtil.GetFloatValue(akPartner, "BrokeupTime", -1.0) as int
EndFunction

; The status changes a family is told of (KinNews has their words).
string[] Function KinStatuses()
	string[] statuses = new string[4]
	statuses[0] = "engaged"
	statuses[1] = "married"
	statuses[2] = "divorced"
	statuses[3] = "jilted"
	Return statuses
EndFunction

; The words for each status change, "" for a change their family is not told of.
string Function KinNews(string asStatus)
	string[] words = new string[4]
	words[0] = "became engaged to"
	words[1] = "married"
	words[2] = "divorced"
	words[3] = "had the engagement called off with"
	int i = KinStatuses().Find(asStatus)
	If i < 0
		Return ""
	EndIf
	Return words[i]
EndFunction

; Fills akKin with the NPC's parents, children and siblings and akKinds with what the NPC is to each ("child" for
; their parent, "parent" for their child, "sibling", or "" when po3 cannot tell parent from child). Returns the count.
int Function KinOf(Actor akNpc, ActorBase[] akKin, string[] akKinds)
	int n = 0
	ActorBase base = akNpc.GetActorBase()
	If SKSE.GetPluginVersion(PO3_PLUGIN) >= 0
		ActorBase[] family = PO3_SKSEFunctions.GetRelationships(base, Association(0x0142C6))  ; ParentChild, either way
		int i = 0
		While family && i < family.Length && n < akKin.Length
			akKin[n] = family[i]
			akKinds[n] = Inverse(ParentOrChild(base, family[i], None, None))
			n += 1
			i += 1
		EndWhile
		ActorBase[] siblings = PO3_SKSEFunctions.GetRelationships(base, Association(0x0142C5))
		i = 0
		While siblings && i < siblings.Length && n < akKin.Length
			akKin[n] = siblings[i]
			akKinds[n] = "sibling"
			n += 1
			i += 1
		EndWhile
		Return n
	ElseIf SKSE.GetPluginVersion("RelationsFinder") < 0
		Return 0
	EndIf
	n = AddKin(akKin, akKinds, n, TTRF_RelationsFinder.GetNpcRelationships(akNpc, "ParentChild", "primary"), "child")
	n = AddKin(akKin, akKinds, n, TTRF_RelationsFinder.GetNpcRelationships(akNpc, "ParentChild", "secondary"), "parent")
	Return AddKin(akKin, akKinds, n, TTRF_RelationsFinder.GetNpcRelationships(akNpc, "Siblings"), "sibling")
EndFunction

int Function AddKin(ActorBase[] akKin, string[] akKinds, int aiCount, Actor[] akActors, string asKind)
	int n = aiCount
	int i = 0
	While akActors && i < akActors.Length && n < akKin.Length
		If akActors[i]
			akKin[n] = akActors[i].GetActorBase()
			akKinds[n] = asKind
			n += 1
		EndIf
		i += 1
	EndWhile
	Return n
EndFunction

; What the NPC is to a relative who is their parent ("child"), child ("parent") or sibling.
string Function Inverse(string asKind)
	If asKind == "parent"
		Return "child"
	ElseIf asKind == "child"
		Return "parent"
	ElseIf asKind == "sibling"
		Return "sibling"
	EndIf
	Return ""
EndFunction

; "daughter", "son", "mother", "father", "sister", "brother", or "relative", from the NPC's sex.
string Function KinWord(string asKind, ActorBase akBase)
	int sex = akBase.GetSex()
	If sex != 0 && sex != 1
		Return "relative"
	EndIf
	string[] kinds = new string[3]
	string[] male = new string[3]
	string[] female = new string[3]
	kinds[0] = "child"
	male[0] = "son"
	female[0] = "daughter"
	kinds[1] = "parent"
	male[1] = "father"
	female[1] = "mother"
	kinds[2] = "sibling"
	male[2] = "brother"
	female[2] = "sister"
	int i = kinds.Find(asKind)
	If i < 0
		Return "relative"
	ElseIf sex == 0
		Return male[i]
	EndIf
	Return female[i]
EndFunction
