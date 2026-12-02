Scriptname MLWM_Jobs extends Quest
{Mantella Living World - Missives: NPCs know the Missives board jobs that concern them. When an NPC joins a Mantella
conversation, the job quests (listed in MantellaLivingWorld/missives_jobs.json, editor ids) are checked, and what this
NPC knows goes into their file (npc/<base id>.json, "job") for the Integration Hub's extension: the giver of a posted or
taken job (the steward or Jarl for bounties) with its pay, how long the notice has been up and how much of the goods the
player carries; a courier job's recipient; a unique bounty target; the giver's household; the player's followers (the
jobs the player took); how jobs the player took ended (for a week); the steward and Jarl (how many jobs the player did
for their hold). No master: without Missives nothing is found.
A giver whose posted job has a place with a map marker (missives_places.json) gets "mlwm_place" 1 in their file, which
opens the MarkJobPlace action (mantella_mlwm_mark_job_place): the place goes on the player's map, without fast travel,
once per job. A taken job is not offered: Missives shows it on the map itself.

Missives keeps one quest per hold and job type: stage 0 posted on the board, 20 taken, 100 done, 103 failed (a courier
job not delivered), 105 given up (the notice thrown away), 110 ended (the quest stops and its aliases are cleared). The
pay and gather-count globals of each job are listed in missives_jobs.json (tools/make_job_data.py).
Settings (MantellaLivingWorld/missives_settings.json, not shipped; 1 on, 0 off, missing = on): "carry_count" (the giver
sees how much of the goods the player carries), "follower_jobs" (followers know the jobs the player took).}

Actor Property PlayerRef Auto

string Property JOBS = "MantellaLivingWorld/missives_jobs.json" AutoReadOnly
string Property DIR = "MantellaLivingWorld/npc/" AutoReadOnly
string Property SETTINGS = "MantellaLivingWorld/missives_settings.json" AutoReadOnly
string Property PLACES = "MantellaLivingWorld/missives_places.json" AutoReadOnly
string Property MARK_ACTION = "mantella_mlwm_mark_job_place" AutoReadOnly
int Property MAX_JOB_LINES = 2 AutoReadOnly  ; jobs an NPC knows as giver, recipient, target or household member
int Property MAX_FOLLOWER_JOBS = 3 AutoReadOnly
int Property MAX_OUTCOMES = 2 AutoReadOnly
float Property OUTCOME_DAYS = 7.0 AutoReadOnly  ; how long the giver's line says how a job ended
float Property TRACK_HOURS = 6.0 AutoReadOnly  ; without World: the jobs the player took are looked at this often

Event OnInit()
	Register()
EndEvent

bool scanning = false  ; one scan of the job quests at a time
bool cached = false  ; the giver cache was built this session
bool rescan = false  ; a location change came during a scan: one more scan when it ends
bool tracking = false  ; one pass over the taken jobs at a time (without World)
float trackedAt = -1.0  ; game time of the last pass over the taken jobs (without World)

Function Register()
	RegisterForModEvent("MantellaConversation_NPC_Added", "OnNpcAdded")
	RegisterForModEvent("MantellaConversation_Advanced_Action_" + MARK_ACTION, "OnMarkJobPlace")
	RegisterForModEvent("MantellaConversation_Action_" + MARK_ACTION, "OnMarkJobPlaceLegacy")  ; sent without arguments
	scanning = false
	rescan = false
	cached = false  ; quests and aliases may differ in the loaded save: built again at the next location change or join
	tracking = false
	RegisterForSingleUpdate(10.0)  ; build the cache soon after load, so the first talk does not wait on the scan
EndFunction

Event OnUpdate()
	If MissivesLoaded() && !cached && !scanning
		OfferNearbyWork(false)
	EndIf
EndEvent

bool Function MissivesLoaded()
	Return Game.IsPluginInstalled("Missives.esp")
EndFunction

Event OnNpcAdded(Form akActor)
	TimingRow("OnNpcAdded_start")
	Actor npc = akActor as Actor
	If !npc || npc == PlayerRef
		Return
	EndIf
	string path = DIR + BaseId(npc) + ".json"
	string job = ""  ; without Missives an old line is cleared
	int markable = 0
	If MissivesLoaded()
		job = JobsOf(npc)
		markable = (MarkableJob(npc) != None) as int
	EndIf
	bool changed = false
	If JsonUtil.GetStringValue(path, "job") != job  ; written only when it changed
		JsonUtil.SetStringValue(path, "job", job)
		changed = true
	EndIf
	If JsonUtil.GetIntValue(path, "mlwm_place", 0) != markable  ; missing reads 0: the action stays shut
		JsonUtil.SetIntValue(path, "mlwm_place", markable)
		changed = true
	EndIf
	If changed
		JsonUtil.Save(path)
	EndIf
	TimingRow("OnNpcAdded_end")
EndEvent

; Speed testing (off by default): one stage-time row for this script.
Function TimingRow(string asStage)
	If StorageUtil.GetIntValue(None, "MLW_TimingOn", 0) == 1
		MiscUtil.WriteToFile("Data/SKSE/Plugins/StorageUtilData/MantellaLivingWorld/timing_game.csv", StorageUtil.GetIntValue(None, "MLW_TimingTalk", 0) + "," + Utility.GetCurrentRealTime() + ",MLWM_Jobs," + asStage + ",\n", true, false)
	EndIf
EndFunction

; A switch in missives_settings.json (missing: on).
bool Function SettingOn(string asKey)
	Return JsonUtil.GetIntValue(SETTINGS, asKey, 1) != 0
EndFunction

; NPCs who come to talk (Mantella Living World - World, MLWW_Initiative): a giver of a posted job nearby has work to
; offer. Shared StorageUtil list, so neither module needs the other; each job is offered once. An offer that is no
; longer true (the job was taken, finished, dropped or replaced by a new one) is taken back before the giver comes over.
; abLocationChange: called on a location change (false: a join building the giver cache).
Function OfferNearbyWork(bool abLocationChange = true)
	If !MissivesLoaded()
		Return
	EndIf
	; offers are for World's NPCs who walk up to the player; without World only the giver cache is built
	bool offers = Game.IsPluginInstalled("Mantella Living World - World.esp")
	If scanning
		If abLocationChange
			rescan = true
		EndIf
		Return
	EndIf
	If abLocationChange && !offers
		cached = false  ; no offers to make: the cache is built again at the next join
		TrackTakenJobs()
		Return
	EndIf
	scanning = true
	rescan = false
	bool again = true
	While again
		cached = false  ; while the cache is emptied and built again, a join reads the quests (ScanJobs), not half a cache
		ClearCache()
		int questCount = JsonUtil.StringListCount(JOBS, "quests")
		int i = 0
		While i < questCount
			ScanQuest(JsonUtil.StringListGet(JOBS, "quests", i), offers)
			i += 1
		EndWhile
		cached = true
		again = rescan && offers
		If rescan && !offers
			cached = false  ; the location changed while a join built the cache
		EndIf
		rescan = false
	EndWhile
	scanning = false
EndFunction

; Without World there is no scan on a location change, so the jobs the player took are looked at here instead (at
; most every TRACK_HOURS game hours): a job taken is remembered while its giver is known, and its outcome is kept when it
; ends.
Function TrackTakenJobs()
	float now = Utility.GetCurrentGameTime()
	If tracking || (trackedAt >= 0.0 && now - trackedAt < TRACK_HOURS / 24.0 && now >= trackedAt)
		Return
	EndIf
	tracking = true
	trackedAt = now
	int questCount = JsonUtil.StringListCount(JOBS, "quests")
	int i = 0
	While i < questCount
		Quest jobQuest = Quest.GetQuest(JsonUtil.StringListGet(JOBS, "quests", i))
		If jobQuest
			TrackTaken(jobQuest, JsonUtil.StringListGet(JOBS, "quests", i))
		EndIf
		i += 1
	EndWhile
	tracking = false
EndFunction

; One job quest of the scan: takes back an offer that is no longer true, keeps how long a notice has been up and how a
; taken job ended, adds the quest to the giver cache, and offers a posted job whose giver is near the player (abOffers:
; World is installed).
Function ScanQuest(string asId, bool abOffers)
	Quest jobQuest = Quest.GetQuest(asId)
	If !jobQuest
		Return
	EndIf
	If StorageUtil.GetIntValue(jobQuest, "MLWM_Offered") == 1 && OfferIsStale(jobQuest, asId)
		WithdrawOffer(jobQuest)  ; a new job on the same quest may be offered again
	EndIf
	TrackPosting(jobQuest, asId)
	TrackTaken(jobQuest, asId)
	If jobQuest.IsRunning() && jobQuest.GetStage() < 100
		CacheQuest(jobQuest, asId)
	EndIf
	If abOffers && jobQuest.IsRunning() && jobQuest.GetStage() == 0 && StorageUtil.GetIntValue(jobQuest, "MLWM_Offered") == 0
		OfferJob(jobQuest, asId)
	EndIf
EndFunction

; An offer made on this quest is no longer true: the job was taken, finished or dropped, or a new job replaced it.
bool Function OfferIsStale(Quest akQuest, string asId)
	Actor offeredTo = StorageUtil.GetFormValue(akQuest, "MLWM_OfferedTo") as Actor
	Return !akQuest.IsRunning() || akQuest.GetStage() != 0 || (offeredTo && OfferLine(akQuest, asId, offeredTo) != StorageUtil.GetStringValue(akQuest, "MLWM_OfferedLine"))
EndFunction

; The giver of a posted job, when near the player, wants to walk up and offer it (World's shared list).
Function OfferJob(Quest akQuest, string asId)
	Actor giver = AliasActor(akQuest, "QuestGiver")
	If !giver || !giver.Is3DLoaded() || giver.IsDead() || giver.GetDistance(PlayerRef) >= 3000.0
		Return
	EndIf
	string line = OfferLine(akQuest, asId, giver)
	If line == ""
		Return
	EndIf
	StorageUtil.SetIntValue(akQuest, "MLWM_Offered", 1)
	StorageUtil.SetFormValue(akQuest, "MLWM_OfferedTo", giver)
	StorageUtil.SetStringValue(akQuest, "MLWM_OfferedLine", line)
	StorageUtil.FormListAdd(None, "MLWW_WantsToTell", giver, false)
	StorageUtil.SetStringValue(giver, "MLWW_WantsToTellWhy", "has work to offer: " + line)
	StorageUtil.SetFormValue(giver, "MLWW_WantsToTellQuest", akQuest)  ; World drops the visit when this quest moves on
	StorageUtil.SetIntValue(giver, "MLWW_WantsToTellStage", akQuest.GetStage())
EndFunction

; The giver cache: on each NPC who knows a job (giver, steward or Jarl, recipient, bounty target), the job quests they
; know ("MLWM_JobIds") with the stage the line was made at ("MLWM_JobStages") and the line ("MLWM_JobLines"), and
; their home ("MLWM_Home", for the household check), so a join reads that instead of every job quest. "MLWM_CachedIds"
; lists every open job quest (for the followers' list).
Function ClearCache()
	int i = StorageUtil.FormListCount(self, "MLWM_CachedGivers")
	While i > 0
		i -= 1
		Form giver = StorageUtil.FormListGet(self, "MLWM_CachedGivers", i)
		StorageUtil.StringListClear(giver, "MLWM_JobIds")
		StorageUtil.IntListClear(giver, "MLWM_JobStages")
		StorageUtil.StringListClear(giver, "MLWM_JobLines")
		StorageUtil.UnsetFormValue(giver, "MLWM_Home")
	EndWhile
	StorageUtil.FormListClear(self, "MLWM_CachedGivers")
	StorageUtil.StringListClear(self, "MLWM_CachedIds")
EndFunction

Function CacheQuest(Quest akQuest, string asId)
	StorageUtil.StringListAdd(self, "MLWM_CachedIds", asId, false)
	Actor[] candidates = new Actor[5]
	candidates[0] = AliasActor(akQuest, "QuestGiver")
	If !candidates[0]
		candidates[1] = AliasActor(akQuest, "Steward")
		candidates[2] = AliasActor(akQuest, "Jarl")
		candidates[3] = BountyTarget(akQuest)
	Else
		candidates[4] = AliasActor(akQuest, "recipient")
	EndIf
	int i = 0
	While i < candidates.Length
		Actor who = candidates[i]
		If who
			string line = JobLine(akQuest, asId, who)
			If line != ""
				StorageUtil.FormListAdd(self, "MLWM_CachedGivers", who, false)
				StorageUtil.StringListAdd(who, "MLWM_JobIds", asId)
				StorageUtil.IntListAdd(who, "MLWM_JobStages", akQuest.GetStage())
				StorageUtil.StringListAdd(who, "MLWM_JobLines", line)
				StorageUtil.SetFormValue(who, "MLWM_Home", who.GetEditorLocation())
			EndIf
		EndIf
		i += 1
	EndWhile
EndFunction

; Takes a job offer back: the giver no longer walks up about it (only when that is still their reason; another
; module's reason is left alone).
Function WithdrawOffer(Quest akQuest)
	Actor giver = StorageUtil.GetFormValue(akQuest, "MLWM_OfferedTo") as Actor
	If !giver
		giver = AliasActor(akQuest, "QuestGiver")  ; offers made before the giver was stored
	EndIf
	; Only when the reason is this job's line: one giver with two jobs keeps the reason of the other one. Offers made
	; before the line was stored match on the prefix.
	string why = StorageUtil.GetStringValue(giver, "MLWW_WantsToTellWhy")
	string offered = StorageUtil.GetStringValue(akQuest, "MLWM_OfferedLine")
	bool ours = StringUtil.Find(why, "has work to offer: ") == 0
	If offered != ""
		ours = why == "has work to offer: " + offered
	EndIf
	If giver && ours
		StorageUtil.FormListRemove(None, "MLWW_WantsToTell", giver, true)
		StorageUtil.UnsetStringValue(giver, "MLWW_WantsToTellWhy")
		StorageUtil.UnsetFormValue(giver, "MLWW_WantsToTellQuest")
		StorageUtil.UnsetIntValue(giver, "MLWW_WantsToTellStage")
	EndIf
	StorageUtil.UnsetIntValue(akQuest, "MLWM_Offered")
	StorageUtil.UnsetFormValue(akQuest, "MLWM_OfferedTo")
	StorageUtil.UnsetStringValue(akQuest, "MLWM_OfferedLine")
EndFunction

; ---- What an NPC knows, at a join ----

; The NPC's job text: at most MAX_JOB_LINES jobs they know (their own first, then their household's), how jobs the player
; took from them ended, the player's record with their hold (steward, Jarl) and the jobs the player took (followers).
; From the giver cache when it was built this session: the cache says which jobs to look at, and each line is worked out
; again (the job may have changed on the same quest).
string Function JobsOf(Actor akNpc)
	If !cached && !scanning
		OfferNearbyWork(false)  ; the first join after a load, before any location change
	EndIf
	If !cached
		Return Join(ScanJobs(akNpc), OutcomeLines(akNpc))
	EndIf
	string[] lines = new string[2]
	int count = AddJobsOf(akNpc, "", lines, 0)
	count = AddHouseholdJobs(akNpc, lines, count)
	string out = JoinLines(lines, count)
	out = Join(out, OutcomeLines(akNpc))
	out = Join(out, HoldRecord(akNpc))
	Return Join(out, FollowerJobs(akNpc))
EndFunction

; Adds the lines of the jobs akKnower knows (from the cache) to akLines, each after asPrefix, up to the array's size.
; Returns the new count.
int Function AddJobsOf(Actor akKnower, string asPrefix, string[] akLines, int aiCount)
	int count = StorageUtil.StringListCount(akKnower, "MLWM_JobIds")
	int i = 0
	While i < count && aiCount < akLines.Length
		string id = StorageUtil.StringListGet(akKnower, "MLWM_JobIds", i)
		Quest jobQuest = Quest.GetQuest(id)
		If jobQuest && jobQuest.IsRunning() && jobQuest.GetStage() < 100  ; not gone or finished; JobLine checks the role
			string line = JobLine(jobQuest, id, akKnower)
			If line != ""
				akLines[aiCount] = asPrefix + line
				aiCount += 1
			EndIf
		EndIf
		i += 1
	EndWhile
	Return aiCount
EndFunction

; The giver's household: an NPC who lives where a job's giver lives (same editor location) and is at least a friend of
; theirs (vanilla relationship rank 1 or more: family, friends, coworkers) knows the giver's jobs, in third person.
int Function AddHouseholdJobs(Actor akNpc, string[] akLines, int aiCount)
	Location home = akNpc.GetEditorLocation()
	If !home
		Return aiCount
	EndIf
	string npcName = akNpc.GetDisplayName()
	int i = StorageUtil.FormListCount(self, "MLWM_CachedGivers")
	While i > 0 && aiCount < akLines.Length
		i -= 1
		Actor giver = StorageUtil.FormListGet(self, "MLWM_CachedGivers", i) as Actor
		If giver && giver != akNpc && StorageUtil.GetFormValue(giver, "MLWM_Home") == home && akNpc.GetRelationshipRank(giver) >= 1
			aiCount = AddJobsOf(giver, npcName + " knows this from " + giver.GetDisplayName() + ": ", akLines, aiCount)
		EndIf
	EndWhile
	Return aiCount
EndFunction

string Function ScanJobs(Actor akNpc)
	string out = ""
	int found = 0
	int questCount = JsonUtil.StringListCount(JOBS, "quests")
	int i = 0
	While i < questCount && found < MAX_JOB_LINES
		string id = JsonUtil.StringListGet(JOBS, "quests", i)
		Quest jobQuest = Quest.GetQuest(id)
		If jobQuest && jobQuest.IsRunning() && jobQuest.GetStage() < 100
			string line = JobLine(jobQuest, id, akNpc)
			If line != ""
				out = Join(out, line)
				found += 1
			EndIf
		EndIf
		i += 1
	EndWhile
	Return out
EndFunction

; The jobs the player took and has not finished, for a follower (a teammate or hired): at most MAX_FOLLOWER_JOBS.
string Function FollowerJobs(Actor akNpc)
	If !SettingOn("follower_jobs") || !IsFollower(akNpc)
		Return ""
	EndIf
	string list = ""
	int listed = 0
	int count = StorageUtil.StringListCount(self, "MLWM_CachedIds")
	int i = 0
	While i < count && listed < MAX_FOLLOWER_JOBS
		string id = StorageUtil.StringListGet(self, "MLWM_CachedIds", i)
		Quest jobQuest = Quest.GetQuest(id)
		If jobQuest && jobQuest.IsRunning() && jobQuest.GetStage() >= 20 && jobQuest.GetStage() < 100
			string what = JobWhat(jobQuest, id)
			If what != ""
				If list != ""
					list += "; "
				EndIf
				list += what
				listed += 1
			EndIf
		EndIf
		i += 1
	EndWhile
	If list == ""
		Return ""
	EndIf
	Return "Jobs " + PlayerRef.GetDisplayName() + " took from the job boards and has not finished: " + list + "."
EndFunction

; In the party: a teammate or hired (CurrentFollowerFaction rank 0 or more), as the Integration Hub tells them apart.
bool Function IsFollower(Actor akNpc)
	If akNpc.IsPlayerTeammate()
		Return true
	EndIf
	Faction current = Game.GetFormFromFile(0x05C84E, "Skyrim.esm") as Faction
	Return current && akNpc.GetFactionRank(current) >= 0
EndFunction

; ---- Job lines ----

; What the job is, without who knows it: the same words for every NPC who knows it. "" for a job with no giver that is
; not a hold bounty.
string Function JobWhat(Quest akQuest, string asId)
	; a quest with a QuestGiver (Missives Expansion KillPests) is that person's job, not a hold bounty
	Actor giver = AliasActor(akQuest, "QuestGiver")
	string kind = JobKind(asId, giver != None)
	If kind == "bounty"
		Return BountyWhat(akQuest)
	ElseIf !giver
		Return ""
	EndIf
	string who = giver.GetDisplayName()
	string item = AliasItem(akQuest, "Item")
	If item == ""
		item = AliasItem(akQuest, "Book")
	EndIf
	string what = ""
	If kind == "kill"
		what = who + " wants the " + Either(AliasName(akQuest, "Target"), "pests") + " nearby dealt with"
		string den = AliasPlace(akQuest, "Den")
		If den != ""
			what += "; they are at " + den
		EndIf
	ElseIf kind == "courier"
		what = who + " needs " + Either(item, "a package") + " delivered"
		string to = AliasName(akQuest, "recipient")
		string city = AliasPlace(akQuest, "City")
		If to != ""
			what += " to " + to
		EndIf
		If city != ""
			what += " in " + city
		EndIf
	ElseIf kind == "retrieve"
		what = who + " wants " + Either(item, "a lost belonging") + " brought back"
		string place = AliasPlace(akQuest, "Dungeon")
		If place != ""
			what += " from " + place
		EndIf
	ElseIf kind == "thief"
		what = "A thief stole " + Either(item, "something") + " from " + who
	Else
		what = who + " wants " + Either(item, "some goods") + " brought over"
	EndIf
	Return what
EndFunction

; The kind of job, from its editor id: bounty (no giver: the hold's), kill, courier, retrieve, thief, or gather (the rest).
string Function JobKind(string asId, bool abHasGiver)
	bool kill = StringUtil.Find(asId, "Kill") >= 0
	If !abHasGiver && (kill || StringUtil.Find(asId, "TrackFugitive") >= 0)
		Return "bounty"
	ElseIf kill
		Return "kill"
	ElseIf StringUtil.Find(asId, "Courier") >= 0
		Return "courier"
	ElseIf StringUtil.Find(asId, "Retrieve") >= 0
		Return "retrieve"
	ElseIf StringUtil.Find(asId, "TrackThief") >= 0
		Return "thief"
	EndIf
	Return "gather"
EndFunction

string Function BountyWhat(Quest akQuest)
	string what = "The hold has posted a bounty"
	string target = AliasName(akQuest, "target")
	If target == ""
		target = AliasName(akQuest, "Criminal")
	EndIf
	string place = AliasPlace(akQuest, "Dungeon")
	If place == ""
		place = AliasPlace(akQuest, "Den")
	EndIf
	If target != ""
		what += " on " + target
	EndIf
	If place != ""
		what += " at " + place
	EndIf
	Return what
EndFunction

; How akNpc knows the job: "giver" (its quest giver, or the steward or Jarl for a hold bounty), "recipient" (a courier
; job's addressee), "target" (a unique NPC with the bounty on them), or "" (they do not).
string Function RoleOf(Quest akQuest, string asId, Actor akNpc)
	Actor giver = AliasActor(akQuest, "QuestGiver")
	If JobKind(asId, giver != None) == "bounty"
		If AliasActor(akQuest, "Steward") == akNpc || AliasActor(akQuest, "Jarl") == akNpc
			Return "giver"
		ElseIf BountyTarget(akQuest) == akNpc && akNpc.GetActorBase().IsUnique()  ; a spawned bandit shares its file
			Return "target"
		EndIf
		Return ""
	ElseIf !giver
		Return ""
	ElseIf giver == akNpc
		Return "giver"
	ElseIf StringUtil.Find(asId, "Courier") >= 0 && AliasActor(akQuest, "recipient") == akNpc
		Return "recipient"
	EndIf
	Return ""
EndFunction

; The job in a line about this NPC (by name), as they know it; "" when they do not.
string Function JobLine(Quest akQuest, string asId, Actor akNpc)
	string role = RoleOf(akQuest, asId, akNpc)
	If role == "giver"
		Return GiverCore(akQuest, asId, akNpc) + JobDetails(akQuest, asId)
	ElseIf role == "recipient"
		Return RecipientLine(akQuest, akNpc)
	ElseIf role == "target"
		Return TargetLine(akQuest, akNpc)
	EndIf
	Return ""
EndFunction

; The giver's line without the details that change by the day (pay, notice age, goods carried): what a walk-up offer
; is made with and compared against, so an offer is made once per job.
string Function OfferLine(Quest akQuest, string asId, Actor akNpc)
	If RoleOf(akQuest, asId, akNpc) != "giver"
		Return ""
	EndIf
	Return GiverCore(akQuest, asId, akNpc)
EndFunction

string Function GiverCore(Quest akQuest, string asId, Actor akNpc)
	string what = JobWhat(akQuest, asId)
	If what == ""
		Return ""
	EndIf
	string who = akNpc.GetDisplayName()
	If akQuest.GetStage() >= 20
		Return what + "; " + PlayerRef.GetDisplayName() + " took " + who + "'s notice from the job board and is on it."
	EndIf
	Return what + "; " + who + " posted a notice on the job board, and whoever wants the work takes it from there."
EndFunction

; Facts the giver knows besides the job: the pay, and how long the notice has been up (posted) or how much of the goods
; the player carries (taken).
string Function JobDetails(Quest akQuest, string asId)
	string out = PayText(akQuest, asId)
	If akQuest.GetStage() == 0
		Return out + PostedText(akQuest)
	EndIf
	Return out + CarryText(akQuest, asId)
EndFunction

; The pay, from the job's own reward global (missives_jobs.json). A courier is paid when they collect the package and
; again on delivery.
string Function PayText(Quest akQuest, string asId)
	GlobalVariable reward = JobGlobal("reward", asId)
	If !reward || reward.GetValue() < 1.0
		Return ""
	EndIf
	int gold = reward.GetValue() as int
	If StringUtil.Find(asId, "Courier") >= 0
		Return " It pays " + gold + " gold on pickup and " + gold + " more on delivery."
	EndIf
	Return " It pays " + gold + " gold."
EndFunction

; How long the notice has been up, from when the scan first saw this job posted (TrackPosting).
string Function PostedText(Quest akQuest)
	float postedAt = StorageUtil.GetFloatValue(akQuest, "MLWM_PostedAt", -1.0)
	If postedAt < 0.0
		Return ""
	EndIf
	int days = (Utility.GetCurrentGameTime() - postedAt) as int
	If days < 1
		Return ""
	ElseIf days == 1
		Return " The notice has been up since yesterday."
	EndIf
	Return " The notice has been up for " + days + " days."
EndFunction

; A taken job: how many of the wanted goods the player carries (gather jobs with a wanted count), or that the player has
; the job's own item with them (the item reference itself, not any item of that kind). "" when they carry none.
string Function CarryText(Quest akQuest, string asId)
	If !SettingOn("carry_count")
		Return ""
	EndIf
	ObjectReference item = AliasRef(akQuest, "Item")
	If !item || !item.GetBaseObject()
		Return ""
	EndIf
	string player = PlayerRef.GetDisplayName()
	GlobalVariable wanted = JobGlobal("total", asId)
	If wanted
		int carried = PlayerRef.GetItemCount(item.GetBaseObject())
		int total = wanted.GetValue() as int
		If carried < 1
			Return ""
		ElseIf total > 0 && carried >= total
			Return " " + player + " carries all " + total + " of them now."
		ElseIf total > 0
			Return " " + player + " carries " + carried + " of the " + total + " wanted."
		EndIf
		Return ""
	EndIf
	string kind = JobKind(asId, true)
	If (kind == "retrieve" || kind == "thief") && PlayerRef.GetItemCount(item) > 0
		Return " " + player + " has the " + item.GetBaseObject().GetName() + " with them now."
	EndIf
	Return ""
EndFunction

; A courier job's addressee: who is sending what, and whether the player took it or carries it now.
string Function RecipientLine(Quest akQuest, Actor akNpc)
	Actor giver = AliasActor(akQuest, "QuestGiver")
	ObjectReference item = AliasRef(akQuest, "Item")
	string line = giver.GetDisplayName() + " is sending " + Either(AliasItem(akQuest, "Item"), "a package") + " to " + akNpc.GetDisplayName() + " by courier"
	string player = PlayerRef.GetDisplayName()
	If akQuest.GetStage() < 20
		Return line + "; the job notice is still on the board."
	ElseIf item && PlayerRef.GetItemCount(item) > 0
		Return line + "; " + player + " took the job and has it with them now."
	EndIf
	Return line + "; " + player + " took the job."
EndFunction

; A unique NPC with a hold bounty on them: they know, and know when the player took the notice.
string Function TargetLine(Quest akQuest, Actor akNpc)
	string line = "The hold has posted a bounty on " + akNpc.GetDisplayName()
	If akQuest.GetStage() >= 20
		Return line + "; " + PlayerRef.GetDisplayName() + " took the bounty notice."
	EndIf
	Return line + "; the notice is on the job board."
EndFunction

Actor Function BountyTarget(Quest akQuest)
	Actor target = AliasActor(akQuest, "target")
	If !target
		target = AliasActor(akQuest, "Criminal")
	EndIf
	Return target
EndFunction

; The job's global of this kind ("reward", "total") from missives_jobs.json: local FormID in "int", plugin in "string".
GlobalVariable Function JobGlobal(string asKind, string asId)
	string globalKey = asKind + ":" + asId
	int localId = JsonUtil.GetIntValue(JOBS, globalKey, 0)
	string plugin = JsonUtil.GetStringValue(JOBS, globalKey, "")
	If localId == 0 || plugin == "" || !Game.IsPluginInstalled(plugin)
		Return None
	EndIf
	Return Game.GetFormFromFile(localId, plugin) as GlobalVariable
EndFunction

; ---- Notice age and outcomes ----

; When the scan first sees a job posted, the time is kept on the quest; a new job on the same quest (other words) starts
; again. Taken or ended: forgotten.
Function TrackPosting(Quest akQuest, string asId)
	If !akQuest.IsRunning() || akQuest.GetStage() != 0
		StorageUtil.UnsetFloatValue(akQuest, "MLWM_PostedAt")
		StorageUtil.UnsetStringValue(akQuest, "MLWM_PostedJob")
		Return
	EndIf
	string what = JobWhat(akQuest, asId)
	If what != StorageUtil.GetStringValue(akQuest, "MLWM_PostedJob")
		StorageUtil.SetStringValue(akQuest, "MLWM_PostedJob", what)
		StorageUtil.SetFloatValue(akQuest, "MLWM_PostedAt", Utility.GetCurrentGameTime())
		StorageUtil.UnsetIntValue(akQuest, "MLWM_Marked")  ; a new job: its place may be marked
	EndIf
EndFunction

; A job the player took: its giver, what it was and its hold are kept on the quest, because Missives clears the aliases
; when the job ends. Once it has ended, how it ended goes to the giver. A quest found posted again (a new job) had its
; stages reset, so nothing is said about the old one.
Function TrackTaken(Quest akQuest, string asId)
	bool open = akQuest.IsRunning() && akQuest.GetStage() < 100
	Actor giver = StorageUtil.GetFormValue(akQuest, "MLWM_TakenBy") as Actor
	If open && akQuest.GetStage() >= 20
		If !giver
			RememberTaken(akQuest, asId)
		EndIf
		Return
	ElseIf !giver
		Return
	EndIf
	string job = StorageUtil.GetStringValue(akQuest, "MLWM_TakenJob")
	Location hold = StorageUtil.GetFormValue(akQuest, "MLWM_TakenHold") as Location
	ForgetTaken(akQuest)  ; first, so a second pass at the same time does not count it again
	If !open
		RecordOutcome(akQuest, giver, job, hold)
	EndIf
EndFunction

Function RememberTaken(Quest akQuest, string asId)
	Actor giver = AliasActor(akQuest, "QuestGiver")
	If !giver
		giver = AliasActor(akQuest, "Steward")
	EndIf
	string what = JobWhat(akQuest, asId)
	If !giver || what == ""
		Return
	EndIf
	StorageUtil.SetFormValue(akQuest, "MLWM_TakenBy", giver)
	StorageUtil.SetStringValue(akQuest, "MLWM_TakenJob", what)
	LocationAlias hold = akQuest.GetAliasByName("Hold") as LocationAlias
	If hold && hold.GetLocation()
		StorageUtil.SetFormValue(akQuest, "MLWM_TakenHold", hold.GetLocation())
	EndIf
EndFunction

Function ForgetTaken(Quest akQuest)
	StorageUtil.UnsetFormValue(akQuest, "MLWM_TakenBy")
	StorageUtil.UnsetStringValue(akQuest, "MLWM_TakenJob")
	StorageUtil.UnsetFormValue(akQuest, "MLWM_TakenHold")
EndFunction

; How the job ended, kept on the giver for OUTCOME_DAYS; a done job also counts for its hold.
Function RecordOutcome(Quest akQuest, Actor akGiver, string asJob, Location akHold)
	string outcome = OutcomeText(akQuest, akGiver, asJob)
	If outcome == ""
		Return
	EndIf
	StorageUtil.StringListAdd(akGiver, "MLWM_Outcomes", outcome)
	StorageUtil.FloatListAdd(akGiver, "MLWM_OutcomeTimes", Utility.GetCurrentGameTime())
	Location hold = akHold
	If akQuest.IsStageDone(100) && hold
		StorageUtil.AdjustIntValue(hold, "MLWM_JobsDone", 1)
		StorageUtil.FormListAdd(self, "MLWM_Holds", hold, false)
	EndIf
EndFunction

; The outcome from Missives' stages: 100 done, 103 failed (a courier job not delivered), 105 given up. "" for none
; (the stages were reset by a new job).
string Function OutcomeText(Quest akQuest, Actor akGiver, string asJob)
	string player = PlayerRef.GetDisplayName()
	string who = akGiver.GetDisplayName()
	string job = asJob
	If akQuest.IsStageDone(100)
		Return player + " did the job " + who + " posted on the job board (" + job + ") and was paid"
	ElseIf akQuest.IsStageDone(103)
		Return player + " took " + who + "'s courier job (" + job + ") and never delivered it"
	ElseIf akQuest.IsStageDone(105)
		Return player + " took " + who + "'s notice from the job board (" + job + ") and then gave the job up"
	EndIf
	Return ""
EndFunction

; How jobs the player took from this NPC ended, in the last OUTCOME_DAYS (older ones are dropped here).
string Function OutcomeLines(Actor akNpc)
	float now = Utility.GetCurrentGameTime()
	int i = StorageUtil.StringListCount(akNpc, "MLWM_Outcomes")
	string out = ""
	int shown = 0
	While i > 0
		i -= 1
		float days = now - StorageUtil.FloatListGet(akNpc, "MLWM_OutcomeTimes", i)
		If days > OUTCOME_DAYS || days < 0.0
			StorageUtil.StringListRemoveAt(akNpc, "MLWM_Outcomes", i)
			StorageUtil.FloatListRemoveAt(akNpc, "MLWM_OutcomeTimes", i)
		ElseIf shown < MAX_OUTCOMES
			out = Join(out, StorageUtil.StringListGet(akNpc, "MLWM_Outcomes", i) + ", " + DaysAgo(days) + ".")
			shown += 1
		EndIf
	EndWhile
	Return out
EndFunction

string Function DaysAgo(float afDays)
	If afDays < 1.0
		Return "today"
	ElseIf afDays < 2.0
		Return "yesterday"
	EndIf
	Return (afDays as int) + " days ago"
EndFunction

; A steward or Jarl knows how many jobs the player did for their hold (the hold they are in now).
string Function HoldRecord(Actor akNpc)
	If !IsHoldAuthority(akNpc)
		Return ""
	EndIf
	Location here = akNpc.GetCurrentLocation()
	If !here
		Return ""
	EndIf
	int i = StorageUtil.FormListCount(self, "MLWM_Holds")
	While i > 0
		i -= 1
		Location hold = StorageUtil.FormListGet(self, "MLWM_Holds", i) as Location
		If hold && (hold == here || hold.IsChild(here))
			int done = StorageUtil.GetIntValue(hold, "MLWM_JobsDone")
			If done == 1
				Return PlayerRef.GetDisplayName() + " has done 1 job from the job board for people in " + hold.GetName() + "."
			ElseIf done > 1
				Return PlayerRef.GetDisplayName() + " has done " + done + " jobs from the job board for people in " + hold.GetName() + "."
			EndIf
			Return ""
		EndIf
	EndWhile
	Return ""
EndFunction

; JobJarlFaction or JobStewardFaction.
bool Function IsHoldAuthority(Actor akNpc)
	Faction jarl = Game.GetFormFromFile(0x050920, "Skyrim.esm") as Faction
	Faction steward = Game.GetFormFromFile(0x050922, "Skyrim.esm") as Faction
	Return (jarl && akNpc.IsInFaction(jarl)) || (steward && akNpc.IsInFaction(steward))
EndFunction

; ---- Job place on the map ----

Event OnMarkJobPlace(Form akSpeaker, Form akConversation, int aiArguments)
	MarkJobPlace(akSpeaker as Actor)
EndEvent

Event OnMarkJobPlaceLegacy(Form akSpeaker)
	MarkJobPlace(akSpeaker as Actor)
EndEvent

; The speaker's posted job place goes on the player's map (no fast travel); the talk is told what happened.
Function MarkJobPlace(Actor akSpeaker)
	If !akSpeaker || !MissivesLoaded()
		Return
	EndIf
	string who = akSpeaker.GetDisplayName()
	Quest jobQuest = MarkableJob(akSpeaker)
	If !jobQuest
		SendEvent(who + " has no posted job with a place to mark on the map.")
		Return
	EndIf
	string place = JobPlace(jobQuest)
	PlaceMarker(place).AddToMap(false)
	StorageUtil.SetIntValue(jobQuest, "MLWM_Marked", 1)
	SendEvent(who + " marked " + place + " on " + PlayerRef.GetDisplayName() + "'s map.")
EndFunction

; The NPC's posted job (stage 0, they are its giver) whose place has a map marker and was not marked yet; None if none.
Quest Function MarkableJob(Actor akNpc)
	int count = StorageUtil.StringListCount(akNpc, "MLWM_JobIds")
	int i = 0
	While i < count
		string id = StorageUtil.StringListGet(akNpc, "MLWM_JobIds", i)
		Quest jobQuest = Quest.GetQuest(id)
		If jobQuest && jobQuest.IsRunning() && jobQuest.GetStage() == 0 && StorageUtil.GetIntValue(jobQuest, "MLWM_Marked") == 0 && RoleOf(jobQuest, id, akNpc) == "giver" && PlaceMarker(JobPlace(jobQuest))
			Return jobQuest
		EndIf
		i += 1
	EndWhile
	Return None
EndFunction

string Function JobPlace(Quest akQuest)
	Return Either(AliasPlace(akQuest, "Dungeon"), AliasPlace(akQuest, "Den"))
EndFunction

; The map marker of a place by name (missives_places.json); None when unknown.
ObjectReference Function PlaceMarker(string asPlace)
	If asPlace == ""
		Return None
	EndIf
	int localId = JsonUtil.GetIntValue(PLACES, asPlace, 0)
	string plugin = JsonUtil.GetStringValue(PLACES, asPlace, "")
	If localId == 0 || plugin == ""
		Return None
	EndIf
	Return Game.GetFormFromFile(localId, plugin) as ObjectReference
EndFunction

Function SendEvent(string asLine)
	int handle = ModEvent.Create("MantellaAddEvent")
	If handle
		ModEvent.PushString(handle, asLine)
		ModEvent.Send(handle)
	EndIf
EndFunction

; ---- Helpers ----

Actor Function AliasActor(Quest akQuest, string asAlias)
	ReferenceAlias refAlias = akQuest.GetAliasByName(asAlias) as ReferenceAlias
	If refAlias
		Return refAlias.GetActorRef()
	EndIf
	Return None
EndFunction

ObjectReference Function AliasRef(Quest akQuest, string asAlias)
	ReferenceAlias refAlias = akQuest.GetAliasByName(asAlias) as ReferenceAlias
	If refAlias
		Return refAlias.GetRef()
	EndIf
	Return None
EndFunction

string Function AliasName(Quest akQuest, string asAlias)
	ObjectReference ref = AliasRef(akQuest, asAlias)
	If ref
		Return ref.GetDisplayName()
	EndIf
	Return ""
EndFunction

string Function AliasItem(Quest akQuest, string asAlias)
	ObjectReference ref = AliasRef(akQuest, asAlias)
	If ref && ref.GetBaseObject()
		Return ref.GetBaseObject().GetName()
	EndIf
	Return ""
EndFunction

string Function AliasPlace(Quest akQuest, string asAlias)
	LocationAlias locAlias = akQuest.GetAliasByName(asAlias) as LocationAlias
	If locAlias && locAlias.GetLocation()
		Return locAlias.GetLocation().GetName()
	EndIf
	Return ""
EndFunction

string Function Either(string asValue, string asFallback)
	If asValue != ""
		Return asValue
	EndIf
	Return asFallback
EndFunction

; Two texts with a space between, or the one that is not empty.
string Function Join(string asFirst, string asSecond)
	If asFirst == ""
		Return asSecond
	ElseIf asSecond == ""
		Return asFirst
	EndIf
	Return asFirst + " " + asSecond
EndFunction

string Function JoinLines(string[] akLines, int aiCount)
	string out = ""
	int i = 0
	While i < aiCount
		out = Join(out, akLines[i])
		i += 1
	EndWhile
	Return out
EndFunction

; The base record's FormID as its last 6 hex digits, like the Integration Hub's file channel.
string Function BaseId(Actor akNpc)
	string digits = "0123456789ABCDEF"
	int value = akNpc.GetActorBase().GetFormID()
	string out = ""
	int i = 0
	While i < 6
		out = StringUtil.GetNthChar(digits, Math.LogicalAnd(value, 15)) + out
		value = Math.RightShift(value, 4)
		i += 1
	EndWhile
	Return out
EndFunction
