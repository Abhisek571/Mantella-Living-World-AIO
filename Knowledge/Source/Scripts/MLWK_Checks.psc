Scriptname MLWK_Checks extends Quest
{Mantella Living World - Knowledge: the game data world knowledge conditions need and Mantella's side cannot see.
When an NPC joins a Mantella conversation it reads MantellaLivingWorld/knowledge_checks.json (written by Mantella's
side from the knowledge packs in use) and writes MantellaLivingWorld/knowledge_checked.json: each listed global's
value ("global:<key>"), each listed quest's stage and whether it is completed ("stage:<id>", "done:<id>"), whether
the player owns each listed cell ("owned:<key>", see WriteOwnedCells), and the
listed factions this NPC is in ("factions:<base id>"), with the player's name and the day. It also writes the places
this NPC has been to with the player ("visited:<base id>", see NoteVisits), their best skills and the spells they
can cast ("skills:<base id>", "spells:<base id>", see WriteSkills), whether the people their knowledge names are
dead ("dead:<base id>", see WriteDeaths), and who rules each hold now (see WriteRulers).}

string Property CHECKS = "MantellaLivingWorld/knowledge_checks.json" AutoReadOnly
string Property CHECKED = "MantellaLivingWorld/knowledge_checked.json" AutoReadOnly
string Property MENTIONS = "MantellaLivingWorld/knowledge_mentions.json" AutoReadOnly  ; shipped, read only
string Property VISITED = "MLWK_Visited" AutoReadOnly  ; StorageUtil string list on each teammate (saved with the game)
int Property MAX_VISITED = 200 AutoReadOnly
float Property NEAR = 4096.0 AutoReadOnly  ; a teammate this close to the player came along (one waiting at home did not)
int Property NPC_TYPE = 43 AutoReadOnly  ; SKSE FormType kNPC: a cell counts its references by the type of their base
int Property TOP_SKILLS = 3 AutoReadOnly
int Property MIN_SKILL = 25 AutoReadOnly  ; below this a skill is nothing to speak of
int Property MAX_SPELLS = 4 AutoReadOnly  ; leveled mages carry dozens: the costliest few say enough

Event OnInit()
	Register()
EndEvent

Function Register()
	RegisterForModEvent("MantellaConversation_NPC_Added", "OnNpcAdded")
EndFunction

; The file is shared by every save and gained lists for every NPC ever met: only the lists of NPCs who joined in the
; last few minutes or are still in the talk are kept, their factions and the places they have been to with the player.
Function DropOldLists(Actor akNpc, string asBase)
	float now = Utility.GetCurrentRealTime()
	StorageUtil.SetFloatValue(None, "MLWK_ListAt_" + asBase, now)
	StorageUtil.SetFormValue(None, "MLWK_ListWho_" + asBase, akNpc)
	Faction talk = Game.GetFormFromFile(0x06FE24, "Mantella.esp") as Faction  ; MantellaConversationParticipantsFaction
	string[] lists = JsonUtil.PathMembers(CHECKED, ".stringList")
	int i = 0
	While lists && i < lists.Length
		string name = lists[i]
		int colon = StringUtil.Find(name, ":")
		string prefix = StringUtil.Substring(name, 0, colon + 1)
		string base = StringUtil.Substring(name, colon + 1)
		If colon > 0 && (prefix == "factions:" || prefix == "visited:" || prefix == "skills:" || prefix == "spells:") && base != asBase
			float at = StorageUtil.GetFloatValue(None, "MLWK_ListAt_" + base, -1000.0)
			Actor who = StorageUtil.GetFormValue(None, "MLWK_ListWho_" + base) as Actor
			bool stillTalking = talk && who && who.IsInFaction(talk)
			If !stillTalking && (at > now || now - at > 300.0)
				JsonUtil.StringListClear(CHECKED, name)
				JsonUtil.UnsetStringValue(CHECKED, name)
			EndIf
		EndIf
		i += 1
	EndWhile
EndFunction

; Places been with you: each teammate near the player gets the player's location added to their own list (StorageUtil
; on the actor, so it belongs to this save; the oldest go past MAX_VISITED). Called by MLWK_PlayerAlias a few seconds
; after a location change. Only the player's own cell is searched: teammates who came along are right there.
Function NoteVisits(Location akHere)
	Actor player = Game.GetPlayer()
	Cell here = player.GetParentCell()
	If !akHere || !here || akHere.GetName() == ""
		Return
	EndIf
	string place = akHere.GetName()
	int n = here.GetNumRefs(NPC_TYPE)
	int i = 0
	While i < n
		Actor mate = here.GetNthRef(i, NPC_TYPE) as Actor
		If mate && mate != player && mate.IsPlayerTeammate() && !mate.IsDead() && mate.GetDistance(player) < NEAR
			AddVisit(mate, place)
		EndIf
		i += 1
	EndWhile
EndFunction

Function AddVisit(Actor akMate, string asPlace)
	If StorageUtil.StringListFind(akMate, VISITED, asPlace) >= 0
		Return
	EndIf
	If StorageUtil.StringListCount(akMate, VISITED) >= MAX_VISITED
		StorageUtil.StringListPluck(akMate, VISITED, 0, "")
	EndIf
	StorageUtil.StringListAdd(akMate, VISITED, asPlace, false)
EndFunction

; The NPC's places been with the player into the checked file, for Mantella's side ("visited:<base id>").
Function WriteVisits(Actor akNpc, string asBase)
	string list = "visited:" + asBase
	JsonUtil.StringListClear(CHECKED, list)
	int n = StorageUtil.StringListCount(akNpc, VISITED)
	int i = 0
	While i < n
		JsonUtil.StringListAdd(CHECKED, list, StorageUtil.StringListGet(akNpc, VISITED, i), false)
		i += 1
	EndWhile
EndFunction

Event OnNpcAdded(Form akActor)
	If StorageUtil.GetIntValue(None, "MLW_TimingOn", 0) == 1  ; speed testing (off by default): one stage-time row
		MiscUtil.WriteToFile("Data/SKSE/Plugins/StorageUtilData/MantellaLivingWorld/timing_game.csv", StorageUtil.GetIntValue(None, "MLW_TimingTalk", 0) + "," + Utility.GetCurrentRealTime() + ",MLWK_Checks,OnNpcAdded_start,\n", true, false)
	EndIf
	Actor npc = akActor as Actor
	Actor player = Game.GetPlayer()
	If !npc || npc == player
		Return
	EndIf
	JsonUtil.Unload(CHECKS, false)  ; Mantella's side rewrites it when packs change: read it fresh
	JsonUtil.SetStringValue(CHECKED, "player", player.GetDisplayName())
	JsonUtil.SetIntValue(CHECKED, "day", Utility.GetCurrentGameTime() as int)
	int n = JsonUtil.StringListCount(CHECKS, "global_keys")
	int i = 0
	While i < n
		string globalKey = "global:" + JsonUtil.StringListGet(CHECKS, "global_keys", i)
		GlobalVariable g = Game.GetFormFromFile(JsonUtil.IntListGet(CHECKS, "global_ids", i), JsonUtil.StringListGet(CHECKS, "global_plugins", i)) as GlobalVariable
		If g
			JsonUtil.SetFloatValue(CHECKED, globalKey, g.GetValue())
		Else
			JsonUtil.UnsetFloatValue(CHECKED, globalKey)  ; plugin not loaded: the condition counts as not met
		EndIf
		i += 1
	EndWhile
	n = JsonUtil.StringListCount(CHECKS, "quests")
	i = 0
	While i < n
		string id = JsonUtil.StringListGet(CHECKS, "quests", i)
		Quest q = Quest.GetQuest(id)
		If q
			JsonUtil.SetIntValue(CHECKED, "stage:" + id, q.GetStage())
			JsonUtil.SetIntValue(CHECKED, "done:" + id, q.IsCompleted() as int)
		Else
			JsonUtil.UnsetIntValue(CHECKED, "stage:" + id)
			JsonUtil.UnsetIntValue(CHECKED, "done:" + id)
		EndIf
		i += 1
	EndWhile
	WriteOwnedCells()
	string base = BaseId(npc)
	DropOldLists(npc, base)
	WriteVisits(npc, base)
	WriteSkills(npc, base)
	WriteDeaths(base)
	WriteRulers()
	string list = "factions:" + base
	JsonUtil.StringListClear(CHECKED, list)
	n = JsonUtil.StringListCount(CHECKS, "faction_keys")
	i = 0
	While i < n
		Faction f = Game.GetFormFromFile(JsonUtil.IntListGet(CHECKS, "faction_ids", i), JsonUtil.StringListGet(CHECKS, "faction_plugins", i)) as Faction
		If f && npc.IsInFaction(f)
			JsonUtil.StringListAdd(CHECKED, list, JsonUtil.StringListGet(CHECKS, "faction_keys", i), false)
		EndIf
		i += 1
	EndWhile
	JsonUtil.Save(CHECKED)
	If StorageUtil.GetIntValue(None, "MLW_TimingOn", 0) == 1  ; speed testing (off by default): one stage-time row
		MiscUtil.WriteToFile("Data/SKSE/Plugins/StorageUtilData/MantellaLivingWorld/timing_game.csv", StorageUtil.GetIntValue(None, "MLW_TimingTalk", 0) + "," + Utility.GetCurrentRealTime() + ",MLWK_Checks,OnNpcAdded_end,\n", true, false)
	EndIf
EndEvent

;------------------------------------------------------------------------------------------------------------------
; Skills and spells the NPC really has: their best skills (base values, no fortify effects, MIN_SKILL or more) and up
; to MAX_SPELLS castable spells (a magicka cost, not a constant effect: no abilities, powers or diseases), costliest
; first, from their own spell list and the spells added to them since.
;------------------------------------------------------------------------------------------------------------------
string[] skillValues
string[] skillNames

Function SetupSkills()
	If skillValues && skillValues.Length == 18
		Return
	EndIf
	skillValues = new string[18]
	skillNames = new string[18]
	SetSkill(0, "OneHanded", "One-handed")
	SetSkill(1, "TwoHanded", "Two-handed")
	SetSkill(2, "Marksman", "Archery")
	SetSkill(3, "Block", "Block")
	SetSkill(4, "Smithing", "Smithing")
	SetSkill(5, "HeavyArmor", "Heavy Armor")
	SetSkill(6, "LightArmor", "Light Armor")
	SetSkill(7, "Pickpocket", "Pickpocket")
	SetSkill(8, "Lockpicking", "Lockpicking")
	SetSkill(9, "Sneak", "Sneak")
	SetSkill(10, "Alchemy", "Alchemy")
	SetSkill(11, "Speechcraft", "Speech")
	SetSkill(12, "Alteration", "Alteration")
	SetSkill(13, "Conjuration", "Conjuration")
	SetSkill(14, "Destruction", "Destruction")
	SetSkill(15, "Illusion", "Illusion")
	SetSkill(16, "Restoration", "Restoration")
	SetSkill(17, "Enchanting", "Enchanting")
EndFunction

Function SetSkill(int aiIndex, string asValue, string asName)
	skillValues[aiIndex] = asValue
	skillNames[aiIndex] = asName
EndFunction

Function WriteSkills(Actor akNpc, string asBase)
	SetupSkills()
	string skills = "skills:" + asBase
	JsonUtil.StringListClear(CHECKED, skills)
	float[] values = new float[18]
	int i = 0
	While i < 18
		values[i] = akNpc.GetBaseActorValue(skillValues[i])
		i += 1
	EndWhile
	int picked = 0
	While picked < TOP_SKILLS
		int best = -1
		i = 0
		While i < 18
			If values[i] >= MIN_SKILL && (best < 0 || values[i] > values[best])
				best = i
			EndIf
			i += 1
		EndWhile
		If best < 0
			picked = TOP_SKILLS
		Else
			JsonUtil.StringListAdd(CHECKED, skills, skillNames[best], false)
			values[best] = -1.0
			picked += 1
		EndIf
	EndWhile
	WriteSpells(akNpc, "spells:" + asBase)
EndFunction

Function WriteSpells(Actor akNpc, string asList)
	JsonUtil.StringListClear(CHECKED, asList)
	Spell[] found = new Spell[128]
	int[] costs = new int[128]  ; each spell's magicka cost, read once
	int count = 0
	ActorBase base = akNpc.GetLeveledActorBase()  ; templated NPCs get their spells from the template
	int n = 0
	If base
		n = base.GetSpellCount()
	EndIf
	int i = 0
	While i < n && count < 128
		count = AddCastable(found, costs, count, base.GetNthSpell(i))
		i += 1
	EndWhile
	n = akNpc.GetSpellCount()
	i = 0
	While i < n && count < 128
		count = AddCastable(found, costs, count, akNpc.GetNthSpell(i))
		i += 1
	EndWhile
	int written = 0
	While written < MAX_SPELLS && written < count
		int best = -1
		i = 0
		While i < count
			If found[i] && (best < 0 || costs[i] > costs[best])
				best = i
			EndIf
			i += 1
		EndWhile
		If best < 0
			written = MAX_SPELLS
		Else
			JsonUtil.StringListAdd(CHECKED, asList, found[best].GetName(), false)
			found[best] = None
			written += 1
		EndIf
	EndWhile
EndFunction

; Adds a spell the NPC can cast (see WriteSkills) once; returns the new count.
int Function AddCastable(Spell[] akFound, int[] aiCosts, int aiCount, Spell akSpell)
	If !akSpell || akFound.Find(akSpell) >= 0 || akSpell.GetName() == ""
		Return aiCount
	EndIf
	int cost = akSpell.GetMagickaCost()
	If cost <= 0
		Return aiCount
	EndIf
	MagicEffect effect = akSpell.GetNthEffectMagicEffect(0)
	If !effect || effect.GetCastingType() == 0  ; constant effect: an ability
		Return aiCount
	EndIf
	akFound[aiCount] = akSpell
	aiCosts[aiCount] = cost
	Return aiCount + 1
EndFunction

;------------------------------------------------------------------------------------------------------------------
; Who rules the hold now. The civil war installs a Jarl by adding them to GovRuling and exiles the other side's
; (CWGovernmentScript.InstallActor / ExileActor), so each hold's two Jarls are checked by their placed refs in
; Skyrim.esm. Haafingar never changes hands. Only a hold no longer ruled by its starting Jarl is written:
; "ruler:<hold>" (the new Jarl), "ruler_was:<hold>" (the starting one) and "ruler_day:<hold>" (the day this side
; first saw it, -1 for holds that had already changed hands when this check was added).
;------------------------------------------------------------------------------------------------------------------
string[] rulerHolds
int[] rulerStart
int[] rulerOther

Function SetupRulers()
	If rulerHolds && rulerHolds.Length == 8
		Return
	EndIf
	rulerHolds = new string[8]
	rulerStart = new int[8]
	rulerOther = new int[8]
	SetRulers(0, "Whiterun Hold", 0x01A677, 0x01A6A1)  ; Balgruuf the Greater, Vignar Gray-Mane
	SetRulers(1, "Falkreath Hold", 0x019822, 0x01981B)  ; Siddgeir, Dengeir of Stuhn
	SetRulers(2, "Hjaalmarch", 0x01AA66, 0x01AA57)  ; Idgrod Ravencrone, Sorli the Builder
	SetRulers(3, "The Reach", 0x019903, 0x0198E3)  ; Igmund, Thongvor Silver-Blood
	SetRulers(4, "The Rift", 0x019DEA, 0x019DD1)  ; Laila Law-Giver, Maven Black-Briar
	SetRulers(5, "The Pale", 0x01A6C0, 0x01A6B8)  ; Skald the Elder, Brina Merilis
	SetRulers(6, "Winterhold", 0x01C1B5, 0x01C190)  ; Korir, Kraldar
	SetRulers(7, "Eastmarch", 0x01B131, 0x01B117)  ; Ulfric Stormcloak, Brunwulf Free-Winter
EndFunction

Function SetRulers(int aiIndex, string asHold, int aiStartRef, int aiOtherRef)
	rulerHolds[aiIndex] = asHold
	rulerStart[aiIndex] = aiStartRef
	rulerOther[aiIndex] = aiOtherRef
EndFunction

Function WriteRulers()
	SetupRulers()
	Faction ruling = Game.GetFormFromFile(0x03662A, "Skyrim.esm") as Faction  ; GovRuling
	bool firstLook = StorageUtil.GetIntValue(None, "MLWK_RulersSeen", 0) == 0
	int day = Utility.GetCurrentGameTime() as int
	int i = 0
	While i < rulerHolds.Length
		string hold = rulerHolds[i]
		Actor start = Game.GetFormFromFile(rulerStart[i], "Skyrim.esm") as Actor
		Actor other = Game.GetFormFromFile(rulerOther[i], "Skyrim.esm") as Actor
		If ruling && start && other && !other.IsDead() && other.GetFactionRank(ruling) >= 0 && start.GetFactionRank(ruling) < 0
			If StorageUtil.GetIntValue(None, "MLWK_RulerDay_" + hold, -2) == -2
				If firstLook
					StorageUtil.SetIntValue(None, "MLWK_RulerDay_" + hold, -1)
				Else
					StorageUtil.SetIntValue(None, "MLWK_RulerDay_" + hold, day)
				EndIf
			EndIf
			JsonUtil.SetStringValue(CHECKED, "ruler:" + hold, other.GetDisplayName())
			JsonUtil.SetStringValue(CHECKED, "ruler_was:" + hold, start.GetDisplayName())
			JsonUtil.SetIntValue(CHECKED, "ruler_day:" + hold, StorageUtil.GetIntValue(None, "MLWK_RulerDay_" + hold, -1))
		Else
			StorageUtil.UnsetIntValue(None, "MLWK_RulerDay_" + hold)
			JsonUtil.UnsetStringValue(CHECKED, "ruler:" + hold)
			JsonUtil.UnsetStringValue(CHECKED, "ruler_was:" + hold)
			JsonUtil.UnsetIntValue(CHECKED, "ruler_day:" + hold)
		EndIf
		i += 1
	EndWhile
	StorageUtil.SetIntValue(None, "MLWK_RulersSeen", 1)
EndFunction

; "owned:" conditions: whether the player owns each listed cell ("owned:<key>"). A bought house is owned by
; PlayerFaction (HousePurchaseScript.PurchaseHouse); the vanilla house cells start with no owner.
Function WriteOwnedCells()
	Faction playerFaction = Game.GetFormFromFile(0x000DB1, "Skyrim.esm") as Faction  ; PlayerFaction
	int n = JsonUtil.StringListCount(CHECKS, "cell_keys")
	int i = 0
	While i < n
		string cellKey = "owned:" + JsonUtil.StringListGet(CHECKS, "cell_keys", i)
		Cell house = Game.GetFormFromFile(JsonUtil.IntListGet(CHECKS, "cell_ids", i), JsonUtil.StringListGet(CHECKS, "cell_plugins", i)) as Cell
		If house && playerFaction
			JsonUtil.SetIntValue(CHECKED, cellKey, (house.GetFactionOwner() == playerFaction) as int)
		Else
			JsonUtil.UnsetIntValue(CHECKED, cellKey)  ; plugin not loaded: the condition counts as not met
		EndIf
		i += 1
	EndWhile
EndFunction

;------------------------------------------------------------------------------------------------------------------
; Knowledge that names dead people stays true: for each person this NPC's knowledge lines name (MENTIONS, built by
; tools/build_mentions.py: "<name>|<base id>"), whether they are dead ("dead:<base id>"). The person is the base
; record with that id in Skyrim.esm or a DLC whose name starts with the name the lines use; a named NPC has one actor,
; so a dead count above 0 means they are dead.
;------------------------------------------------------------------------------------------------------------------
Function WriteDeaths(string asBase)
	int n = JsonUtil.StringListCount(MENTIONS, asBase)
	int i = 0
	While i < n
		string entry = JsonUtil.StringListGet(MENTIONS, asBase, i)
		int bar = StringUtil.Find(entry, "|")
		If bar > 0
			string id = StringUtil.Substring(entry, bar + 1)
			ActorBase person = FindPerson(StringUtil.Substring(entry, 0, bar), HexValue(id))
			If person
				JsonUtil.SetIntValue(CHECKED, "dead:" + id, (person.GetDeadCount() > 0) as int)
			Else
				JsonUtil.UnsetIntValue(CHECKED, "dead:" + id)  ; unknown: their lines stay
			EndIf
		EndIf
		i += 1
	EndWhile
EndFunction

ActorBase Function FindPerson(string asName, int aiId)
	ActorBase person = NamedBase(asName, aiId, "Skyrim.esm")
	If !person
		person = NamedBase(asName, aiId, "Dawnguard.esm")
	EndIf
	If !person
		person = NamedBase(asName, aiId, "Dragonborn.esm")
	EndIf
	If !person
		person = NamedBase(asName, aiId, "HearthFires.esm")
	EndIf
	Return person
EndFunction

ActorBase Function NamedBase(string asName, int aiId, string asPlugin)
	If aiId <= 0 || Game.GetModByName(asPlugin) == 255
		Return None
	EndIf
	ActorBase person = Game.GetFormFromFile(aiId, asPlugin) as ActorBase
	If person && StringUtil.Find(person.GetName(), asName) == 0
		Return person
	EndIf
	Return None
EndFunction

; A hex string ("013BA2") as a number; 0 for anything else.
int Function HexValue(string asHex)
	string digits = "0123456789ABCDEF"
	int value = 0
	int i = 0
	int n = StringUtil.GetLength(asHex)
	While i < n
		int digit = StringUtil.Find(digits, StringUtil.GetNthChar(asHex, i))
		If digit < 0
			Return 0
		EndIf
		value = value * 16 + digit
		i += 1
	EndWhile
	Return value
EndFunction

; The NPC's base id as the Integration Hub names their file: the last 6 hex digits of the base form id.
string Function BaseId(Actor akNpc)
	string digits = "0123456789ABCDEF"
	int value = akNpc.GetActorBase().GetFormID()
	string out = ""
	int i = 2
	While i < 8
		out += StringUtil.GetNthChar(digits, Math.LogicalAnd(Math.RightShift(value, 28 - i * 4), 15))
		i += 1
	EndWhile
	Return out
EndFunction
