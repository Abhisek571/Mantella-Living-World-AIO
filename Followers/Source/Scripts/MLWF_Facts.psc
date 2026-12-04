Scriptname MLWF_Facts Hidden
{Mantella Living World - Followers: life in the party as facts in each follower's Living World file
(MantellaLivingWorld/npc/<base id>.json, keys fact_mlwf_*, "day|expires_day|priority|text", read by the Integration
Hub, which dates them). Standing orders, the rest of the party, time spent together, growth since joining, the player's habits the follower
has seen, and a wait or a dismissal that just ended. The numbers are kept on the actor in StorageUtil, so they belong to the save.
Waits and dismissals given through NFF's own menu are seen when a talk starts: the day first seen is then a lower
bound ("at least"); this mod's own orders stamp the exact day. Each fact is said once per change, never every reply;
a wait or a dismissal that ended is told once as an event line, to the talk the follower is in.
Switches (1 on, 0 off; all on by default) in MantellaLivingWorld/followers_settings.json: orders, party, history
(days together and growth), waited (left waiting, sent away), habits, own_leave (set by the Integration Hub's
Annoyances group "Losing favour", off by default: then a member is told to stay until the player sends them away, and
someone who travelled in the party before that they may join again when asked; the Integration Hub drops a leave
order the player did not ask for).}

; ---------------------------------------------------------------------------
; Settings and small helpers
; ---------------------------------------------------------------------------

string Function SettingsFile() global
	Return "MantellaLivingWorld/followers_settings.json"
EndFunction

bool Function IsOn(string asSwitch) global
	Return JsonUtil.GetIntValue(SettingsFile(), asSwitch, 1) != 0
EndFunction

; Today as a whole game day (the Integration Hub dates facts by it).
int Function Today() global
	Return Utility.GetCurrentGameTime() as int
EndFunction

string Function PlayerName() global
	Return Game.GetPlayer().GetDisplayName()
EndFunction

; Where the actor is: the location's name, else the cell's, else "".
string Function PlaceOf(Actor akActor) global
	Location here = akActor.GetCurrentLocation()
	If here && here.GetName() != ""
		Return here.GetName()
	EndIf
	Cell room = akActor.GetParentCell()
	If room && room.GetName() != ""
		Return room.GetName()
	EndIf
	Return ""
EndFunction

; " at Riverwood", or "" with no place.
string Function AtPlace(string asPlace) global
	If asPlace == ""
		Return ""
	EndIf
	Return " at " + asPlace
EndFunction

; "1 day", "12 days".
string Function Days(int aiDays) global
	If aiDays == 1
		Return "1 day"
	EndIf
	Return aiDays + " days"
EndFunction

; "today", "yesterday", "12 days ago".
string Function Ago(int aiDays) global
	If aiDays <= 0
		Return "today"
	ElseIf aiDays == 1
		Return "yesterday"
	EndIf
	Return aiDays + " days ago"
EndFunction

; How long, from a stamp: exact days, or "at least" when the day is only when it was first seen.
string Function Span(int aiDays, bool abExact) global
	If abExact
		Return Days(aiDays)
	EndIf
	Return "at least " + Days(aiDays)
EndFunction

; Non-empty parts joined with asGlue.
string Function JoinParts(string[] akParts, string asGlue) global
	string out = ""
	int i = 0
	While i < akParts.Length
		If akParts[i] != ""
			If out != ""
				out += asGlue
			EndIf
			out += akParts[i]
		EndIf
		i += 1
	EndWhile
	Return out
EndFunction

; ---------------------------------------------------------------------------
; Stamps on the actor (StorageUtil): <prefix>Day, <prefix>Place, <prefix>Exact
; ---------------------------------------------------------------------------

Function Stamp(Actor akActor, string asPrefix, bool abExact) global
	StorageUtil.SetIntValue(akActor, asPrefix + "Day", Today())
	StorageUtil.SetStringValue(akActor, asPrefix + "Place", PlaceOf(akActor))
	StorageUtil.SetIntValue(akActor, asPrefix + "Exact", abExact as int)
EndFunction

Function ClearStamp(Actor akActor, string asPrefix) global
	StorageUtil.UnsetIntValue(akActor, asPrefix + "Day")
	StorageUtil.UnsetStringValue(akActor, asPrefix + "Place")
	StorageUtil.UnsetIntValue(akActor, asPrefix + "Exact")
EndFunction

; Something that just ended (a wait, a dismissal) or a growth step: asEvent is told once to the talk the follower is
; in (TakeNote), asFact goes into their file for a few days (RecentFact). <prefix>Text and <prefix>Day hold the fact.
Function Remember(Actor akActor, string asPrefix, string asEvent, string asFact) global
	StorageUtil.SetStringValue(akActor, asPrefix + "Text", asFact)
	StorageUtil.SetIntValue(akActor, asPrefix + "Day", Today())
	If asEvent == ""
		Return
	EndIf
	string waiting = StorageUtil.GetStringValue(akActor, "MLWF_Note")
	If waiting != ""
		waiting += " "
	EndIf
	StorageUtil.SetStringValue(akActor, "MLWF_Note", waiting + asEvent)
EndFunction

; The event lines waiting for this follower's next talk ("" none); forgets them.
string Function TakeNote(Actor akActor) global
	string note = StorageUtil.GetStringValue(akActor, "MLWF_Note")
	If note != ""
		StorageUtil.UnsetStringValue(akActor, "MLWF_Note")
	EndIf
	Return note
EndFunction

; ---------------------------------------------------------------------------
; The stay in the party
; ---------------------------------------------------------------------------

; A party member, recruited or seen now. Starts their stay (the first stay also takes the growth snapshot). One who was
; sent away a day or more ago gets a note that they are back. MLWF_Looked (set after the first look at the party) tells
; a real join from a member who was already there when this version first looked.
Function Joined(Actor akActor) global
	If StorageUtil.GetIntValue(akActor, "MLWF_JoinDay", -1) >= 0
		Return
	EndIf
	int today = Today()
	; members already there at the first look ever joined on some earlier day: their join day is not known
	int known = StorageUtil.GetIntValue(None, "MLWF_Looked")
	StorageUtil.SetIntValue(akActor, "MLWF_JoinDay", today)
	StorageUtil.SetIntValue(akActor, "MLWF_JoinKnown", known)
	StorageUtil.FormListAdd(None, "MLWF_Party", akActor, false)
	If StorageUtil.GetIntValue(akActor, "MLWF_FirstJoin", -1) < 0
		StorageUtil.SetIntValue(akActor, "MLWF_FirstJoin", today)
		StorageUtil.SetIntValue(akActor, "MLWF_FirstKnown", known)
		SnapshotGrowth(akActor)
	EndIf
	int leftDay = StorageUtil.GetIntValue(akActor, "MLWF_LeftDay", -1)
	If leftDay < 0
		Return
	EndIf
	int away = today - leftDay
	If away >= 1 && IsOn("waited")
		string howLong = Span(away, StorageUtil.GetIntValue(akActor, "MLWF_LeftExact") == 1)
		string place = AtPlace(StorageUtil.GetStringValue(akActor, "MLWF_LeftPlace"))
		string player = PlayerName()
		Remember(akActor, "MLWF_Back", akActor.GetDisplayName() + " is back in " + player + "'s party, " + howLong + " after " + player + " sent them away" + place + ".", \
			"You are back in " + player + "'s party, " + howLong + " after " + player + " sent you away" + place + ".")
	EndIf
	ClearStamp(akActor, "MLWF_Left")
EndFunction

; Left the party now: by this mod's leave order (abExact) or found gone when a talk starts (the day first seen).
Function Left(Actor akActor, bool abExact) global
	EndStay(akActor)
	Stamp(akActor, "MLWF_Left", abExact)
EndFunction

; The stay in the party ends: its days are added to the earlier stays; a wait ends with it. No dismissal stamp (a
; member who died was not sent away).
Function EndStay(Actor akActor) global
	int joinDay = StorageUtil.GetIntValue(akActor, "MLWF_JoinDay", -1)
	If joinDay >= 0
		StorageUtil.AdjustIntValue(akActor, "MLWF_DaysBefore", Today() - joinDay)
		StorageUtil.UnsetIntValue(akActor, "MLWF_JoinDay")
	EndIf
	ClearStamp(akActor, "MLWF_Wait")
	StorageUtil.SetIntValue(akActor, "MLWF_HabitFollowing", 0)  ; time away from the party is not counted
	StorageUtil.FormListRemove(None, "MLWF_Party", akActor, true)
EndFunction

; Waiting now: stamps the day and place once per wait (told to wait again: the wait that began earlier goes on).
; abExact: this mod's own wait order (the real day).
Function Waits(Actor akActor, bool abExact) global
	If StorageUtil.GetIntValue(akActor, "MLWF_WaitDay", -1) < 0
		Stamp(akActor, "MLWF_Wait", abExact)
	EndIf
EndFunction

; Following again: a wait of a day or more is told once and kept as a fact for two days. abNow: by an order given now;
; false when a talk start finds them following, picked up on some day since the wait began.
Function PickedUp(Actor akActor, bool abNow = true) global
	int waitDay = StorageUtil.GetIntValue(akActor, "MLWF_WaitDay", -1)
	If waitDay < 0
		Return
	EndIf
	int days = Today() - waitDay
	If days >= 1 && IsOn("waited")
		string howLong = WaitSpan(days, StorageUtil.GetIntValue(akActor, "MLWF_WaitExact") == 1, abNow)
		string place = AtPlace(StorageUtil.GetStringValue(akActor, "MLWF_WaitPlace"))
		string player = PlayerName()
		Remember(akActor, "MLWF_Waited", akActor.GetDisplayName() + " waited" + place + howLong + " until " + player + " came back for them.", \
			"You waited" + place + howLong + " until " + player + " came back for you.")
	EndIf
	ClearStamp(akActor, "MLWF_Wait")
EndFunction

; " for 12 days", " for at least 12 days" (the first day not known), " for up to 12 days" (the last day not known), or ""
; when neither day is known.
string Function WaitSpan(int aiDays, bool abStartKnown, bool abEndKnown) global
	If abEndKnown
		Return " for " + Span(aiDays, abStartKnown)
	ElseIf abStartKnown
		Return " for up to " + Days(aiDays)
	EndIf
	Return ""
EndFunction

; A party member as a talk starts (or joins one): their stay, and a wait begun or ended through NFF's own menu.
Function Track(Actor akActor) global
	Joined(akActor)
	If akActor.GetActorValue("WaitingForPlayer") > 0
		Waits(akActor, false)
	Else
		PickedUp(akActor, false)
	EndIf
EndFunction

; Who was in the party at the last look and is gone now (dismissed through NFF's menu, or died): each gets Left, and
; is returned (at most 12, the rest of the array None).
Actor[] Function NoticeLeavers(Actor[] akMembers) global
	Actor[] gone = new Actor[12]
	int n = 0
	int i = StorageUtil.FormListCount(None, "MLWF_Party")
	While i > 0
		i -= 1
		Actor known = StorageUtil.FormListGet(None, "MLWF_Party", i) as Actor
		If !known
			StorageUtil.FormListRemoveAt(None, "MLWF_Party", i)
		ElseIf akMembers.Find(known) >= 0
			; still a member
		ElseIf known.IsDead()
			EndStay(known)
		Else
			Left(known, false)
			If n < gone.Length
				gone[n] = known
				n += 1
			EndIf
		EndIf
	EndWhile
	Return gone
EndFunction

; ---------------------------------------------------------------------------
; Growth since joining: level and the four best skills at the first join
; ---------------------------------------------------------------------------

string[] Function SkillValues() global
	string[] names = new string[18]
	names[0] = "OneHanded"
	names[1] = "TwoHanded"
	names[2] = "Marksman"
	names[3] = "Block"
	names[4] = "Smithing"
	names[5] = "HeavyArmor"
	names[6] = "LightArmor"
	names[7] = "Pickpocket"
	names[8] = "Lockpicking"
	names[9] = "Sneak"
	names[10] = "Alchemy"
	names[11] = "Speechcraft"
	names[12] = "Alteration"
	names[13] = "Conjuration"
	names[14] = "Destruction"
	names[15] = "Illusion"
	names[16] = "Restoration"
	names[17] = "Enchanting"
	Return names
EndFunction

; The skill's name as players know it, by the actor value name (same order as SkillValues).
string Function SkillName(string asValue) global
	string[] shown = new string[18]
	shown[0] = "One-Handed"
	shown[1] = "Two-Handed"
	shown[2] = "Archery"
	shown[3] = "Block"
	shown[4] = "Smithing"
	shown[5] = "Heavy Armor"
	shown[6] = "Light Armor"
	shown[7] = "Pickpocket"
	shown[8] = "Lockpicking"
	shown[9] = "Sneak"
	shown[10] = "Alchemy"
	shown[11] = "Speech"
	shown[12] = "Alteration"
	shown[13] = "Conjuration"
	shown[14] = "Destruction"
	shown[15] = "Illusion"
	shown[16] = "Restoration"
	shown[17] = "Enchanting"
	int at = SkillValues().Find(asValue)
	If at < 0
		Return asValue
	EndIf
	Return shown[at]
EndFunction

; Level and the four highest base skills now, kept as the join values (GrowFrom) and as the last told (GrowSeen).
Function SnapshotGrowth(Actor akActor) global
	string[] values = SkillValues()
	StorageUtil.StringListClear(akActor, "MLWF_GrowSkills")
	StorageUtil.IntListClear(akActor, "MLWF_GrowFrom")
	StorageUtil.IntListClear(akActor, "MLWF_GrowSeen")
	int picked = 0
	While picked < 4
		int best = -1
		float bestValue = -1.0
		int i = 0
		While i < values.Length
			If StorageUtil.StringListFind(akActor, "MLWF_GrowSkills", values[i]) < 0 && akActor.GetBaseActorValue(values[i]) > bestValue
				best = i
				bestValue = akActor.GetBaseActorValue(values[i])
			EndIf
			i += 1
		EndWhile
		StorageUtil.StringListAdd(akActor, "MLWF_GrowSkills", values[best])
		StorageUtil.IntListAdd(akActor, "MLWF_GrowFrom", bestValue as int)
		StorageUtil.IntListAdd(akActor, "MLWF_GrowSeen", bestValue as int)
		picked += 1
	EndWhile
	StorageUtil.SetIntValue(akActor, "MLWF_GrowLevel", akActor.GetLevel())
	StorageUtil.SetIntValue(akActor, "MLWF_GrowLevelSeen", akActor.GetLevel())
EndFunction

; When the level rose 5 or a snapshot skill 10 since growth was last told, the gains since joining become a fact for
; three days (no event line); then nothing until the next step.
Function CheckGrowth(Actor akActor) global
	int count = StorageUtil.StringListCount(akActor, "MLWF_GrowSkills")
	If count == 0
		Return
	EndIf
	int level = akActor.GetLevel()
	bool stepped = level - StorageUtil.GetIntValue(akActor, "MLWF_GrowLevelSeen") >= 5
	string[] gains = new string[4]
	int i = 0
	While i < count && i < gains.Length
		string value = StorageUtil.StringListGet(akActor, "MLWF_GrowSkills", i)
		int now = akActor.GetBaseActorValue(value) as int
		int from = StorageUtil.IntListGet(akActor, "MLWF_GrowFrom", i)
		If now - StorageUtil.IntListGet(akActor, "MLWF_GrowSeen", i) >= 10
			stepped = true
		EndIf
		If now - from >= 10
			gains[i] = SkillName(value) + " " + from + " to " + now
		EndIf
		i += 1
	EndWhile
	If !stepped
		Return
	EndIf
	string[] parts = new string[2]
	int levelFrom = StorageUtil.GetIntValue(akActor, "MLWF_GrowLevel")
	If level - levelFrom >= 5
		parts[0] = "level " + levelFrom + " to " + level
	EndIf
	parts[1] = JoinParts(gains, ", ")
	string grown = JoinParts(parts, "; ")
	If grown != ""
		int since = Today() - StorageUtil.GetIntValue(akActor, "MLWF_FirstJoin", Today())
		string when = "In the last " + Days(since)
		If StorageUtil.GetIntValue(akActor, "MLWF_FirstKnown") == 1
			when = "Since you first joined " + PlayerName() + "'s party (" + Ago(since) + ")"
		EndIf
		Remember(akActor, "MLWF_Grown", "", when + " you have grown: " + grown + ".")
	EndIf
	StorageUtil.SetIntValue(akActor, "MLWF_GrowLevelSeen", level)
	i = 0
	While i < count
		StorageUtil.IntListSet(akActor, "MLWF_GrowSeen", i, akActor.GetBaseActorValue(StorageUtil.StringListGet(akActor, "MLWF_GrowSkills", i)) as int)
		i += 1
	EndWhile
EndFunction

; ---------------------------------------------------------------------------
; Habits the follower has seen: the game's own counters (Game.QueryStat) between two talk starts count for a member who
; was following at both (not waiting). Said as plain numbers, for members of 7 days or more, renewed every 3 days.
; ---------------------------------------------------------------------------

; The vanilla counters, and per counter: the words around the number and the count from which it is worth saying.
string[] Function HabitStats() global
	string[] stats = new string[6]
	stats[0] = "Locks Picked"
	stats[1] = "Pockets Picked"
	stats[2] = "Items Stolen"
	stats[3] = "Books Read"
	stats[4] = "Potions Mixed"
	stats[5] = "Sneak Attacks"
	Return stats
EndFunction

string[] Function HabitVerbs() global
	string[] verbs = new string[6]
	verbs[0] = "pick "
	verbs[1] = "pick "
	verbs[2] = "steal "
	verbs[3] = "read "
	verbs[4] = "mix "
	verbs[5] = "land "
	Return verbs
EndFunction

string[] Function HabitNouns() global
	string[] nouns = new string[6]
	nouns[0] = " locks"
	nouns[1] = " pockets"
	nouns[2] = " items"
	nouns[3] = " books"
	nouns[4] = " potions"
	nouns[5] = " sneak attacks"
	Return nouns
EndFunction

int[] Function HabitSteps() global
	int[] steps = new int[6]
	steps[0] = 10
	steps[1] = 5
	steps[2] = 20
	steps[3] = 10
	steps[4] = 10
	steps[5] = 10
	Return steps
EndFunction

; The counters now, read once per look.
int[] Function ReadStats() global
	string[] stats = HabitStats()
	int[] now = new int[6]
	int i = 0
	While i < stats.Length
		now[i] = Game.QueryStat(stats[i])
		i += 1
	EndWhile
	Return now
EndFunction

; What the player did since the last look counts for akActor when they followed at both looks.
Function CountHabits(Actor akActor, int[] akStats) global
	bool following = akActor.GetActorValue("WaitingForPlayer") <= 0
	If following && StorageUtil.GetIntValue(akActor, "MLWF_HabitFollowing") == 1 && StorageUtil.IntListCount(akActor, "MLWF_HabitSeen") == akStats.Length
		If StorageUtil.IntListCount(akActor, "MLWF_HabitCounts") != akStats.Length
			StorageUtil.IntListResize(akActor, "MLWF_HabitCounts", akStats.Length, 0)
		EndIf
		int i = 0
		While i < akStats.Length
			int delta = akStats[i] - StorageUtil.IntListGet(akActor, "MLWF_HabitSeen", i)
			If delta > 0
				StorageUtil.IntListAdjust(akActor, "MLWF_HabitCounts", i, delta)
			EndIf
			i += 1
		EndWhile
	EndIf
	StorageUtil.IntListCopy(akActor, "MLWF_HabitSeen", akStats)
	StorageUtil.SetIntValue(akActor, "MLWF_HabitFollowing", following as int)
EndFunction

; "While traveling together you have seen Hero pick 23 locks, read 15 books." "" under 7 days together or with nothing
; over its step. Kept for 3 days, so the line changes rarely.
string Function HabitText(Actor akActor, int aiToday) global
	If DaysTogether(akActor, aiToday) < 7
		Return ""
	EndIf
	int day = StorageUtil.GetIntValue(akActor, "MLWF_HabitDay", -1)
	If day >= 0 && aiToday - day < 3
		Return StorageUtil.GetStringValue(akActor, "MLWF_HabitText")
	EndIf
	string[] verbs = HabitVerbs()
	string[] nouns = HabitNouns()
	int[] steps = HabitSteps()
	string[] parts = new string[6]
	int i = 0
	While i < steps.Length && i < StorageUtil.IntListCount(akActor, "MLWF_HabitCounts")
		int count = StorageUtil.IntListGet(akActor, "MLWF_HabitCounts", i)
		If count >= steps[i]
			parts[i] = verbs[i] + count + nouns[i]
		EndIf
		i += 1
	EndWhile
	string seen = JoinParts(parts, ", ")
	If seen != ""
		seen = "While traveling together you have seen " + PlayerName() + " " + seen + "."
	EndIf
	StorageUtil.SetStringValue(akActor, "MLWF_HabitText", seen)
	StorageUtil.SetIntValue(akActor, "MLWF_HabitDay", aiToday)
	Return seen
EndFunction

; ---------------------------------------------------------------------------
; The texts
; ---------------------------------------------------------------------------

; NFF's combat styles by faction rank (its menu lists them one higher, after "Default").
string Function StyleName(int aiRank) global
	string[] styles = new string[12]
	styles[0] = "Mercenary"
	styles[1] = "Defender"
	styles[2] = "Berserker"
	styles[3] = "Archer"
	styles[4] = "Ranger"
	styles[5] = "Spellsword"
	styles[6] = "Wizard"
	styles[7] = "Magician"
	styles[8] = "Priest"
	styles[9] = "Balanced"
	styles[10] = "Arcane Archer"
	styles[11] = "War Priest"
	If aiRank < 0 || aiRank >= styles.Length
		Return ""
	EndIf
	Return styles[aiRank]
EndFunction

; NFF role by faction rank: 0 none, 1 healer, 2 tank.
string Function RoleName(int aiRank) global
	string[] roles = new string[3]
	roles[1] = "healer"
	roles[2] = "tank"
	If aiRank < 0 || aiRank >= roles.Length
		Return ""
	EndIf
	Return roles[aiRank]
EndFunction

; NFF follow range by faction rank: 0 normal, 1 close, 2 far.
string Function RangeOrder(int aiRank) global
	string[] ranges = new string[3]
	ranges[1] = "keep close"
	ranges[2] = "keep far back"
	If aiRank < 0 || aiRank >= ranges.Length
		Return ""
	EndIf
	Return ranges[aiRank]
EndFunction

; The orders that hold for the whole party (NFF's looting and relax mode), "" when neither is on. Read once per look.
string Function PartyOrders(nwsFollowerControllerScript akNff) global
	string[] parts = new string[2]
	If akNff.QueryLooting()
		parts[0] = "the party loots bodies and containers"
	EndIf
	If akNff.varScript && akNff.varScript.nwsAllowSandbox && akNff.varScript.nwsAllowSandbox.GetValue() >= 1.0
		parts[1] = "the party relaxes nearby when " + PlayerName() + " stays put"
	EndIf
	Return JoinParts(parts, "; ")
EndFunction

; "Standing orders from Player: stay out of fights; be the party's healer; ..." Only what differs from the default,
; read from NFF itself, so orders given through NFF's menu count too. "" when nothing does.
string Function OrdersText(nwsFollowerControllerScript akNff, Actor akActor, string asPartyOrders) global
	string[] parts = new string[6]
	If akActor.GetActorValue("Assistance") == 0.0
		parts[0] = "stay out of fights"
	EndIf
	nwsFollowerVariableScript vars = akNff.varScript
	If vars
		string role = RoleName(akActor.GetFactionRank(vars.nwsFF_RoleFac))
		If role != ""
			parts[1] = "be the party's " + role
		EndIf
		If akActor.IsInFaction(vars.nwsFF_CSFac) && !akActor.IsInFaction(vars.nwsFF_DefaultCombat)
			string style = StyleName(akActor.GetFactionRank(vars.nwsFF_CSFac))
			If style != ""
				parts[2] = "fight in the " + style + " style"
			EndIf
		EndIf
		If !akActor.IsInFaction(vars.nwsFF_DefaultFollow)
			parts[3] = RangeOrder(akActor.GetFactionRank(vars.nwsFF_NCRangeFac))
		EndIf
	EndIf
	followeraliasscript slot = akNff.SearchAlias(akActor, 1) as followeraliasscript
	If slot && slot.torchCount > 0  ; NFF keeps the torches it took away
		parts[4] = "carry no torch"
	EndIf
	parts[5] = asPartyOrders
	string orders = JoinParts(parts, "; ")
	If orders == ""
		Return ""
	EndIf
	Return "Standing orders from " + PlayerName() + ": " + orders + "."
EndFunction

; One other member: "Marcurio (joined 2 days ago, healer)". The join day goes once it is three weeks old.
string Function MemberText(nwsFollowerControllerScript akNff, Actor akMember, int aiToday) global
	string[] parts = new string[3]
	int joinDay = StorageUtil.GetIntValue(akMember, "MLWF_JoinDay", -1)
	If joinDay >= 0 && aiToday - joinDay <= 21 && StorageUtil.GetIntValue(akMember, "MLWF_JoinKnown") == 1
		parts[0] = "joined " + Ago(aiToday - joinDay)
	EndIf
	If akMember.GetActorValue("WaitingForPlayer") > 0
		parts[1] = "waiting" + AtPlace(PlaceOf(akMember))
	EndIf
	If akNff.varScript
		parts[2] = RoleName(akMember.GetFactionRank(akNff.varScript.nwsFF_RoleFac))
	EndIf
	string details = JoinParts(parts, ", ")
	If details == ""
		Return akMember.GetDisplayName()
	EndIf
	Return akMember.GetDisplayName() + " (" + details + ")"
EndFunction

; "Others in Player's party: Marcurio (joined 2 days ago, healer), Lydia (waiting at Whiterun)." Newest first, three at
; most, then "and 2 more". "" when akActor is the only member.
string Function PartyText(nwsFollowerControllerScript akNff, Actor akActor, Actor[] akMembers, int aiToday) global
	Actor[] shown = new Actor[3]
	int others = 0
	int i = 0
	While i < akMembers.Length
		If akMembers[i] && akMembers[i] != akActor
			others += 1
		EndIf
		i += 1
	EndWhile
	int picked = 0
	While picked < shown.Length && picked < others
		Actor newest = None
		int newestDay = -2
		i = 0
		While i < akMembers.Length
			Actor member = akMembers[i]
			If member && member != akActor && shown.Find(member) < 0 && StorageUtil.GetIntValue(member, "MLWF_JoinDay", -1) > newestDay
				newest = member
				newestDay = StorageUtil.GetIntValue(member, "MLWF_JoinDay", -1)
			EndIf
			i += 1
		EndWhile
		shown[picked] = newest
		picked += 1
	EndWhile
	If picked == 0
		Return ""
	EndIf
	string[] names = new string[4]
	i = 0
	While i < picked
		names[i] = MemberText(akNff, shown[i], aiToday)
		i += 1
	EndWhile
	If others > picked
		names[3] = "and " + (others - picked) + " more"
	EndIf
	Return "Others in " + PlayerName() + "'s party: " + JoinParts(names, ", ") + "."
EndFunction

; Days in the party in all: earlier stays plus the one going on.
int Function DaysTogether(Actor akActor, int aiToday) global
	int total = StorageUtil.GetIntValue(akActor, "MLWF_DaysBefore")
	int joinDay = StorageUtil.GetIntValue(akActor, "MLWF_JoinDay", -1)
	If joinDay >= 0
		total += aiToday - joinDay
	EndIf
	Return total
EndFunction

; "You have traveled in Player's party for 38 days in all, since first joining 40 days ago." "" before a first join.
; World's own line (fights, kills, dungeons cleared together) is not repeated here.
string Function TogetherText(Actor akActor, bool abInParty, int aiToday) global
	int firstJoin = StorageUtil.GetIntValue(akActor, "MLWF_FirstJoin", -1)
	If firstJoin < 0
		Return ""
	EndIf
	string party = PlayerName() + "'s party"
	int total = DaysTogether(akActor, aiToday)
	int since = aiToday - firstJoin
	; a member already there when this version first looked joined earlier: "at least", and no join day
	bool known = StorageUtil.GetIntValue(akActor, "MLWF_FirstKnown") == 1
	If total < 1
		If abInParty && known
			Return "You joined " + party + " today."
		EndIf
		Return ""
	ElseIf !abInParty
		Return "You traveled in " + party + " for " + Span(total, known) + " in all."
	ElseIf total >= since || !known
		Return "You have traveled in " + party + " for " + Span(total, known) + "."
	EndIf
	Return "You have traveled in " + party + " for " + Days(total) + " in all, since first joining " + Ago(since) + "."
EndFunction

; ---------------------------------------------------------------------------
; The NPC's file
; ---------------------------------------------------------------------------

; Sets or, with no text, removes a fact. True when that changed anything.
bool Function Put(string asPath, string asKey, int aiDay, int aiExpires, int aiPriority, string asText) global
	string value = ""
	If asText != ""
		value = aiDay + "|" + aiExpires + "|" + aiPriority + "|" + asText
	EndIf
	If value == JsonUtil.GetStringValue(asPath, asKey)
		Return false
	ElseIf value == ""
		JsonUtil.UnsetStringValue(asPath, asKey)
	Else
		JsonUtil.SetStringValue(asPath, asKey, value)
	EndIf
	Return true
EndFunction

; A fact kept by Remember for aiKeepDays after its day, then removed from the file and the actor. asSwitch off: removed.
bool Function PutRecent(string asPath, string asKey, Actor akActor, string asPrefix, int aiKeepDays, string asSwitch, int aiToday) global
	int day = StorageUtil.GetIntValue(akActor, asPrefix + "Day", -1)
	If day >= 0 && aiToday > day + aiKeepDays
		StorageUtil.UnsetIntValue(akActor, asPrefix + "Day")
		StorageUtil.UnsetStringValue(akActor, asPrefix + "Text")
		day = -1
	EndIf
	If day < 0 || !IsOn(asSwitch)
		Return Put(asPath, asKey, -1, -1, 1, "")
	EndIf
	Return Put(asPath, asKey, day, day + aiKeepDays, 1, StorageUtil.GetStringValue(akActor, asPrefix + "Text"))
EndFunction

bool Function PutInt(string asPath, string asKey, int aiValue) global
	If JsonUtil.GetIntValue(asPath, asKey, -1) == aiValue
		Return false
	EndIf
	JsonUtil.SetIntValue(asPath, asKey, aiValue)
	Return true
EndFunction

; With own_leave off: a member stays until the player sends them away; a former member may join again. The
; hard refusals (a child, a guard, a Jarl, a steward, another framework: MLWF_Main.JoinRefusal) still hold. "" when on.
string Function LoyaltyText(Actor akActor, bool abInParty) global
	If IsOn("own_leave")
		Return ""
	EndIf
	string player = PlayerName()
	If abInParty
		Return "You stay in " + player + "'s party until " + player + " tells you to leave; you do not leave by your own choice."
	ElseIf StorageUtil.GetIntValue(akActor, "MLWF_FirstJoin", -1) >= 0
		Return "If " + player + " asks you to join the party again, you may agree."
	EndIf
	Return ""
EndFunction

; The base record's FormID as 8 hex digits, as the Integration Hub writes it to "base_full" (MLW_Channel.Hex).
string Function FullBaseId(Actor akActor) global
	string digits = "0123456789ABCDEF"
	int value = akActor.GetActorBase().GetFormID()
	string out = ""
	int i = 0
	While i < 8
		out += StringUtil.GetNthChar(digits, Math.LogicalAnd(Math.RightShift(value, 28 - i * 4), 15))
		i += 1
	EndWhile
	Return out
EndFunction

; NPCs of different plugins whose base ids end in the same 6 digits share one file; the Integration Hub gives it to the
; one in the talk ("base_full", MLW_Channel.ClaimFile). True when the file is someone else's now.
bool Function FileIsOthers(Actor akActor, string asPath) global
	string owner = JsonUtil.GetStringValue(asPath, "base_full")
	Return owner != "" && owner != FullBaseId(akActor)
EndFunction

; Writes every Followers fact of one NPC; the file is saved only when something changed. The file is per base, so
; generic followers (hirelings sharing one base) get none: one stranger's facts would move onto the next.
; asPath: their file (MLWF_Main.BaseId); asPartyOrders: PartyOrders(), read once per look. akNff, akMembers and
; asPartyOrders are read only for a member (abInParty).
Function Write(nwsFollowerControllerScript akNff, Actor akActor, string asPath, Actor[] akMembers, bool abInParty, string asPartyOrders) global
	ActorBase base = akActor.GetActorBase()
	If !base || !base.IsUnique() || FileIsOthers(akActor, asPath)
		Return
	EndIf
	int today = Today()
	string orders = ""
	string party = ""
	string habits = ""
	If abInParty
		CheckGrowth(akActor)
		If IsOn("habits")
			habits = HabitText(akActor, today)
		EndIf
		If IsOn("orders")
			orders = OrdersText(akNff, akActor, asPartyOrders)
		EndIf
		If IsOn("party")
			party = PartyText(akNff, akActor, akMembers, today)
		EndIf
	EndIf
	string together = ""
	If IsOn("history")
		together = TogetherText(akActor, abInParty, today)
	EndIf
	bool changed = Put(asPath, "fact_mlwf_orders", -1, -1, 1, orders)
	; its own short fact at priority 3: first among the orders, never cut by a long orders text, kept in group talks
	changed = Put(asPath, "fact_mlwf_loyalty", -1, -1, 3, LoyaltyText(akActor, abInParty)) || changed
	changed = Put(asPath, "fact_mlwf_party", -1, -1, 1, party) || changed
	changed = Put(asPath, "fact_mlwf_together", -1, -1, 2, together) || changed
	changed = Put(asPath, "fact_mlwf_habits", -1, -1, 1, habits) || changed
	changed = PutRecent(asPath, "fact_mlwf_waited", akActor, "MLWF_Waited", 2, "waited", today) || changed
	changed = PutRecent(asPath, "fact_mlwf_back", akActor, "MLWF_Back", 2, "waited", today) || changed
	changed = PutRecent(asPath, "fact_mlwf_grown", akActor, "MLWF_Grown", 3, "history", today) || changed
	If StorageUtil.GetIntValue(akActor, "MLWF_FirstJoin", -1) >= 0
		; days in the party as a number, for any module that treats long-time companions differently
		changed = PutInt(asPath, "nff_days", DaysTogether(akActor, today)) || changed
	ElseIf JsonUtil.HasIntValue(asPath, "nff_days")
		JsonUtil.UnsetIntValue(asPath, "nff_days")  ; never in the party in this save: another save wrote it
		changed = true
	EndIf
	If changed
		JsonUtil.Save(asPath)
	EndIf
EndFunction
