Scriptname MLWW_Meetings extends MLWW_Job
{Mantella Living World - World: "since we last met". Each NPC keeps the day they last talked with the player and a
snapshot of the player's standing (fame and bounty in the NPC's hold, war side, Thane holds). When the NPC joins a
conversation on a later day, one line tells Mantella what changed since then, at most three things. The same day
sends nothing. The party at the player's side is kept too (every join, same day included), so the next meeting can say
who is gone (or has died) and who is new; a party member is not told this about their own party.
Local face: the game days the player spent in each city, town or settlement are counted (on each location change and
each join), and a townsperson (editor location in that town) is told once per change whether the player is a new face,
has been around on a few days, is a familiar face of some weeks, or owns a house there (the five vanilla city houses,
read from the HousePurchase quest).
What the NPC is doing (every join, also when they do not recognise the player): asleep or the furniture they were
using, being in their own home, shop or inn, and the player inside their home at night (22:00 to 6:00) where an
onlooker would call it trespass: never in an inn or shop, never for the household, the party or close friends; once a
night per NPC. Switch: int onlooker_remarks in MantellaLivingWorld/world_settings.json (missing = on).}

MLWW_State Property World Auto

string Property KEY_DAY = "MLWW_LastMetDay" AutoReadOnly
string Property KEY_SNAPSHOT = "MLWW_LastMetSnapshot" AutoReadOnly
int Property MAX_ITEMS = 3 AutoReadOnly
string Property KEY_PARTY = "MLWW_LastMetParty" AutoReadOnly          ; FormList: the party at the player's side then
string Property KEY_PARTY_KEPT = "MLWW_LastMetPartyKept" AutoReadOnly  ; 1 once a party was kept (older saves have none)
int Property MAX_PARTY_NAMES = 2 AutoReadOnly                         ; names told per group (gone, died, new)
string Property KEY_TOWN_DAYS = "MLWW_TownDays" AutoReadOnly    ; on a town Location: game days the player spent there
string Property KEY_TOWN_DAY = "MLWW_TownDay" AutoReadOnly      ; on a town Location: the last day counted
string Property KEY_LOCAL_TOLD = "MLWW_LocalTold" AutoReadOnly  ; on the NPC: local level last told, plus one
int Property SEEN_DAYS = 3 AutoReadOnly                         ; days in town before the player is no new face
int Property FAMILIAR_DAYS = 14 AutoReadOnly                    ; days in town for a familiar face
string Property KEY_NIGHT_TOLD = "MLWW_NightVisitTold" AutoReadOnly  ; on the NPC: the night (NightOf) the hour was last told

; Snapshot slots.
int Property SNAP_FAME = 0 AutoReadOnly
int Property SNAP_BOUNTY = 1 AutoReadOnly
int Property SNAP_WAR = 2 AutoReadOnly
int Property SNAP_THANE = 3 AutoReadOnly
int Property SNAP_HOLD = 4 AutoReadOnly

Function Register()
	RegisterForModEvent("MantellaConversation_NPC_Added", "OnNpcAdded")
EndFunction

Event OnNpcAdded(Form akActor)
	If StorageUtil.GetIntValue(None, "MLW_TimingOn", 0) == 1  ; speed testing (off by default): one stage-time row
		MiscUtil.WriteToFile("Data/SKSE/Plugins/StorageUtilData/MantellaLivingWorld/timing_game.csv", StorageUtil.GetIntValue(None, "MLW_TimingTalk", 0) + "," + Utility.GetCurrentRealTime() + ",MLWW_Meetings,OnNpcAdded_start,\n", true, false)
	EndIf
	Actor npc = akActor as Actor
	If !npc || npc == PlayerRef || npc.IsDead()
		Return
	EndIf
	MLWW_Util.Send("doing", Doing(npc))
	; before the first scan the values read 0: a snapshot stored now would later read as "became Thane"
	If !World.Ready()
		Return
	EndIf
	; Someone who does not know who the player is (hood, shadows) has no "since we last met"; the snapshot waits.
	MLWW_Recognition recognition = Game.GetFormFromFile(0x000802, "Mantella Living World - World.esp") as MLWW_Recognition
	string verdict = ""
	float at = StorageUtil.GetFloatValue(npc, "MLWW_VerdictAt", -1000.0)
	float now = Utility.GetCurrentRealTime()
	If at <= now && now - at < 10.0
		verdict = StorageUtil.GetStringValue(npc, "MLWW_Verdict")  ; Recognition worked it out for this join
	ElseIf recognition
		verdict = recognition.Verdict(npc)
	EndIf
	If recognition && recognition.Unrecognised(verdict)
		Return
	EndIf
	bool metBefore = StorageUtil.HasFloatValue(npc, KEY_DAY)
	; Annoyances, "Reminders" off (meeting_changes): the snapshot and the town count still move on, nothing is said
	bool tell = MLWW_Util.SettingOn("meeting_changes")
	string line = Changes(npc)
	If line != "" && tell
		MLWW_Util.Send("meetings", line)
	EndIf
	string localLine = LocalLine(npc, metBefore)
	If tell
		MLWW_Util.Send("meetings", localLine)
	EndIf
	If StorageUtil.GetIntValue(None, "MLW_TimingOn", 0) == 1  ; speed testing (off by default): one stage-time row
		MiscUtil.WriteToFile("Data/SKSE/Plugins/StorageUtilData/MantellaLivingWorld/timing_game.csv", StorageUtil.GetIntValue(None, "MLW_TimingTalk", 0) + "," + Utility.GetCurrentRealTime() + ",MLWW_Meetings,OnNpcAdded_end,\n", true, false)
	EndIf
EndEvent

; Works out the line for this meeting and stores the new snapshot. "" when there is nothing to say.
string Function Changes(Actor akNpc)
	float now = Utility.GetCurrentGameTime()
	int hold = World.ActorHold(akNpc)
	If hold < 0
		hold = World.CurrentHold()
	EndIf
	int[] snap = Snapshot(hold)
	Actor[] party = MLWW_Native.Party()
	If !StorageUtil.HasFloatValue(akNpc, KEY_DAY) || StorageUtil.IntListCount(akNpc, KEY_SNAPSHOT) != 5
		Store(akNpc, now, snap)
		StoreParty(akNpc, party)
		Return ""
	EndIf
	float last = StorageUtil.GetFloatValue(akNpc, KEY_DAY)
	If (last as int) == (now as int)
		StoreParty(akNpc, party)  ; who was with the player when they parted is what the next day compares with
		Return ""
	EndIf
	string[] items = new string[4]
	int n = 0
	string player = MLWW_Util.PlayerName()
	; The old snapshot's hold decides what "here" meant last time.
	int oldHold = StorageUtil.IntListGet(akNpc, KEY_SNAPSHOT, SNAP_HOLD)
	int oldThane = StorageUtil.IntListGet(akNpc, KEY_SNAPSHOT, SNAP_THANE)
	int newThane = snap[SNAP_THANE]
	int i = 0
	While i < 9 && n < MAX_ITEMS
		int bit = Math.LeftShift(1, i)
		If Math.LogicalAnd(newThane, bit) != 0 && Math.LogicalAnd(oldThane, bit) == 0
			items[n] = player + " became Thane of " + World.HoldText(i)
			n += 1
		EndIf
		i += 1
	EndWhile
	int oldWar = StorageUtil.IntListGet(akNpc, KEY_SNAPSHOT, SNAP_WAR)
	If n < MAX_ITEMS && snap[SNAP_WAR] != oldWar && snap[SNAP_WAR] != 0
		items[n] = player + " joined the " + WarName(snap[SNAP_WAR])
		n += 1
	EndIf
	string partyChange = ""
	If !akNpc.IsPlayerTeammate() && StorageUtil.GetIntValue(akNpc, KEY_PARTY_KEPT) == 1
		partyChange = PartyChange(akNpc, party, player)
	EndIf
	If n < MAX_ITEMS && partyChange != ""
		items[n] = partyChange
		n += 1
	EndIf
	StoreParty(akNpc, party)
	If n < MAX_ITEMS && oldHold == hold && hold >= 0
		int oldBounty = StorageUtil.IntListGet(akNpc, KEY_SNAPSHOT, SNAP_BOUNTY)
		int newBounty = snap[SNAP_BOUNTY]
		If newBounty > oldBounty
			items[n] = player + "'s bounty in " + World.HoldText(hold) + " rose from " + oldBounty + " to " + newBounty + " gold"
			n += 1
		ElseIf newBounty < oldBounty && newBounty == 0
			items[n] = player + "'s bounty in " + World.HoldText(hold) + " was cleared"
			n += 1
		ElseIf newBounty < oldBounty
			items[n] = player + "'s bounty in " + World.HoldText(hold) + " fell from " + oldBounty + " to " + newBounty + " gold"
			n += 1
		EndIf
	EndIf
	If n < MAX_ITEMS && oldHold == hold && hold >= 0 && snap[SNAP_FAME] > StorageUtil.IntListGet(akNpc, KEY_SNAPSHOT, SNAP_FAME)
		items[n] = player + " is better known in " + World.HoldText(hold) + " now"
		n += 1
	EndIf
	Store(akNpc, now, snap)
	If n == 0
		Return ""
	EndIf
	int days = (now as int) - (last as int)  ; calendar days, as the same-day test
	string when = days + " days ago"
	If days <= 1
		when = "yesterday"
	EndIf
	; A follower was at the player's side all along: the date is the last talk, not the last sight.
	string verb = " last saw "
	If akNpc.IsPlayerTeammate()
		verb = " last spoke with "
	EndIf
	string line = akNpc.GetDisplayName() + verb + player + " " + when + "; since then: "
	i = 0
	While i < n
		If i > 0
			line += "; "
		EndIf
		line += items[i]
		i += 1
	EndWhile
	Return line + "."
EndFunction

int[] Function Snapshot(int aiHold)
	int[] snap = new int[5]
	snap[SNAP_FAME] = World.Fame(aiHold)
	snap[SNAP_BOUNTY] = World.Bounty(aiHold)
	string side = World.WarSide()
	If side == "Legion"
		snap[SNAP_WAR] = 1
	ElseIf side == "Stormcloaks"
		snap[SNAP_WAR] = 2
	EndIf
	snap[SNAP_THANE] = World.ThaneMask()
	snap[SNAP_HOLD] = aiHold
	Return snap
EndFunction

Function Store(Actor akNpc, float afDay, int[] akSnap)
	StorageUtil.SetFloatValue(akNpc, KEY_DAY, afDay)
	StorageUtil.IntListClear(akNpc, KEY_SNAPSHOT)
	int i = 0
	While i < akSnap.Length
		StorageUtil.IntListAdd(akNpc, KEY_SNAPSHOT, akSnap[i])
		i += 1
	EndWhile
EndFunction

; ---------------------------------------------------------------------------
; What the NPC is doing
; ---------------------------------------------------------------------------

; One line of what an onlooker sees as the talk starts; "" when nothing stands out, and in a talk without the player
; (party banter).
string Function Doing(Actor akNpc)
	MantellaConversation talk = Game.GetFormFromFile(0x03D41A, "Mantella.esp") as MantellaConversation
	If talk && talk.IsRunning() && !talk.IsPlayerInConversation()
		Return ""
	EndIf
	string name = akNpc.GetDisplayName()
	string player = MLWW_Util.PlayerName()
	string out = Activity(akNpc, name, player)
	int place = OwnPlace(akNpc)
	If place >= 0
		string[] where = new string[3]
		where[0] = " is at home"
		where[1] = " is in their own shop"
		where[2] = " is in their own inn"
		out = JoinClause(out, name + where[place])
	EndIf
	If place == 0 && TellNightVisit(akNpc)
		out = JoinClause(out, "it is the middle of the night and " + player + " is inside " + name + "'s home")
	EndIf
	If out == ""
		Return ""
	EndIf
	Return out + "."
EndFunction

; Asleep, or the furniture in use (a chair, a forge, an alchemy lab), as an onlooker would see it.
string Function Activity(Actor akNpc, string asName, string asPlayer)
	If akNpc.GetSleepState() == 3
		Return asName + " was asleep"
	EndIf
	ObjectReference used = akNpc.GetFurnitureReference()
	If !used || !used.GetBaseObject() || used.GetBaseObject().GetName() == ""
		Return ""
	EndIf
	Return asName + " was using the " + used.GetBaseObject().GetName() + " when " + asPlayer + " began talking"
EndFunction

; Where akNpc stands in a cell they own (their base, or an owning faction they belong to) with the player in it:
; 0 home, 1 shop (LocTypeStore), 2 inn (LocTypeInn); -1 elsewhere.
int Function OwnPlace(Actor akNpc)
	Cell here = akNpc.GetParentCell()
	If !here || !here.IsInterior() || here != PlayerRef.GetParentCell() || !OwnsCell(akNpc, here)
		Return -1
	EndIf
	Location loc = akNpc.GetCurrentLocation()
	Keyword store = Game.GetFormFromFile(0x01CB86, "Skyrim.esm") as Keyword
	Keyword inn = Game.GetFormFromFile(0x01CB87, "Skyrim.esm") as Keyword
	If loc && inn && loc.HasKeyword(inn)
		Return 2
	ElseIf loc && store && loc.HasKeyword(store)
		Return 1
	EndIf
	Return 0
EndFunction

bool Function OwnsCell(Actor akNpc, Cell akCell)
	Faction owners = akCell.GetFactionOwner()
	Return akCell.GetActorOwner() == akNpc.GetActorBase() || (owners && akNpc.IsInFaction(owners))
EndFunction

; The player is in akNpc's home at night with no right to be: not in its owning faction, and akNpc is not of the
; household (MLWW_Pairs.Household: spouse, adopted child, steward), the party, close in Relationships or an ally
; (relationship rank 3 or more).
bool Function Trespass(Actor akNpc)
	float hour = Utility.GetCurrentGameTime()
	hour = (hour - (hour as int)) * 24.0
	If hour >= 6.0 && hour < 22.0
		Return false
	EndIf
	Faction owners = PlayerRef.GetParentCell().GetFactionOwner()
	If (owners && PlayerRef.IsInFaction(owners)) || akNpc.IsPlayerTeammate() || akNpc.GetRelationshipRank(PlayerRef) >= 3 || StorageUtil.GetIntValue(akNpc, "MRB_Close") > 0
		Return false
	EndIf
	MLWW_Pairs pairs = Game.GetFormFromFile(0x000803, "Mantella Living World - World.esp") as MLWW_Pairs
	Return !(pairs && pairs.Household(akNpc))
EndFunction

; The night-visit clause: once a night per NPC, and only while the player's onlooker_remarks switch is on
; (world_settings.json, missing = on). Later talks the same night say nothing more about the hour.
bool Function TellNightVisit(Actor akNpc)
	If !MLWW_Util.SettingOn("onlooker_remarks") || !Trespass(akNpc)
		Return false
	EndIf
	int night = NightOf(Utility.GetCurrentGameTime())
	If StorageUtil.GetIntValue(akNpc, KEY_NIGHT_TOLD, -1) == night
		Return false
	EndIf
	StorageUtil.SetIntValue(akNpc, KEY_NIGHT_TOLD, night)
	Return true
EndFunction

; The night a game time belongs to, as the day it began: the hours before 6:00 count with the evening before.
int Function NightOf(float afGameTime)
	Return (afGameTime - 0.25) as int
EndFunction

string Function JoinClause(string asOut, string asPart)
	If asOut == ""
		Return asPart
	EndIf
	Return asOut + "; " + asPart
EndFunction

; ---------------------------------------------------------------------------
; Local face
; ---------------------------------------------------------------------------

Function LocationChanged(Location akOldLoc, Location akNewLoc)
	CountTownDay(MLWW_Util.TownOf(akNewLoc))
EndFunction

; Counts today once for akTown.
Function CountTownDay(Location akTown)
	int today = MLWW_Util.Today()
	If !akTown || StorageUtil.GetIntValue(akTown, KEY_TOWN_DAY, -1) == today
		Return
	EndIf
	StorageUtil.SetIntValue(akTown, KEY_TOWN_DAY, today)
	StorageUtil.AdjustIntValue(akTown, KEY_TOWN_DAYS, 1)
EndFunction

; 0 new face, 1 seen around, 2 familiar face, 3 owns a house in akTown.
int Function LocalLevel(Location akTown, int aiHold)
	If OwnsCityHouse(akTown, aiHold)
		Return 3
	EndIf
	int days = StorageUtil.GetIntValue(akTown, KEY_TOWN_DAYS)
	If days >= FAMILIAR_DAYS
		Return 2
	ElseIf days >= SEEN_DAYS
		Return 1
	EndIf
	Return 0
EndFunction

; The vanilla house of the hold's city, bought from its steward (HousePurchaseScript: 1 bought, 2 visited). Only a city
; (LocTypeCity) has one; Hearthfire homes stand outside the towns.
bool Function OwnsCityHouse(Location akTown, int aiHold)
	Keyword city = Game.GetFormFromFile(0x013168, "Skyrim.esm") as Keyword
	HousePurchaseScript houses = Quest.GetQuest("HousePurchase") as HousePurchaseScript
	If !akTown || !city || !akTown.HasKeyword(city) || !houses
		Return false
	EndIf
	int[] owned = new int[5]  ; by hold index: Whiterun, Haafingar, Eastmarch, the Rift, the Reach
	owned[0] = houses.WhiterunHouseVar
	owned[1] = houses.SolitudeHouseVar
	owned[2] = houses.WindhelmHouseVar
	owned[3] = houses.RiftenHouseVar
	owned[4] = houses.MarkarthHouseVar
	Return aiHold >= 0 && aiHold < 5 && owned[aiHold] >= 1
EndFunction

; Once per change: for a townsperson in their own town, whether the player is a new face there, has been around, is a
; familiar face or owns a house there. "" for anyone else, for the party, and when nothing changed since they were told.
; Someone who met the player before (abMetBefore) is never told the player is a new face: the days are counted only
; since this version, so a long-time visitor would read as new.
string Function LocalLine(Actor akNpc, bool abMetBefore)
	Location town = MLWW_Util.TownOf(PlayerRef.GetCurrentLocation())
	If !town || akNpc.IsPlayerTeammate() || MLWW_Util.TownOf(akNpc.GetEditorLocation()) != town
		Return ""
	EndIf
	CountTownDay(town)
	int level = LocalLevel(town, World.HoldOfLocation(town))
	If StorageUtil.GetIntValue(akNpc, KEY_LOCAL_TOLD) == level + 1 || (level == 0 && abMetBefore)
		Return ""
	EndIf
	StorageUtil.SetIntValue(akNpc, KEY_LOCAL_TOLD, level + 1)
	string[] texts = new string[4]
	texts[0] = " is a new face in "
	texts[1] = " has been around on a few days in "
	texts[2] = " has been around for weeks and is a familiar face in "
	texts[3] = " owns a house in "
	Return MLWW_Util.PlayerName() + texts[level] + town.GetName() + "."
EndFunction

; Keeps who is at the player's side now (akNpc left out) on akNpc for the next meeting.
Function StoreParty(Actor akNpc, Actor[] akParty)
	StorageUtil.FormListClear(akNpc, KEY_PARTY)
	int i = 0
	While akParty && i < akParty.Length
		If akParty[i] && akParty[i] != akNpc
			StorageUtil.FormListAdd(akNpc, KEY_PARTY, akParty[i], false)
		EndIf
		i += 1
	EndWhile
	StorageUtil.SetIntValue(akNpc, KEY_PARTY_KEPT, 1)
EndFunction

; Who was at the player's side last time and is not now (or has died since), and who is new: one item, "" when the
; party is the same. A party member only waiting somewhere counts as not with the player, as an onlooker sees it.
string Function PartyChange(Actor akNpc, Actor[] akParty, string asPlayer)
	string[] gone = new string[2]
	string[] died = new string[2]
	string[] joined = new string[2]
	int goneCount = 0
	int diedCount = 0
	int joinedCount = 0
	int i = StorageUtil.FormListCount(akNpc, KEY_PARTY)
	While i > 0
		i -= 1
		Actor was = StorageUtil.FormListGet(akNpc, KEY_PARTY, i) as Actor
		If was && was.IsDead()
			diedCount = AddName(died, diedCount, was.GetDisplayName())
		ElseIf was && !InList(akParty, was)
			goneCount = AddName(gone, goneCount, was.GetDisplayName())
		EndIf
	EndWhile
	i = 0
	While akParty && i < akParty.Length
		If akParty[i] && akParty[i] != akNpc && !StorageUtil.FormListHas(akNpc, KEY_PARTY, akParty[i])
			joinedCount = AddName(joined, joinedCount, akParty[i].GetDisplayName())
		EndIf
		i += 1
	EndWhile
	string out = ""
	If goneCount > 0
		out = Names(gone, goneCount) + ", with " + asPlayer + " last time, " + IsAre(goneCount) + " not with them now"
	EndIf
	If diedCount > 0
		out = JoinPart(out, Names(died, diedCount) + ", with " + asPlayer + " last time, " + HasHave(diedCount) + " died since")
	EndIf
	If joinedCount > 0
		out = JoinPart(out, Names(joined, joinedCount) + " " + IsAre(joinedCount) + " with " + asPlayer + " now")
	EndIf
	Return out
EndFunction

bool Function InList(Actor[] akList, Actor akActor)
	Return akList && akList.Find(akActor) >= 0
EndFunction

; Adds asName while there is room and returns the new count; a full list still counts, for "and 2 others".
int Function AddName(string[] akNames, int aiCount, string asName)
	If aiCount < akNames.Length
		akNames[aiCount] = asName
	EndIf
	Return aiCount + 1
EndFunction

; "Lydia", "Lydia and Faendal", "Lydia, Faendal and 2 others".
string Function Names(string[] akNames, int aiCount)
	If aiCount == 1
		Return akNames[0]
	ElseIf aiCount == 2
		Return akNames[0] + " and " + akNames[1]
	EndIf
	int others = aiCount - MAX_PARTY_NAMES
	If others == 1
		Return akNames[0] + ", " + akNames[1] + " and 1 other"
	EndIf
	Return akNames[0] + ", " + akNames[1] + " and " + others + " others"
EndFunction

string Function JoinPart(string asOut, string asPart)
	If asOut == ""
		Return asPart
	EndIf
	Return asOut + ", and " + asPart
EndFunction

string Function IsAre(int aiCount)
	If aiCount == 1
		Return "is"
	EndIf
	Return "are"
EndFunction

string Function HasHave(int aiCount)
	If aiCount == 1
		Return "has"
	EndIf
	Return "have"
EndFunction

string Function WarName(int aiSide)
	If aiSide == 1
		Return "Imperial Legion"
	EndIf
	Return "Stormcloaks"
EndFunction
