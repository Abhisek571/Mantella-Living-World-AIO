Scriptname MLWT_Touch extends Quest
{Mantella Living World - Touch: NPCs know when the player touches them. Two touch mods are heard through their mod
events, so neither is a master and without them nothing happens:
- Awwww - Interactive Touch sends Awww_SceneEnded when a touch session ends, with a summary of what the player did
  (strokes, kisses, pecks, pokes, pinches, boops, flicks, chin, lap) and how the NPC felt at the end (mood).
- I'm Glad You're Here sends GYH_OnHugActor after a hug (a pet for animals).
The touch becomes one line for Mantella. NPC in the player's talk: told now, and the NPCs answer it at once (an
event-only turn through the Hub). Talk with the player but without that NPC: told now as something the others saw,
and kept for the NPC. No talk: kept on the NPC (at most MAX_PENDING) and told when they next join a talk with the
player. Never told to a talk with a child in it. Warm moods count as care for the Relationships module, angry ones
against it (MLW_ScoreEvent). Awwww's end= and rel= shape the line (pulled away; a stranger), hugs are worded and scored
by relation, a burst of touches gets one answer, and a sleeper who never woke is not told (only onlookers in a talk).
Who may touch whom is MLWT_Consent's (Awwww 2.2.1's refusals); its note on how the scene ended joins the line. Only
people in the talk who could see it are told about a touch (the Hub's group-talk earshot rule; touch_earshot), and an
answer the NPCs give without the player speaking goes through the Hub's pacing (MLW_Pace.TryReact "touch").}

Actor Property PlayerRef Auto
; 1 = the player's spouse or lover who saw a kiss (or the lap) with someone else keeps it for their next talk.
GlobalVariable Property PartnerSees Auto

string Property HUB_PLUGIN = "Mantella Living World - Integration Hub.esp" AutoReadOnly
; On each NPC: "<game time>|<line>" for touches with no talk running.
string Property KEY_PENDING = "MLWT_Pending" AutoReadOnly
int Property MAX_PENDING = 3 AutoReadOnly
; Touch history on each NPC: sessions told, sessions with a kiss, and the last few end moods.
string Property KEY_SESSIONS = "MLWT_Sessions" AutoReadOnly
string Property KEY_KISSES = "MLWT_Kisses" AutoReadOnly
string Property KEY_MOODS = "MLWT_Moods" AutoReadOnly
int Property MAX_MOODS = 3 AutoReadOnly
; From this many sessions before, a touch reads as a habit.
int Property HABIT_SESSIONS = 9 AutoReadOnly
; Health below this share reads as badly hurt.
float Property HURT_HEALTH = 0.3 AutoReadOnly
; How far a partner can be and still see a romantic touch (game units, about 28 m).
float Property PARTNER_SIGHT = 2000.0 AutoReadOnly
; On a partner who saw it: the game day they last kept a "saw it happen" line (at most one a game day each).
string Property KEY_PARTNER_SAW_DAY = "MLWT_PartnerSawDay" AutoReadOnly
; Strokes above this read as "for a long while".
int Property LONG_STROKES = 8 AutoReadOnly
; One answer for a burst of touches: the NPCs answer once no new touch came for this long (real seconds) ...
float Property BURST_QUIET_SECONDS = 4.0 AutoReadOnly
; ... and an Awwww session still running holds the answer back at most this long.
float Property BURST_MAX_SECONDS = 15.0 AutoReadOnly
; A wait older than this (burst plus Mantella's 30 s turn wait, with room) was cut off: the next touch asks anew.
float Property ANSWER_STALE_SECONDS = 90.0 AutoReadOnly
; Answers without the player speaking: at most one per this many seconds (scaled by the Hub's Chattiness).
float Property REACT_COOLDOWN = 20.0 AutoReadOnly
; The group-talk earshot rule of Mantella - Direct AI Connect (src/conversation/earshot.py): game units per metre,
; seen in the open up to this far, through a wall or door only this close.
float Property UNITS_PER_METRE = 71.021 AutoReadOnly
float Property SIGHT_RANGE_M = 12.0 AutoReadOnly
float Property WALL_RANGE_M = 3.0 AutoReadOnly
string Property SETTINGS = "MantellaLivingWorld/touch_settings.json" AutoReadOnly
string Property HUB_ANNOYANCES = "MantellaLivingWorld/annoyances.json" AutoReadOnly

; Awwww's end moods: the words it sends, what they say about the NPC, and the care score each one gives.
string[] moodNames
string[] moodTexts
float[] moodWeights
; Who the NPC is to the player, in Awwww's rel= words: the hug wording, the care a hug gives, and how much of a warm
; mood counts as care (a stranger warming up is a smaller step than a friend).
string[] relationNames
string[] relationHugParts
float[] relationHugCare
float[] relationWarmShare
; Awwww's end= reasons with a meaning of their own; any other reason says nothing.
string[] endNames
string[] endTexts
; Pronouns by GetSex (0 male, 1 female, 2 not known): later mentions in a line use these instead of the name.
string[] possessivePronouns
string[] objectPronouns
string[] subjectPronouns

; A touch was told to a talk the NPC is in at this real time; the answer waits for the burst to end.
float lastToldAt
bool answerWaiting
float answerAskedAt

Event OnInit()
	Register()
EndEvent

Function Register()
	RegisterForModEvent("Awww_SceneEnded", "OnAwwwEnded")
	RegisterForModEvent("GYH_OnHugActor", "OnGyhHug")
	RegisterForModEvent("MantellaConversation_NPC_Added", "OnNpcAdded")
	BuildTables()
EndFunction

Function EnsureTables()
	If !moodNames || !relationNames || !endNames || !possessivePronouns
		BuildTables()
	EndIf
EndFunction

Function BuildTables()
	BuildMoods()
	BuildRelations()
	BuildEnds()
	BuildPronouns()
EndFunction

Function BuildRelations()
	relationNames = new string[4]
	relationHugParts = new string[4]
	relationHugCare = new float[4]
	relationWarmShare = new float[4]
	SetRelation(0, "stranger", "hugged @ without asking", 0.0, 0.5)
	SetRelation(1, "friend", "hugged @", 1.0, 1.0)
	SetRelation(2, "follower", "hugged @", 1.0, 1.0)
	SetRelation(3, "spouse", "held @ close in a warm hug", 1.0, 1.0)
EndFunction

Function SetRelation(int aiIndex, string asName, string asHugPart, float afHugCare, float afWarmShare)
	relationNames[aiIndex] = asName
	relationHugParts[aiIndex] = asHugPart
	relationHugCare[aiIndex] = afHugCare
	relationWarmShare[aiIndex] = afWarmShare
EndFunction

Function BuildEnds()
	endNames = new string[1]
	endTexts = new string[1]
	endNames[0] = "enough"
	endTexts[0] = "pulled away and ended it"
EndFunction

Function BuildPronouns()
	possessivePronouns = new string[3]
	objectPronouns = new string[3]
	subjectPronouns = new string[3]
	possessivePronouns[0] = "his"
	possessivePronouns[1] = "her"
	possessivePronouns[2] = "their"
	objectPronouns[0] = "him"
	objectPronouns[1] = "her"
	objectPronouns[2] = "them"
	subjectPronouns[0] = "He"
	subjectPronouns[1] = "She"
	subjectPronouns[2] = ""  ; not known: the name instead ("They was smiling" would be wrong)
EndFunction

Function BuildMoods()
	moodNames = new string[12]
	moodTexts = new string[12]
	moodWeights = new float[12]
	SetMood(0, "annoyed", "was annoyed by it", -1.0)
	SetMood(1, "fuming", "was fuming", -1.0)
	SetMood(2, "furious", "was furious", -1.0)
	SetMood(3, "had enough", "had enough and pulled away", -1.0)
	SetMood(4, "pouting", "was pouting", -0.5)
	SetMood(5, "curious", "was curious about it", 0.0)
	SetMood(6, "amused", "was amused", 1.0)
	SetMood(7, "warming up", "was warming up to it", 1.0)
	SetMood(8, "relaxed", "relaxed under the touch", 1.0)
	SetMood(9, "smiling", "was smiling", 1.0)
	SetMood(10, "melting", "melted into it", 1.0)
	SetMood(11, "blissful", "was blissful", 1.0)
EndFunction

Function SetMood(int aiIndex, string asName, string asText, float afWeight)
	moodNames[aiIndex] = asName
	moodTexts[aiIndex] = asText
	moodWeights[aiIndex] = afWeight
EndFunction

; ---------------------------------------------------------------------------
; The touch mods
; ---------------------------------------------------------------------------

Event OnAwwwEnded(string asEventName, string asSummary, float afNum, Form akSender)
	Actor npc = AwwwTarget(akSender)
	Log("awww end: " + NameOf(npc) + " | " + asSummary + " | num=" + afNum)
	If !npc
		Return
	EndIf
	string[] uncounted = Consent().UncountedTouches(npc)  ; before SceneOver clears them
	string consentNote = Consent().SceneOver(npc, asSummary, MoodWeight(Field(asSummary, "mood")))
	If IsMinor(npc)
		Return
	EndIf
	int relation = RelationIndex(npc, Field(asSummary, "rel"))
	bool sleptThrough = SleptThrough(npc, asSummary)
	string line = AwwwLine(npc, asSummary, relation, sleptThrough, uncounted)
	If line == ""
		Return  ; a session with no touch in it
	EndIf
	If sleptThrough
		TellOnlookers(npc, line)  ; the NPC never knew; only people in the talk saw it
		Return
	EndIf
	string mood = Field(asSummary, "mood")
	bool kissed = IntField(asSummary, "kisses") + IntField(asSummary, "french") + IntField(asSummary, "pecks") > 0
	line += consentNote + HistoryNote(npc, relation, kissed, mood)
	RecordTouch(npc, kissed, mood)
	Score(npc, CareWeight(mood, relation))
	If (kissed || IntField(asSummary, "lap") > 0) && relationNames[relation] != "spouse"
		TellPartnersWhoSaw(npc, line)  ; before Tell: its answer can wait for the end of a burst
	EndIf
	Tell(npc, line)
EndEvent

Event OnGyhHug(Form akSender, Form akTarget)
	Actor npc = akTarget as Actor
	If !npc || npc == PlayerRef || IsMinor(npc)
		Return
	EndIf
	Log("gyh hug: " + NameOf(npc))
	Keyword person = Game.GetFormFromFile(0x013794, "Skyrim.esm") as Keyword  ; ActorTypeNPC
	If person && !npc.HasKeyword(person)
		Tell(npc, PlayerRef.GetDisplayName() + " petted " + npc.GetDisplayName() + "." + HurtNote(npc) + HabitNote(npc))
		RecordTouch(npc, false, "")
		Score(npc, 1.0)
		Return
	EndIf
	int relation = RelationIndex(npc, "")
	string line = PlayerRef.GetDisplayName() + " " + NameRefs(npc, relationHugParts[relation]) + "." + HurtNote(npc)
	line += RelationNote(npc, relation, false) + HistoryNote(npc, relation, false, "")
	RecordTouch(npc, false, "")
	Tell(npc, line)
	Score(npc, relationHugCare[relation])
EndEvent

; Who the session was with: the event's sender, else the actor in Awwww's scene alias (quest 0x800, alias 0).
Actor Function AwwwTarget(Form akSender)
	Actor sender = akSender as Actor
	If sender && sender != PlayerRef
		Return sender
	EndIf
	Quest awwwQuest = Game.GetFormFromFile(0x000800, "Awww.esp") as Quest
	If !awwwQuest
		Return None
	EndIf
	ReferenceAlias patee = awwwQuest.GetAlias(0) as ReferenceAlias
	If !patee
		Return None
	EndIf
	Actor held = patee.GetActorReference()
	If held == PlayerRef
		Return None
	EndIf
	Return held
EndFunction

; ---------------------------------------------------------------------------
; The line
; ---------------------------------------------------------------------------

; "Hadvar stroked Lydia's head gently and booped her nose twice. Lydia was smiling and pulled away and ended it. She
; barely knows Hadvar." Empty when nothing was done. A sleeper who never woke gets no mood: "Lydia slept through it."
string Function AwwwLine(Actor akNpc, string asSummary, int aiRelation, bool abSleptThrough, string[] akUncounted)
	string player = PlayerRef.GetDisplayName()
	string actions = AwwwActions(asSummary, player, akUncounted)
	If actions == ""
		Return ""
	EndIf
	string line = player + " " + NameRefs(akNpc, actions) + "."
	If abSleptThrough
		Return line + " " + akNpc.GetDisplayName() + " slept through it."
	EndIf
	string howTheyWere = AwwwState(akNpc, asSummary, player)
	If howTheyWere != ""
		line += " " + akNpc.GetDisplayName() + " " + howTheyWere + "."
	EndIf
	Return line + RelationNote(akNpc, aiRelation, howTheyWere != "")
EndFunction

; What the player did, with "@" standing for the NPC: "stroked @'s head gently and booped @'s nose twice". akUncounted:
; what Awwww's summary has no field for, like a hug (MLWT_Consent.UncountedTouches).
string Function AwwwActions(string asSummary, string asPlayer, string[] akUncounted)
	string[] parts = new string[17]  ; 11 counted by the summary, 6 that are not
	int count = 0
	int gentle = IntField(asSummary, "gentle")
	If gentle > LONG_STROKES
		count = AddPart(parts, count, "stroked @'s head gently for a long while")
	ElseIf gentle > 0
		count = AddPart(parts, count, "stroked @'s head gently")
	EndIf
	If IntField(asSummary, "rough") > 0
		count = AddPart(parts, count, "patted @'s head roughly")
	EndIf
	count = AddCounted(parts, count, "kissed @", IntField(asSummary, "kisses"))
	count = AddCounted(parts, count, "gave @ a deep French kiss", IntField(asSummary, "french"))
	count = AddCounted(parts, count, "gave @ a quick peck on the lips", IntField(asSummary, "pecks"))
	count = AddCounted(parts, count, "poked @'s cheek", IntField(asSummary, "pokes"))
	count = AddCounted(parts, count, "pinched @'s cheek", IntField(asSummary, "pinches"))
	count = AddCounted(parts, count, "booped @'s nose", IntField(asSummary, "boops"))
	count = AddCounted(parts, count, "flicked @'s forehead", IntField(asSummary, "flicks"))
	If IntField(asSummary, "chin") > 0
		count = AddPart(parts, count, "held @'s chin and turned @'s face")
	EndIf
	If IntField(asSummary, "lap") > 0
		count = AddPart(parts, count, "had @ lie with @'s head in " + asPlayer + "'s lap")
	EndIf
	int i = 0
	While i < akUncounted.Length && akUncounted[i] != ""
		count = AddPart(parts, count, akUncounted[i])
		i += 1
	EndWhile
	If count == 0
		Return ""
	EndIf
	Return JoinParts(parts, count)
EndFunction

; How the NPC was at the end, after their name: "was asleep and woke up to it, was smiling and pulled away and ended it".
string Function AwwwState(Actor akNpc, string asSummary, string asPlayer)
	string[] parts = new string[4]
	int count = 0
	string mood = Field(asSummary, "mood")
	If IsHurt(akNpc)
		count = AddPart(parts, count, "was badly hurt")
	EndIf
	If IntField(asSummary, "asleep") > 0
		count = AddPart(parts, count, SleepText(IntField(asSummary, "lap") > 0, asPlayer))
	EndIf
	string feeling = MoodText(mood)
	If feeling != ""
		count = AddPart(parts, count, feeling)
	EndIf
	string ending = EndText(Field(asSummary, "end"))
	If ending != "" && mood != "had enough"  ; that mood already says they pulled away
		count = AddPart(parts, count, ending)
	EndIf
	If count == 0
		Return ""
	EndIf
	Return JoinParts(parts, count)
EndFunction

; A sleeper who is awake now woke up to the touch (at night it says so); in the lap they fell asleep instead.
string Function SleepText(bool abLap, string asPlayer)
	If abLap
		Return "fell asleep in " + asPlayer + "'s lap"
	ElseIf IsNight()
		Return "was asleep in the night and woke up to it"
	EndIf
	Return "was asleep and woke up to it"
EndFunction

; Awwww lets the player pat people asleep in their bed; one still asleep when the session ends never knew (a lap
; nap does not count: they were awake when it began).
bool Function SleptThrough(Actor akNpc, string asSummary)
	If IntField(asSummary, "asleep") <= 0 || IntField(asSummary, "lap") > 0
		Return false
	EndIf
	int sleep = akNpc.GetSleepState()
	Return sleep == 3 || sleep == 4  ; sleeping, or sleeping and about to wake
EndFunction

bool Function IsNight()
	float hour = (Utility.GetCurrentGameTime() - Math.Floor(Utility.GetCurrentGameTime())) * 24.0
	Return hour >= 21.0 || hour < 5.0
EndFunction

string Function EndText(string asEnd)
	EnsureTables()
	int i = endNames.Find(asEnd)
	If i < 0
		Return ""
	EndIf
	Return endTexts[i]
EndFunction

; Who the NPC is to the player: Awwww's rel= word when it sent a known one, else the same tiers from the game
; (spouse or lover, follower, friend, stranger).
int Function RelationIndex(Actor akNpc, string asRel)
	EnsureTables()
	int i = relationNames.Find(asRel)
	If i >= 0
		Return i
	EndIf
	Return relationNames.Find(GameRelation(akNpc))
EndFunction

string Function GameRelation(Actor akNpc)
	int rank = akNpc.GetRelationshipRank(PlayerRef)
	If rank >= 4
		Return "spouse"
	ElseIf akNpc.IsPlayerTeammate()
		Return "follower"
	ElseIf rank >= 1
		Return "friend"
	EndIf
	Return "stranger"
EndFunction

; " She barely knows Hadvar." for a stranger, nothing for anyone closer. The NPC's name when the line has not just
; named them in a sentence of its own, or when their pronoun is not known.
string Function RelationNote(Actor akNpc, int aiRelation, bool abJustNamed)
	If relationNames[aiRelation] != "stranger"
		Return ""
	EndIf
	string subject = subjectPronouns[SexIndex(akNpc)]
	If !abJustNamed || subject == ""
		subject = akNpc.GetDisplayName()
	EndIf
	Return " " + subject + " barely knows " + PlayerRef.GetDisplayName() + "."
EndFunction

; ---------------------------------------------------------------------------
; Touch history and body state
; ---------------------------------------------------------------------------

; One fact from the NPC's touch history, or "": a stranger's first touch, a first kiss, a touch that upset them three
; times in a row, or a habit. History starts when this module is installed, so the firsts are only said where they are
; likely true (a first touch for strangers, a first kiss for anyone but a spouse or lover).
string Function HistoryNote(Actor akNpc, int aiRelation, bool abKissed, string asMood)
	string relation = relationNames[aiRelation]
	int sessionsBefore = StorageUtil.GetIntValue(akNpc, KEY_SESSIONS)
	string player = PlayerRef.GetDisplayName()
	If sessionsBefore == 0 && relation == "stranger"
		Return " It was the first time " + player + " touched " + ObjectRef(akNpc) + "."
	ElseIf abKissed && StorageUtil.GetIntValue(akNpc, KEY_KISSES) == 0 && relation != "spouse"
		Return " It was their first kiss."
	EndIf
	int upset = UpsetStreak(akNpc, asMood)
	If upset >= MAX_MOODS
		Return " That makes " + upset + " times in a row it upset " + ObjectRef(akNpc) + "."
	EndIf
	Return HabitNote(akNpc)
EndFunction

string Function HabitNote(Actor akNpc)
	If StorageUtil.GetIntValue(akNpc, KEY_SESSIONS) >= HABIT_SESSIONS
		Return " " + PlayerRef.GetDisplayName() + " does this often."
	EndIf
	Return ""
EndFunction

; Angry or annoyed endings in a row, this one included (0 when this one was not).
int Function UpsetStreak(Actor akNpc, string asMood)
	If MoodWeight(asMood) >= 0.0
		Return 0
	EndIf
	int streak = 1
	int i = StorageUtil.StringListCount(akNpc, KEY_MOODS)
	While i > 0
		i -= 1
		If MoodWeight(StorageUtil.StringListGet(akNpc, KEY_MOODS, i)) >= 0.0
			Return streak
		EndIf
		streak += 1
	EndWhile
	Return streak
EndFunction

Function RecordTouch(Actor akNpc, bool abKissed, string asMood)
	StorageUtil.AdjustIntValue(akNpc, KEY_SESSIONS, 1)
	If abKissed
		StorageUtil.AdjustIntValue(akNpc, KEY_KISSES, 1)
	EndIf
	If asMood == ""
		Return  ; a hug says nothing about how they felt
	EndIf
	StorageUtil.StringListAdd(akNpc, KEY_MOODS, asMood)
	While StorageUtil.StringListCount(akNpc, KEY_MOODS) > MAX_MOODS
		StorageUtil.StringListRemoveAt(akNpc, KEY_MOODS, 0)
	EndWhile
EndFunction

bool Function IsHurt(Actor akNpc)
	Return akNpc.GetActorValuePercentage("Health") < HURT_HEALTH
EndFunction

string Function HurtNote(Actor akNpc)
	If !IsHurt(akNpc)
		Return ""
	EndIf
	Return " " + akNpc.GetDisplayName() + " was badly hurt."
EndFunction

; "She" / "He", or the name when the pronoun is not known.
string Function SubjectOf(Actor akNpc)
	EnsureTables()
	string subject = subjectPronouns[SexIndex(akNpc)]
	If subject == ""
		Return akNpc.GetDisplayName()
	EndIf
	Return subject
EndFunction

MLWT_Consent Function Consent()
	Return (Self as Quest) as MLWT_Consent
EndFunction

; "her" / "him", or the name when the pronoun is not known.
string Function ObjectRef(Actor akNpc)
	EnsureTables()
	int sex = SexIndex(akNpc)
	If sex == 2
		Return akNpc.GetDisplayName()
	EndIf
	Return objectPronouns[sex]
EndFunction

; ---------------------------------------------------------------------------
; Partners who saw it
; ---------------------------------------------------------------------------

; Everyone alive within afRadius of the player, animals and the player too. powerofthree's area search (when installed)
; reaches over outdoor cell borders but misses a persistent NPC moved here by MoveTo; the cell's own list has those.
; The cell functions go by the base form: 43, an NPC record. Not MiscUtil.ScanCellNPCs: it crashes Skyrim VR.
Actor[] Function LivingAround(float afRadius)
	ObjectReference[] inArea
	int areaCount = 0
	If SKSE.GetPluginVersion("powerofthree's Papyrus Extender") >= 0
		inArea = PO3_SKSEFunctions.FindAllReferencesOfFormType(PlayerRef, 62, afRadius)
		If inArea
			areaCount = inArea.Length
		EndIf
	EndIf
	Cell here = PlayerRef.GetParentCell()
	int cellCount = 0
	If here
		cellCount = here.GetNumRefs(43)
	EndIf
	Actor[] found = PapyrusUtil.ActorArray(areaCount + cellCount)
	int n = 0
	int i = 0
	While i < areaCount + cellCount
		Actor who = None
		If i < areaCount
			who = inArea[i] as Actor
		Else
			who = here.GetNthRef(i - areaCount, 43) as Actor
			If who && who.GetDistance(PlayerRef) > afRadius
				who = None
			EndIf
		EndIf
		If who && !who.IsDead() && !who.IsDisabled() && found.Find(who) < 0
			found[n] = who
			n += 1
		EndIf
		i += 1
	EndWhile
	Return PapyrusUtil.ResizeActorArray(found, n)
EndFunction

; A kiss (or the lap) with someone who is not the player's spouse or lover: the player's spouse or lover who saw it
; keeps it for their next talk with the player, at most once a game day per partner (MLWT_PartnerSees 0 turns this off).
Function TellPartnersWhoSaw(Actor akNpc, string asLine)
	If !PartnerSees || PartnerSees.GetValueInt() == 0
		Return
	EndIf
	MantellaConversation talk = PlayerTalk()
	Actor[] nearby = LivingAround(PARTNER_SIGHT)
	int i = nearby.Length
	While i > 0
		i -= 1
		Actor witness = nearby[i]
		If IsPartnerWhoSaw(witness, akNpc, talk) && FirstSightToday(witness)
			KeepForLater(witness, witness.GetDisplayName() + " saw it happen: " + asLine)
		EndIf
	EndWhile
EndFunction

; True the first time akWitness saw it today, and stamps the day; later sightings the same game day are not kept.
bool Function FirstSightToday(Actor akWitness)
	int today = Utility.GetCurrentGameTime() as int
	If StorageUtil.GetIntValue(akWitness, KEY_PARTNER_SAW_DAY, -1) == today
		Return false
	EndIf
	StorageUtil.SetIntValue(akWitness, KEY_PARTNER_SAW_DAY, today)
	Return true
EndFunction

; The player's spouse or lover, awake, not the touched NPC, not in the player's talk (that talk already heard it), and
; with the player in sight.
bool Function IsPartnerWhoSaw(Actor akWitness, Actor akNpc, MantellaConversation akTalk)
	If !akWitness || akWitness == PlayerRef || akWitness == akNpc || akWitness.IsDead()
		Return false
	ElseIf akWitness.GetRelationshipRank(PlayerRef) < 4 || IsMinor(akWitness)
		Return false
	ElseIf akWitness.GetSleepState() >= 3
		Return false  ; asleep
	ElseIf akTalk && InTalk(akTalk, akWitness)
		Return false
	EndIf
	Return akWitness.HasLOS(PlayerRef)
EndFunction

; A warm mood counts as care by the relation's share (a stranger warming up is a smaller step); an angry one in full.
float Function CareWeight(string asMood, int aiRelation)
	float weight = MoodWeight(asMood)
	If weight > 0.0
		Return weight * relationWarmShare[aiRelation]
	EndIf
	Return weight
EndFunction

; The first "@" becomes the NPC's name ("@'s" their name's), every later one a pronoun: "kissed Lydia and booped
; her nose" instead of naming her in every part.
string Function NameRefs(Actor akNpc, string asText)
	EnsureTables()
	int sex = SexIndex(akNpc)
	string rest = asText
	string out = ""
	bool named = false
	int at = StringUtil.Find(rest, "@")
	While at >= 0
		If at > 0
			out += StringUtil.Substring(rest, 0, at)  ; Substring with length 0 would mean "to the end"
		EndIf
		bool possessive = StringUtil.Substring(rest, at + 1, 2) == "'s"
		int skip = 1
		If possessive
			skip = 3
		EndIf
		If !named
			out += akNpc.GetDisplayName()
			If possessive
				out += "'s"
			EndIf
			named = true
		ElseIf possessive
			out += possessivePronouns[sex]
		Else
			out += objectPronouns[sex]
		EndIf
		If at + skip >= StringUtil.GetLength(rest)
			rest = ""
		Else
			rest = StringUtil.Substring(rest, at + skip)
		EndIf
		at = StringUtil.Find(rest, "@")
	EndWhile
	Return out + rest
EndFunction

int Function SexIndex(Actor akNpc)
	ActorBase base = akNpc.GetLeveledActorBase()
	If !base
		Return 2
	EndIf
	int sex = base.GetSex()
	If sex == 0 || sex == 1
		Return sex
	EndIf
	Return 2
EndFunction

int Function AddPart(string[] akParts, int aiCount, string asPart)
	If aiCount < akParts.Length
		akParts[aiCount] = asPart
		aiCount += 1
	EndIf
	Return aiCount
EndFunction

int Function AddCounted(string[] akParts, int aiCount, string asPart, int aiTimes)
	If aiTimes <= 0
		Return aiCount
	EndIf
	Return AddPart(akParts, aiCount, asPart + TimesText(aiTimes))
EndFunction

string Function TimesText(int aiTimes)
	If aiTimes <= 1
		Return ""
	ElseIf aiTimes == 2
		Return " twice"
	ElseIf aiTimes <= 5
		Return " a few times"
	EndIf
	Return " many times"
EndFunction

; "a", "a and b", "a, b and c".
string Function JoinParts(string[] akParts, int aiCount)
	string out = akParts[0]
	int i = 1
	While i < aiCount
		If i == aiCount - 1
			out += " and " + akParts[i]
		Else
			out += ", " + akParts[i]
		EndIf
		i += 1
	EndWhile
	Return out
EndFunction

string Function MoodText(string asMood)
	int i = MoodIndex(asMood)
	If i >= 0
		Return moodTexts[i]
	ElseIf asMood != ""
		Return "felt " + asMood  ; a mood a newer Awwww added
	EndIf
	Return ""
EndFunction

float Function MoodWeight(string asMood)
	int i = MoodIndex(asMood)
	If i < 0
		Return 0.0
	EndIf
	Return moodWeights[i]
EndFunction

int Function MoodIndex(string asMood)
	EnsureTables()
	Return moodNames.Find(asMood)
EndFunction

; The value after "<key>=" in Awwww's "k=v;k=v" summary; empty when it is not there.
string Function Field(string asSummary, string asKey)
	string text = ";" + asSummary + ";"
	string token = ";" + asKey + "="
	int at = StringUtil.Find(text, token)
	If at < 0
		Return ""
	EndIf
	int start = at + StringUtil.GetLength(token)
	int stop = StringUtil.Find(text, ";", start)
	Return StringUtil.Substring(text, start, stop - start)
EndFunction

int Function IntField(string asSummary, string asKey)
	Return Field(asSummary, asKey) as int
EndFunction

; ---------------------------------------------------------------------------
; Telling Mantella
; ---------------------------------------------------------------------------

Function Tell(Actor akNpc, string asLine)
	MantellaConversation talk = PlayerTalk()
	If talk && InTalk(talk, akNpc)
		AddEvent(asLine + UnseenNote(talk, akNpc))
		Log("told now: " + asLine)
		AskForAnswer(talk, akNpc)
		Return
	EndIf
	If talk
		TellAsSeen(talk, akNpc, asLine)  ; the others in the talk who could see it
	EndIf
	KeepForLater(akNpc, asLine)
EndFunction

; Something happening right now in a scene (too many of one touch): told only to a talk the NPC is in, and answered
; through the pacing like any touch. Nothing is kept: the scene's own line comes when it ends.
Function TellLive(Actor akNpc, string asLine)
	MantellaConversation talk = PlayerTalk()
	If !talk || !InTalk(talk, akNpc)
		Return
	EndIf
	AddEvent(asLine + UnseenNote(talk, akNpc))
	Log("told live: " + asLine)
	AskForAnswer(talk, akNpc)
EndFunction

; A touch of someone outside the talk: told to the talk only when someone in it could see it, and then who did.
Function TellAsSeen(MantellaConversation akTalk, Actor akNpc, string asLine)
	If !EarshotOn()
		AddEvent(asLine)
		Log("told to the talk as seen: " + asLine)
		Return
	EndIf
	string[] seen = new string[10]
	string[] unseen = new string[10]
	int seenCount = Witnesses(akTalk, akNpc, seen, unseen)
	If seenCount == 0
		Log("nobody in the talk could see it: " + asLine)
		Return
	EndIf
	string line = asLine
	If unseen[0] != ""
		line += " Only " + JoinParts(seen, seenCount) + " saw it."
	EndIf
	AddEvent(line)
	Log("told to the talk as seen: " + line)
EndFunction

; " Faendal did not see it." for the others in the talk who could not see the touch; "" when all could (or the
; earshot rule is off).
string Function UnseenNote(MantellaConversation akTalk, Actor akNpc)
	If !EarshotOn()
		Return ""
	EndIf
	string[] seen = new string[10]
	string[] unseen = new string[10]
	Witnesses(akTalk, akNpc, seen, unseen)
	int unseenCount = unseen.Find("")
	If unseenCount < 0
		unseenCount = unseen.Length
	EndIf
	If unseenCount == 0
		Return ""
	EndIf
	Return " " + JoinParts(unseen, unseenCount) + " did not see it."
EndFunction

; Sorts the NPCs of the talk (not akNpc, not the player) into those who could see akNpc and those who could not;
; returns how many could.
int Function Witnesses(MantellaConversation akTalk, Actor akNpc, string[] akSeen, string[] akUnseen)
	int seenCount = 0
	int unseenCount = 0
	int i = 0
	While i < akTalk.CountActorsInConversation()
		Actor other = akTalk.GetActorInConversationByIndex(i)
		If other && other != akNpc && other != PlayerRef
			If CanSee(other, akNpc)
				seenCount = AddPart(akSeen, seenCount, other.GetDisplayName())
			Else
				unseenCount = AddPart(akUnseen, unseenCount, other.GetDisplayName())
			EndIf
		EndIf
		i += 1
	EndWhile
	Return seenCount
EndFunction

; Direct AI Connect's group-talk rule, with the touched NPC in the place of the player's voice: awake, in the same
; interior cell (or the same worldspace outside), within SIGHT_RANGE_M, and with a line of sight to either of the two
; or within WALL_RANGE_M.
bool Function CanSee(Actor akWitness, Actor akNpc)
	If akWitness.IsDead() || akWitness.IsUnconscious() || akWitness.GetSleepState() == 3 || !SameSpace(akWitness, akNpc)
		Return false
	EndIf
	float metres = akWitness.GetDistance(akNpc) / UNITS_PER_METRE
	If metres > SIGHT_RANGE_M
		Return false
	EndIf
	Return metres <= WALL_RANGE_M || akWitness.HasLOS(akNpc) || akWitness.HasLOS(PlayerRef)
EndFunction

bool Function SameSpace(Actor akWitness, Actor akNpc)
	If akNpc.IsInInterior()
		Return akWitness.IsInInterior() && akWitness.GetParentCell() == akNpc.GetParentCell()
	EndIf
	Return !akWitness.IsInInterior() && akWitness.GetWorldSpace() == akNpc.GetWorldSpace()
EndFunction

; Touch's switch (touch_settings.json, the Hub's Talk limits group) and the Hub's group earshot override.
bool Function EarshotOn()
	Return JsonUtil.GetIntValue(SETTINGS, "touch_earshot", 1) != 0 && JsonUtil.GetIntValue(HUB_ANNOYANCES, "group_earshot", 1) != 0
EndFunction

; A touch the NPC never knew about (asleep through it): only the people in a talk without them saw it; nothing is kept.
Function TellOnlookers(Actor akNpc, string asLine)
	MantellaConversation talk = PlayerTalk()
	If !talk || InTalk(talk, akNpc)
		Log("slept through, not told: " + asLine)
		Return
	EndIf
	TellAsSeen(talk, akNpc, asLine)
EndFunction

; Mantella's talk when it is running with the player in it and no child; else None.
MantellaConversation Function PlayerTalk()
	MantellaConversation talk = Talk()
	If talk && talk.IsRunning() && talk.IsPlayerInConversation() && !MinorInTalk(talk)
		Return talk
	EndIf
	Return None
EndFunction

; The NPCs answer the touch now instead of at the player's next line (Hub 1.3 or newer, with Direct AI Connect). A
; burst of touches gets one answer: every touch told meanwhile restarts the quiet wait, and an Awwww session
; begun meanwhile holds it back (at most BURST_MAX_SECONDS), so the answer covers all of them. The Hub's pacing has the
; last word: refused, the touches stay told and the NPCs answer them at the player's next line.
Function AskForAnswer(MantellaConversation akTalk, Actor akNpc)
	MLW_Channel channel = Game.GetFormFromFile(0x000823, HUB_PLUGIN) as MLW_Channel
	If !channel
		Return
	EndIf
	lastToldAt = Utility.GetCurrentRealTime()
	If answerWaiting && lastToldAt >= answerAskedAt && lastToldAt - answerAskedAt < ANSWER_STALE_SECONDS  ; real time restarts with the game
		Log("an answer is already coming: this touch joins it")
		Return
	EndIf
	answerWaiting = true
	answerAskedAt = lastToldAt
	WaitForBurstEnd()
	If akTalk.IsRunning() && MLW_Command.WaitForPlayerTurn(akTalk, channel) && MLW_Pace.TryReact("touch", akNpc, REACT_COOLDOWN)
		MLW_Command.RequestEventTurn(akTalk, channel)
	EndIf
	answerWaiting = false
EndFunction

Function WaitForBurstEnd()
	float started = Utility.GetCurrentRealTime()
	float now = started
	bool aliasWasEmpty = false  ; the ended session may still hold the alias: only a session begun after it was let go counts
	bool newSession = false
	While now - started < BURST_MAX_SECONDS && (now - lastToldAt < BURST_QUIET_SECONDS || newSession)
		Utility.Wait(0.5)
		now = Utility.GetCurrentRealTime()
		bool held = AwwwHoldsSomeone()
		If !held
			aliasWasEmpty = true
		EndIf
		newSession = aliasWasEmpty && held
	EndWhile
	Log("burst over after " + (now - started) + " s; asking for one answer")
EndFunction

; Awwww holds the touched NPC in its scene alias while a session runs.
bool Function AwwwHoldsSomeone()
	Quest awwwQuest = Game.GetFormFromFile(0x000800, "Awww.esp") as Quest
	If !awwwQuest
		Return false
	EndIf
	ReferenceAlias patee = awwwQuest.GetAlias(0) as ReferenceAlias
	Return patee && patee.GetReference()
EndFunction

Function KeepForLater(Actor akNpc, string asLine)
	StorageUtil.StringListAdd(akNpc, KEY_PENDING, Utility.GetCurrentGameTime() + "|" + asLine)
	While StorageUtil.StringListCount(akNpc, KEY_PENDING) > MAX_PENDING
		StorageUtil.StringListRemoveAt(akNpc, KEY_PENDING, 0)
	EndWhile
	Log("kept for " + akNpc.GetDisplayName() + ": " + asLine)
EndFunction

; Kept touches go to the NPC's next talk with the player (never to a radiant talk between NPCs or one with a child).
Event OnNpcAdded(Form akActor)
	Actor npc = akActor as Actor
	If !npc || npc == PlayerRef || StorageUtil.StringListCount(npc, KEY_PENDING) == 0
		Return
	EndIf
	MantellaConversation talk = Talk()
	If !talk || !talk.IsPlayerInConversation() || MinorInTalk(talk)
		Return
	EndIf
	float now = Utility.GetCurrentGameTime()
	int i = 0
	While i < StorageUtil.StringListCount(npc, KEY_PENDING)
		string entry = StorageUtil.StringListGet(npc, KEY_PENDING, i)
		int bar = StringUtil.Find(entry, "|")
		If bar > 0
			float at = StringUtil.Substring(entry, 0, bar) as float
			AddEvent("Earlier (" + AgoText(now - at) + "), with no conversation going on: " + StringUtil.Substring(entry, bar + 1))
		EndIf
		i += 1
	EndWhile
	StorageUtil.StringListClear(npc, KEY_PENDING)
	Log("told " + npc.GetDisplayName() + " " + i + " earlier touch(es)")
EndEvent

Function AddEvent(string asLine)
	int handle = ModEvent.Create("MantellaAddEvent")
	If handle
		ModEvent.PushString(handle, asLine)
		ModEvent.Send(handle)
	EndIf
EndFunction

; Care for the Relationships module: warm moods up, angry ones down (it keeps at most one change per game hour).
Function Score(Actor akNpc, float afWeight)
	If afWeight == 0.0
		Return
	EndIf
	int handle = ModEvent.Create("MLW_ScoreEvent")
	If handle
		ModEvent.PushForm(handle, akNpc)
		ModEvent.PushString(handle, "care")
		ModEvent.PushFloat(handle, afWeight)
		ModEvent.Send(handle)
	EndIf
EndFunction

; ---------------------------------------------------------------------------
; Helpers
; ---------------------------------------------------------------------------

MantellaConversation Function Talk()
	Return Game.GetFormFromFile(0x03D41A, "Mantella.esp") as MantellaConversation
EndFunction

bool Function InTalk(MantellaConversation akTalk, Actor akActor)
	int i = akTalk.CountActorsInConversation()
	While i > 0
		i -= 1
		If akTalk.GetActorInConversationByIndex(i) == akActor
			Return true
		EndIf
	EndWhile
	Return false
EndFunction

bool Function MinorInTalk(MantellaConversation akTalk)
	int i = akTalk.CountActorsInConversation()
	While i > 0
		i -= 1
		If IsMinor(akTalk.GetActorInConversationByIndex(i))
			Return true
		EndIf
	EndWhile
	Return false
EndFunction

bool Function IsMinor(Actor akActor)
	If !akActor
		Return false
	ElseIf akActor.IsChild()
		Return true
	EndIf
	Race actorRace = akActor.GetRace()
	Return actorRace && StringUtil.Find(MiscUtil.GetRaceEditorID(actorRace), "Child") >= 0
EndFunction

; "less than an hour ago", "about 3 hours ago", "2 days ago" for a span of game days.
string Function AgoText(float afDays)
	int hours = Math.Floor(afDays * 24.0 + 0.5)
	If hours < 1
		Return "less than an hour ago"
	ElseIf hours == 1
		Return "about an hour ago"
	ElseIf hours < 24
		Return "about " + hours + " hours ago"
	EndIf
	int days = Math.Floor(afDays + 0.5)
	If days <= 1
		Return "a day ago"
	EndIf
	Return days + " days ago"
EndFunction

string Function NameOf(Actor akActor)
	If !akActor
		Return "nobody"
	EndIf
	Return akActor.GetDisplayName()
EndFunction

Function Log(string asText)
	MLW_Hub hub = Game.GetFormFromFile(0x000820, HUB_PLUGIN) as MLW_Hub
	If hub
		hub.Log("touch", asText)
	EndIf
EndFunction
