Scriptname MLWF_Main extends Quest
{Mantella Living World - Followers: Mantella actions for Nether's Follower Framework (NFF). NPCs join or leave the
party, wait, follow, stay out of fights or fight freely, and wear clothes the player hands them. They also attack,
keep their distance, change combat style or role, relax, sit, loot, carry torches and gather. Every order goes
through NFF's own commands, so NFF's menu always shows the same state. At conversation start each NPC is told
which of the clothes they wear came from the player, and every party member's facts are brought up to date
(MLWF_Facts: standing orders, the rest of the party, days together, growth, habits seen, a wait or dismissal that ended).}

Actor Property PlayerRef Auto

string Property NFF_PLUGIN = "nwsFollowerFramework.esp" AutoReadOnly
string Property PREFIX = "MantellaConversation_Action_" AutoReadOnly
string Property ADVANCED = "MantellaConversation_Advanced_Action_" AutoReadOnly
; NFF recruits on its own update a moment after the call.
float Property JOIN_TIMEOUT = 10.0 AutoReadOnly

int Property ORDER_JOIN = 0 AutoReadOnly
int Property ORDER_LEAVE = 1 AutoReadOnly
int Property ORDER_WAIT = 2 AutoReadOnly
int Property ORDER_FOLLOW = 3 AutoReadOnly
int Property ORDER_PASSIVE = 4 AutoReadOnly
int Property ORDER_AGGRESSIVE = 5 AutoReadOnly
int Property ORDER_WEAR = 6 AutoReadOnly
int Property ORDER_ATTACK = 7 AutoReadOnly
int Property ORDER_BEHIND = 8 AutoReadOnly
int Property ORDER_DISTANCE = 9 AutoReadOnly
int Property ORDER_STYLE = 10 AutoReadOnly
int Property ORDER_ROLE = 11 AutoReadOnly
int Property ORDER_SIT = 12 AutoReadOnly
int Property ORDER_TORCH = 13 AutoReadOnly

; Enemies are looked for this far around the player; the party is fetched only when all are farther than WARP_DISTANCE.
float Property SCAN_RADIUS = 4096.0 AutoReadOnly
float Property WARP_DISTANCE = 2000.0 AutoReadOnly
; Gather only moves following members within this distance; followers parked farther away stay put.
float Property GATHER_RADIUS = 8192.0 AutoReadOnly

bool busy = false
float busyAt = 0.0  ; real time the lock was taken
; Testing: the last line sent to Mantella.
string lastEvent = ""
; The NPC whose inventory is open for "wear this", and the armor she had before.
Actor wearActor = None
Form[] wearForms
int[] wearCounts

Event OnInit()
	Register()
EndEvent

; Raised when Register() gains an event: a talk start re-registers only on a save made before that, not every talk.
int Property REGISTER_VERSION = 2 AutoReadOnly
int registeredVersion = 0

Function Register()
	registeredVersion = REGISTER_VERSION
	; FollowerOrder and PartyOrder carry the order inside (OnOrderAdvanced, OnPartyOrderAdvanced pass it on to the
	; handlers below). The separate order actions of the previous version stay registered for one version, so a talk
	; running across the update still works.
	RegisterForModEvent(ADVANCED + "mantella_mlw_order", "OnOrderAdvanced")
	RegisterForModEvent(PREFIX + "mantella_mlw_order", "OnOrderLegacy")
	RegisterForModEvent(ADVANCED + "mantella_mlw_party_order", "OnPartyOrderAdvanced")
	RegisterForModEvent(PREFIX + "mantella_mlw_party_order", "OnPartyOrderLegacy")
	RegisterForModEvent(ADVANCED + "mantella_mlw_join", "OnJoinAdvanced")
	RegisterForModEvent(PREFIX + "mantella_mlw_join", "OnJoinLegacy")
	RegisterForModEvent(ADVANCED + "mantella_mlw_leave", "OnLeaveAdvanced")
	RegisterForModEvent(PREFIX + "mantella_mlw_leave", "OnLeaveLegacy")
	RegisterForModEvent(ADVANCED + "mantella_mlw_wait", "OnWaitAdvanced")
	RegisterForModEvent(PREFIX + "mantella_mlw_wait", "OnWaitLegacy")
	RegisterForModEvent(ADVANCED + "mantella_mlw_follow", "OnFollowAdvanced")
	RegisterForModEvent(PREFIX + "mantella_mlw_follow", "OnFollowLegacy")
	RegisterForModEvent(ADVANCED + "mantella_mlw_passive", "OnPassiveAdvanced")
	RegisterForModEvent(PREFIX + "mantella_mlw_passive", "OnPassiveLegacy")
	RegisterForModEvent(ADVANCED + "mantella_mlw_aggressive", "OnAggressiveAdvanced")
	RegisterForModEvent(PREFIX + "mantella_mlw_aggressive", "OnAggressiveLegacy")
	RegisterForModEvent(ADVANCED + "mantella_mlw_wear", "OnWearAdvanced")
	RegisterForModEvent(PREFIX + "mantella_mlw_wear", "OnWearLegacy")
	RegisterForModEvent(ADVANCED + "mantella_mlw_wait_all", "OnWaitAllAdvanced")
	RegisterForModEvent(PREFIX + "mantella_mlw_wait_all", "OnWaitAllLegacy")
	RegisterForModEvent(ADVANCED + "mantella_mlw_follow_all", "OnFollowAllAdvanced")
	RegisterForModEvent(PREFIX + "mantella_mlw_follow_all", "OnFollowAllLegacy")
	RegisterForModEvent(ADVANCED + "mantella_mlw_attack_target", "OnAttackAdvanced")
	RegisterForModEvent(PREFIX + "mantella_mlw_attack_target", "OnAttackLegacy")
	RegisterForModEvent(ADVANCED + "mantella_mlw_stay_behind", "OnBehindAdvanced")
	RegisterForModEvent(PREFIX + "mantella_mlw_stay_behind", "OnBehindLegacy")
	RegisterForModEvent(ADVANCED + "mantella_mlw_follow_distance", "OnDistanceAdvanced")
	RegisterForModEvent(ADVANCED + "mantella_mlw_combat_style", "OnStyleAdvanced")
	RegisterForModEvent(ADVANCED + "mantella_mlw_role", "OnRoleAdvanced")
	RegisterForModEvent(ADVANCED + "mantella_mlw_sit_there", "OnSitAdvanced")
	RegisterForModEvent(PREFIX + "mantella_mlw_sit_there", "OnSitLegacy")
	RegisterForModEvent(ADVANCED + "mantella_mlw_torch", "OnTorchAdvanced")
	RegisterForModEvent(ADVANCED + "mantella_mlw_relax_here", "OnRelaxAdvanced")
	RegisterForModEvent(PREFIX + "mantella_mlw_relax_here", "OnRelaxLegacy")
	RegisterForModEvent(ADVANCED + "mantella_mlw_loot", "OnLootAdvanced")
	RegisterForModEvent(ADVANCED + "mantella_mlw_gather_party", "OnGatherAdvanced")
	RegisterForModEvent(PREFIX + "mantella_mlw_gather_party", "OnGatherLegacy")
	RegisterForModEvent("MantellaConversation_NPC_Added", "OnNpcAdded")
	RegisterForModEvent("MantellaConversation_Started", "OnConversationStarted")
	RegisterForModEvent("MLW_ReportRequest", "OnReportRequest")
EndFunction

; The hub's troubleshooting report asks every module for its state: every party member.
Event OnReportRequest()
	MLW_Hub hub = Hub()
	nwsFollowerControllerScript nff = Controller()
	If !hub
		Return
	ElseIf !nff
		hub.ReportAdd("followers", "Nether's Follower Framework not found")
		Return
	EndIf
	Actor[] members = PartyMembers(nff)
	int shown = 0
	While shown < members.Length && members[shown]
		hub.ReportAdd("followers", members[shown].GetDisplayName() + ": " + TestState(members[shown]))
		shown += 1
	EndWhile
	If shown == 0
		hub.ReportAdd("followers", "no party members")
	EndIf
EndEvent

Event OnConversationStarted()
	TimingRow("OnConversationStarted_start")
	If registeredVersion != REGISTER_VERSION
		Register()
	EndIf
	LookAtParty()
	TimingRow("OnConversationStarted_end")
EndEvent

; Once per talk: who joined, left, waits or follows again since the last look (NFF's own menu included), and every
; member's facts (MLWF_Facts). A note for someone in this talk is told now; the rest wait for their own next talk.
Function LookAtParty()
	nwsFollowerControllerScript nff = Controller()
	If !nff
		Return
	EndIf
	Actor[] members = PartyMembers(nff)
	string partyOrders = MLWF_Facts.PartyOrders(nff)
	; leavers first: their file loses the party lines
	Actor[] leavers = MLWF_Facts.NoticeLeavers(members)
	int i = 0
	While i < leavers.Length && leavers[i]
		MLWF_Facts.Write(nff, leavers[i], NpcPath(leavers[i]), members, false, partyOrders)
		i += 1
	EndWhile
	MantellaConversation talk = Talk()
	int[] stats = MLWF_Facts.ReadStats()
	i = 0
	While i < members.Length && members[i]
		If !members[i].IsDead()
			MLWF_Facts.Track(members[i])
			MLWF_Facts.CountHabits(members[i], stats)
			MLWF_Facts.Write(nff, members[i], NpcPath(members[i]), members, true, partyOrders)
			If InTalk(talk, members[i])
				TellNote(members[i])
			EndIf
		EndIf
		i += 1
	EndWhile
	; from now on a new member's join day is known (members found at this first look joined on some earlier day)
	StorageUtil.SetIntValue(None, "MLWF_Looked", 1)
EndFunction

; One follower's facts now (after an order, or as they join a talk), and a note waiting for them told to this talk.
Function FactsFor(nwsFollowerControllerScript akNff, Actor akActor)
	MLWF_Facts.Write(akNff, akActor, NpcPath(akActor), PartyMembers(akNff), InParty(akNff, akActor), MLWF_Facts.PartyOrders(akNff))
	TellNote(akActor)
EndFunction

Function TellNote(Actor akActor)
	string note = MLWF_Facts.TakeNote(akActor)
	If note != ""
		Tell("", note)
	EndIf
EndFunction

; What an order changes in the follower's facts: the wait or the stay in the party is stamped with the real day, then
; the facts are written (a standing order may have changed). Attacks and clothes change neither.
Function AfterOrder(nwsFollowerControllerScript akNff, int aiOrder, Actor akActor)
	If aiOrder == ORDER_ATTACK || aiOrder == ORDER_WEAR
		Return
	ElseIf aiOrder == ORDER_LEAVE
		MLWF_Facts.Left(akActor, true)
	ElseIf aiOrder == ORDER_WAIT
		MLWF_Facts.Waits(akActor, true)
	ElseIf (aiOrder == ORDER_JOIN || aiOrder == ORDER_FOLLOW || aiOrder == ORDER_BEHIND) && InParty(akNff, akActor)
		MLWF_Facts.Joined(akActor)
		MLWF_Facts.PickedUp(akActor)
	EndIf
	FactsFor(akNff, akActor)
EndFunction

; ---------------------------------------------------------------------------
; Mantella actions. Advanced events name the NPCs in "source"; legacy events (the LLM left out the arguments)
; carry only the speaker.
; ---------------------------------------------------------------------------

; FollowerOrder(source, order, target): the order -> the handler of the separate action it replaced.
Event OnOrderAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	string order = SKSE_HTTP.getString(aiArguments, "order", "")
	If order == "follow"
		OnFollowAdvanced(akSpeaker, akConversation, aiArguments)
	ElseIf order == "wait"
		OnWaitAdvanced(akSpeaker, akConversation, aiArguments)
	ElseIf order == "stay_behind"
		OnBehindAdvanced(akSpeaker, akConversation, aiArguments)
	ElseIf order == "sit"
		OnSitAdvanced(akSpeaker, akConversation, aiArguments)
	ElseIf order == "leave"
		OnLeaveAdvanced(akSpeaker, akConversation, aiArguments)
	ElseIf order == "wear"
		OnWearAdvanced(akSpeaker, akConversation, aiArguments)
	ElseIf order == "fight"
		OnAggressiveAdvanced(akSpeaker, akConversation, aiArguments)
	ElseIf order == "passive"
		OnPassiveAdvanced(akSpeaker, akConversation, aiArguments)
	ElseIf order == "attack"
		OnAttackAdvanced(akSpeaker, akConversation, aiArguments)
	ElseIf StringUtil.Find(order, "distance_") == 0
		Orders(ORDER_DISTANCE, ResolveSources(akSpeaker, akConversation, aiArguments), StringUtil.Substring(order, 9))
	ElseIf StringUtil.Find(order, "style_") == 0
		Orders(ORDER_STYLE, ResolveSources(akSpeaker, akConversation, aiArguments), StringUtil.Substring(order, 6))
	ElseIf StringUtil.Find(order, "role_") == 0
		Orders(ORDER_ROLE, ResolveSources(akSpeaker, akConversation, aiArguments), StringUtil.Substring(order, 5))
	ElseIf StringUtil.Find(order, "torch_") == 0
		Orders(ORDER_TORCH, ResolveSources(akSpeaker, akConversation, aiArguments), StringUtil.Substring(order, 6))
	Else
		Tell("", "Nothing happened: the game was not told which order (" + order + ").")
	EndIf
EndEvent
; Without arguments (Mantella's Advanced Actions off) there is no order to give.
Event OnOrderLegacy(Form akSpeaker)
	Tell("", "Nothing happened: the game was not told which order (Mantella's Advanced Actions are off).")
EndEvent

; PartyOrder(order): the party-wide orders, only from a party member (as each separate one was).
Event OnPartyOrderAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	string order = SKSE_HTTP.getString(aiArguments, "order", "")
	If order == "follow"
		OnFollowAllAdvanced(akSpeaker, akConversation, aiArguments)
	ElseIf order == "wait"
		OnWaitAllAdvanced(akSpeaker, akConversation, aiArguments)
	ElseIf order == "gather"
		OnGatherAdvanced(akSpeaker, akConversation, aiArguments)
	ElseIf order == "relax"
		OnRelaxAdvanced(akSpeaker, akConversation, aiArguments)
	ElseIf order == "loot_on" || order == "loot_off"
		If SpeakerInParty(akSpeaker)
			Loot(order == "loot_on")
		EndIf
	Else
		Tell("", "Nothing happened: the game was not told which party order (" + order + ").")
	EndIf
EndEvent
Event OnPartyOrderLegacy(Form akSpeaker)
	Tell("", "Nothing happened: the game was not told which party order (Mantella's Advanced Actions are off).")
EndEvent

Event OnJoinAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	Orders(ORDER_JOIN, ResolveSources(akSpeaker, akConversation, aiArguments, false))
EndEvent
Event OnJoinLegacy(Form akSpeaker)
	Order(ORDER_JOIN, akSpeaker as Actor)
EndEvent
Event OnLeaveAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	Orders(ORDER_LEAVE, ResolveSources(akSpeaker, akConversation, aiArguments))
EndEvent
Event OnLeaveLegacy(Form akSpeaker)
	Order(ORDER_LEAVE, akSpeaker as Actor)
EndEvent
Event OnWaitAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	Orders(ORDER_WAIT, ResolveSources(akSpeaker, akConversation, aiArguments))
EndEvent
Event OnWaitLegacy(Form akSpeaker)
	Order(ORDER_WAIT, akSpeaker as Actor)
EndEvent
Event OnFollowAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	Orders(ORDER_FOLLOW, ResolveSources(akSpeaker, akConversation, aiArguments))
EndEvent
Event OnFollowLegacy(Form akSpeaker)
	Order(ORDER_FOLLOW, akSpeaker as Actor)
EndEvent
Event OnPassiveAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	Orders(ORDER_PASSIVE, ResolveSources(akSpeaker, akConversation, aiArguments))
EndEvent
Event OnPassiveLegacy(Form akSpeaker)
	Order(ORDER_PASSIVE, akSpeaker as Actor)
EndEvent
Event OnAggressiveAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	Orders(ORDER_AGGRESSIVE, ResolveSources(akSpeaker, akConversation, aiArguments))
EndEvent
Event OnAggressiveLegacy(Form akSpeaker)
	Order(ORDER_AGGRESSIVE, akSpeaker as Actor)
EndEvent
; Clothes go to one NPC at a time: the first one named.
Event OnWearAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	Order(ORDER_WEAR, ResolveSources(akSpeaker, akConversation, aiArguments)[0])
EndEvent
Event OnWearLegacy(Form akSpeaker)
	Order(ORDER_WEAR, akSpeaker as Actor)
EndEvent

; Mod events only reach handlers whose parameters match what Mantella sends, hence a pair per action.
; Party-wide orders come only from a party member: an unhired NPC cannot move the party.
Event OnWaitAllAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	If SpeakerInParty(akSpeaker)
		PartyOrder(true)
	EndIf
EndEvent
Event OnWaitAllLegacy(Form akSpeaker)
	If SpeakerInParty(akSpeaker)
		PartyOrder(true)
	EndIf
EndEvent
Event OnFollowAllAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	If SpeakerInParty(akSpeaker)
		PartyOrder(false)
	EndIf
EndEvent
Event OnFollowAllLegacy(Form akSpeaker)
	If SpeakerInParty(akSpeaker)
		PartyOrder(false)
	EndIf
EndEvent

; Actions with a choice ("distance", "style", "role", "state") have no legacy handler: without the argument there
; is nothing to do.
; The target is looked for once for the whole group (one scan), then each follower attacks it.
Event OnAttackAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	Actor[] sources = ResolveSources(akSpeaker, akConversation, aiArguments)
	string targetName = SKSE_HTTP.getString(aiArguments, "target", "")
	nwsFollowerControllerScript nff = Controller()
	If !nff
		Orders(ORDER_ATTACK, sources, targetName)
		Return
	EndIf
	Actor[] members = PartyMembers(nff)
	bool scanned = false
	Actor target = None
	int i = 0
	While i < sources.Length
		Actor source = sources[i]
		If source && source != PlayerRef && !source.IsDead()
			If members.Find(source) < 0
				Order(ORDER_ATTACK, source, targetName)  ; tells the talk why someone outside the party does not attack
			Else
				If !scanned
					target = FindTarget(nff, source, targetName, members)
					scanned = true
				EndIf
				MLW_Hub hub = Hub()
				If hub
					hub.Log("followers", "attack " + targetName + " for " + source.GetDisplayName())
				EndIf
				AttackFound(nff, source, target, members)
			EndIf
		EndIf
		i += 1
	EndWhile
EndEvent
Event OnAttackLegacy(Form akSpeaker)
	Order(ORDER_ATTACK, akSpeaker as Actor)
EndEvent
; NFF's "behind me" puts the follower on one spot right behind the player, so it is for one follower. A group would
; all land on that spot (inside a wall or over a drop): they close ranks at near follow distance instead.
Event OnBehindAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	Actor[] sources = ResolveSources(akSpeaker, akConversation, aiArguments)
	If CountActors(sources) <= 1
		Orders(ORDER_BEHIND, sources)
		Return
	EndIf
	nwsFollowerControllerScript nff = Controller()
	int i = 0
	While i < sources.Length
		Actor source = sources[i]
		If nff && source && source != PlayerRef && !source.IsDead() && InParty(nff, source) && source.GetActorValue("WaitingForPlayer") > 0
			nff.FollowerFollowMe(source, 0)
			MLWF_Facts.PickedUp(source)
		EndIf
		i += 1
	EndWhile
	Orders(ORDER_DISTANCE, sources, "near")
EndEvent
Event OnBehindLegacy(Form akSpeaker)
	Order(ORDER_BEHIND, akSpeaker as Actor)
EndEvent
Event OnDistanceAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	Orders(ORDER_DISTANCE, ResolveSources(akSpeaker, akConversation, aiArguments), SKSE_HTTP.getString(aiArguments, "distance", ""))
EndEvent
Event OnStyleAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	Orders(ORDER_STYLE, ResolveSources(akSpeaker, akConversation, aiArguments), SKSE_HTTP.getString(aiArguments, "style", ""))
EndEvent
Event OnRoleAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	Orders(ORDER_ROLE, ResolveSources(akSpeaker, akConversation, aiArguments), SKSE_HTTP.getString(aiArguments, "role", ""))
EndEvent
; One seat, one NPC: the first one named.
Event OnSitAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	Order(ORDER_SIT, ResolveSources(akSpeaker, akConversation, aiArguments)[0])
EndEvent
Event OnSitLegacy(Form akSpeaker)
	Order(ORDER_SIT, akSpeaker as Actor)
EndEvent
Event OnTorchAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	Orders(ORDER_TORCH, ResolveSources(akSpeaker, akConversation, aiArguments), SKSE_HTTP.getString(aiArguments, "state", ""))
EndEvent
; Relaxing, looting and gathering are party-wide in NFF, so they too need a party member as the speaker.
Event OnRelaxAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	If SpeakerInParty(akSpeaker)
		Relax()
	EndIf
EndEvent
Event OnRelaxLegacy(Form akSpeaker)
	If SpeakerInParty(akSpeaker)
		Relax()
	EndIf
EndEvent
Event OnLootAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	string choice = SKSE_HTTP.getString(aiArguments, "state", "")
	If (choice == "on" || choice == "off") && SpeakerInParty(akSpeaker)
		Loot(choice == "on")
	EndIf
EndEvent
Event OnGatherAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	If SpeakerInParty(akSpeaker)
		Gather()
	EndIf
EndEvent
Event OnGatherLegacy(Form akSpeaker)
	If SpeakerInParty(akSpeaker)
		Gather()
	EndIf
EndEvent

; True when the speaker is in NFF's party. Otherwise the NPCs are told why the party-wide order was not given: these
; orders only move NFF's party, so a teammate under another framework (Serana, Inigo) cannot give them either.
; Without NFF the order functions do nothing anyway.
bool Function SpeakerInParty(Form akSpeaker)
	Actor speaker = akSpeaker as Actor
	nwsFollowerControllerScript nff = Controller()
	If !nff
		Return true
	ElseIf speaker && speaker != PlayerRef && InParty(nff, speaker)
		Return true
	EndIf
	string name = "Someone"
	If speaker
		name = speaker.GetDisplayName()
	EndIf
	If speaker && speaker.IsPlayerTeammate()
		Tell("", OwnArrangementLine(name))
	Else
		Tell(name + " is not in your party.", name + " is not one of the player's followers, so the party does not take orders from them.")
	EndIf
	Return false
EndFunction

string Function OwnArrangementLine(string asName)
	Return asName + " travels with the player under their own arrangement; these party orders do not reach them."
EndFunction

Function PartyOrder(bool abWait)
	nwsFollowerControllerScript nff = Controller()
	If !nff
		Tell("", "Nothing happened: the party order could not be given (no follower framework).")
		Return
	EndIf
	MLW_Hub hub = Hub()
	If hub
		hub.Log("followers", "party order, wait=" + abWait)
	EndIf
	; NFF task 14: wait (1) or follow (0) for party members within 2048 units only. WaitAll/FollowAll would reach
	; every member, so followers parked at home would set off across Skyrim.
	nff.DoTaskAll(14, abWait as int)
	If abWait
		Tell("The followers near you wait here.", "The followers near the player wait here.")
	ElseIf nff.varScript && nff.varScript.nwsAllowSandbox && nff.varScript.nwsAllowSandbox.GetValue() >= 1.0
		; "relax" turned NFF's relax mode on; following again turns it off.
		nff.ToggleSandbox()
		Tell("The followers near you follow you and stop relaxing.", "The followers near the player follow them and no longer relax when the player stays put.")
	Else
		Tell("The followers near you follow you.", "The followers near the player follow them.")
	EndIf
	AfterPartyOrder(nff, abWait)
EndFunction

; After a party-wide wait or follow: NFF has set every member it reached by now (DoTaskAll does not wait for its update),
; so the members who wait, or follow again, get today as the day. Who is in this talk also gets their facts and note now.
Function AfterPartyOrder(nwsFollowerControllerScript akNff, bool abWait)
	Actor[] members = PartyMembers(akNff)
	MantellaConversation talk = Talk()
	int i = 0
	While i < members.Length && members[i]
		Actor member = members[i]
		If !member.IsDead()
			bool waiting = member.GetActorValue("WaitingForPlayer") > 0
			If abWait && waiting
				MLWF_Facts.Waits(member, true)
			ElseIf !abWait && !waiting
				MLWF_Facts.PickedUp(member)
			EndIf
			If InTalk(talk, member)
				FactsFor(akNff, member)
			EndIf
		EndIf
		i += 1
	EndWhile
EndFunction

; Turns the "source" names into actors. Falls back to the speaker only when no name was given (the same fallback
; Mantella uses for its own actions). A name Mantella does not know exactly ("Mjoll" for "Mjoll the Lioness",
; "Lydia" for "Lydia 2") is matched against the start of the names of the people in the talk; "everyone" or "all"
; means every party member in the talk (everyone in the talk for a join, abPartyOnly false). A name that matches
; nobody is not replaced by the speaker: the talk is told no order was given.
Actor[] Function ResolveSources(Form akSpeaker, Form akConversation, int aiArguments, bool abPartyOnly = true)
	Actor[] result = new Actor[10]
	int found = 0
	MantellaConversation conversation = akConversation as MantellaConversation
	string[] names = SKSE_HTTP.getStringArray(aiArguments, "source")
	If names.Length == 0 || !conversation
		result[0] = akSpeaker as Actor
		Return result
	EndIf
	string missing = ""
	int i = 0
	While conversation && i < names.Length && found < result.Length
		string wanted = names[i]
		If wanted == "everyone" || wanted == "everybody" || wanted == "all" || wanted == "all of you" || wanted == "party" || wanted == "the party"
			found = AddEveryone(conversation, result, found, abPartyOnly)
		Else
			Actor npc = conversation.GetActorByName(wanted)
			If !npc
				npc = PrefixMatch(conversation, wanted)
			EndIf
			If npc && result.Find(npc) < 0
				result[found] = npc
				found += 1
			ElseIf !npc
				If missing != ""
					missing += ", "
				EndIf
				missing += wanted
			EndIf
		EndIf
		i += 1
	EndWhile
	If missing != ""
		If found == 0
			Tell("", "Nobody here is called " + missing + "; no order was given.")
		Else
			Tell("", "Nobody here is called " + missing + "; that part of the order was not given.")
		EndIf
	ElseIf found == 0
		Tell("", "Nobody in the conversation is in the player's party; no order was given.")
	EndIf
	Return result
EndFunction

; The one person in the talk whose name starts with asName as a whole word; None when nobody or more than one does.
Actor Function PrefixMatch(MantellaConversation akConversation, string asName)
	int nameLength = StringUtil.GetLength(asName)
	If nameLength == 0
		Return None
	EndIf
	Actor match = None
	int i = 0
	int count = akConversation.CountActorsInConversation()
	While i < count
		Actor member = akConversation.GetActorInConversationByIndex(i)
		If member && member != PlayerRef
			string memberName = member.GetDisplayName()
			If StringUtil.Find(memberName, asName) == 0 && (StringUtil.GetLength(memberName) == nameLength || StringUtil.Substring(memberName, nameLength, 1) == " ")
				If match && match != member
					Return None
				EndIf
				match = member
			EndIf
		EndIf
		i += 1
	EndWhile
	Return match
EndFunction

; Adds every NPC in the talk (only NFF party members when abPartyOnly) to akResult; returns the new count.
int Function AddEveryone(MantellaConversation akConversation, Actor[] akResult, int aiFound, bool abPartyOnly)
	nwsFollowerControllerScript nff = Controller()
	int i = 0
	int count = akConversation.CountActorsInConversation()
	While i < count && aiFound < akResult.Length
		Actor member = akConversation.GetActorInConversationByIndex(i)
		If member && member != PlayerRef && akResult.Find(member) < 0 && (!abPartyOnly || !nff || InParty(nff, member))
			akResult[aiFound] = member
			aiFound += 1
		EndIf
		i += 1
	EndWhile
	Return aiFound
EndFunction

; How many entries of akActors are filled.
int Function CountActors(Actor[] akActors)
	int count = 0
	int i = 0
	While i < akActors.Length
		If akActors[i]
			count += 1
		EndIf
		i += 1
	EndWhile
	Return count
EndFunction

Function Orders(int aiOrder, Actor[] akActors, string asOption = "")
	int i = 0
	While i < akActors.Length
		If akActors[i]
			Order(aiOrder, akActors[i], asOption)
		EndIf
		i += 1
	EndWhile
EndFunction

; ---------------------------------------------------------------------------
; Orders
; ---------------------------------------------------------------------------

; asOption: the action's choice (distance, style, role, torch on/off) or, for an attack, the target's name.
Function Order(int aiOrder, Actor akActor, string asOption = "")
	If !akActor || akActor == PlayerRef || akActor.IsDead()
		Return
	EndIf
	nwsFollowerControllerScript nff = Controller()
	If !nff
		Tell("Living World Followers: Nether's Follower Framework is not installed.", "Nothing happened: the order could not be given (no follower framework).")
		Return
	EndIf
	string name = akActor.GetDisplayName()
	MLW_Hub hub = Hub()
	If hub
		hub.Log("followers", OrderName(aiOrder) + " " + asOption + " for " + name)
	EndIf
	; a leave empties the slot, so membership is taken before the order
	bool wasMember = InParty(nff, akActor)
	OrderGiven(nff, aiOrder, akActor, asOption)
	If wasMember || (aiOrder == ORDER_JOIN && InParty(nff, akActor))
		AfterOrder(nff, aiOrder, akActor)
	EndIf
EndFunction

Function OrderGiven(nwsFollowerControllerScript nff, int aiOrder, Actor akActor, string asOption)
	string name = akActor.GetDisplayName()
	If aiOrder == ORDER_JOIN
		string refusal = JoinRefusal(nff, akActor)
		If refusal != ""
			Tell(name + " cannot join your party.", refusal)
			Return
		EndIf
		; A full party is refused at once: NFF would ignore the recruit and Join would wait out its timeout.
		If !InParty(nff, akActor) && PartyFull(nff)
			Tell(name + " cannot join: the party is full.", name + " cannot join: the player's party is full.")
			Return
		EndIf
		Lock()
		Join(nff, akActor)
		Unlock()
		WriteNffField(nff, akActor)
		RefreshLivingWorldNpc(akActor)
	ElseIf !InParty(nff, akActor)
		If akActor.IsPlayerTeammate()
			Tell("", OwnArrangementLine(name))
		Else
			Tell(name + " is not in your party.", name + " is not one of the player's followers.")
		EndIf
	ElseIf aiOrder == ORDER_LEAVE
		nff.RemoveFollower(akActor, 0, 0)
		WriteNffField(nff, akActor)
		RefreshLivingWorldNpc(akActor)
		Tell(name + " leaves your party.", name + " has left the player's party.")
	ElseIf aiOrder == ORDER_WAIT
		nff.FollowerWaitHere(akActor, 0, 0)
		Tell(name + " waits here.", name + " waits here until asked to follow.")
	ElseIf aiOrder == ORDER_FOLLOW
		nff.FollowerFollowMe(akActor, 0)
		Tell(name + " follows you.", name + " follows the player.")
	ElseIf aiOrder == ORDER_PASSIVE || aiOrder == ORDER_AGGRESSIVE
		Behave(nff, akActor, aiOrder == ORDER_PASSIVE)
	ElseIf aiOrder == ORDER_WEAR
		OpenForClothes(akActor)
	ElseIf aiOrder == ORDER_ATTACK
		Attack(nff, akActor, asOption)
	ElseIf aiOrder == ORDER_BEHIND
		If akActor.GetActorValue("WaitingForPlayer") > 0
			nff.FollowerFollowMe(akActor, 0)
		EndIf
		nff.BehindMe(akActor)
		Tell(name + " stays behind you.", name + " stays right behind the player.")
	ElseIf aiOrder == ORDER_DISTANCE
		FollowDistance(nff, akActor, asOption)
	ElseIf aiOrder == ORDER_STYLE
		CombatStyle(nff, akActor, asOption)
	ElseIf aiOrder == ORDER_ROLE
		Role(nff, akActor, asOption)
	ElseIf aiOrder == ORDER_SIT
		Sit(nff, akActor)
	ElseIf aiOrder == ORDER_TORCH
		Torch(nff, akActor, asOption)
	EndIf
EndFunction

bool Function PartyFull(nwsFollowerControllerScript akNff)
	nwsFollowerVariableScript vars = akNff.varScript
	Return vars && vars.nwsFollowerCount && vars.nwsFollowerMaxCount && vars.nwsFollowerCount.GetValue() >= vars.nwsFollowerMaxCount.GetValue()
EndFunction

; Writes "nff" (1 = in NFF's party) into the NPC's Living World file (npc/<base id>.json, the Integration Hub's
; file). The party actions are gated on it, so a teammate under another framework is not offered orders that only
; move NFF's party.
Function WriteNffField(nwsFollowerControllerScript akNff, Actor akActor)
	string path = NpcPath(akActor)
	int value = (akNff && InParty(akNff, akActor)) as int
	If JsonUtil.GetIntValue(path, "nff", -1) == value
		Return  ; unchanged: no write
	EndIf
	JsonUtil.SetIntValue(path, "nff", value)
	JsonUtil.Save(path)
EndFunction

; The NPC's Living World file (the Integration Hub's, shared by the modules).
string Function NpcPath(Actor akActor)
	Return "MantellaLivingWorld/npc/" + BaseId(akActor) + ".json"
EndFunction

; The base record's FormID as its last 6 hex digits, the Integration Hub's npc file name.
string Function BaseId(Actor akActor)
	Return StringUtil.Substring(MLWF_Facts.FullBaseId(akActor), 2)
EndFunction

; After a join or leave mid-talk: the Integration Hub rewrites this NPC's file, so follower actions appear or go.
Function RefreshLivingWorldNpc(Actor akActor)
	int handle = ModEvent.Create("MLW_RefreshNpc")
	If handle
		ModEvent.PushForm(handle, akActor)
		ModEvent.Send(handle)
	EndIf
EndFunction

; Why this NPC may not join, as the line Mantella is told; "" when she may. NFF itself only refuses the dead
; (RecruitFollower), so the checks are ours: children, guards, the Jarl, the steward and the player's house steward keep their place, and someone
; who already travels with the player under another framework is left to it. A party member (rejoin) and Mantella's
; own follower (moved over to NFF by Join) pass.
string Function JoinRefusal(nwsFollowerControllerScript akNff, Actor akActor)
	string name = akActor.GetDisplayName()
	If InParty(akNff, akActor)
		Return ""
	ElseIf IsMinor(akActor)
		Return name + " is a child and cannot join the player's party."
	ElseIf akActor.IsGuard()
		Return name + " is a guard on duty and cannot leave their post to join the player's party."
	EndIf
	Faction jarl = Game.GetFormFromFile(0x050920, "Skyrim.esm") as Faction  ; JobJarlFaction
	Faction steward = Game.GetFormFromFile(0x050922, "Skyrim.esm") as Faction  ; JobStewardFaction
	If jarl && akActor.IsInFaction(jarl)
		Return name + " rules the hold and cannot leave to join the player's party."
	ElseIf steward && akActor.IsInFaction(steward)
		Return name + " is the hold's steward and cannot leave their duties to join the player's party."
	EndIf
	Faction houseSteward = Game.GetFormFromFile(0x00308E, "HearthFires.esm") as Faction  ; BYOHHouseStewardFaction
	If houseSteward && akActor.IsInFaction(houseSteward)
		Return name + " runs " + PlayerRef.GetDisplayName() + "'s house and stays there."
	ElseIf akActor.IsPlayerTeammate() && !IsMantellaFollower(akActor)
		Return name + " already travels with the player under another arrangement and does not need to join the party."
	EndIf
	Return ""
EndFunction

; Some mods clear the child flag, so the race is checked too (as the Integration Hub does).
bool Function IsMinor(Actor akActor)
	If akActor.IsChild()
		Return true
	EndIf
	Race actorRace = akActor.GetRace()
	Return actorRace && StringUtil.Find(MiscUtil.GetRaceEditorID(actorRace), "Child") >= 0
EndFunction

Function Join(nwsFollowerControllerScript akNff, Actor akActor)
	string name = akActor.GetDisplayName()
	If InParty(akNff, akActor)
		If akActor.GetActorValue("WaitingForPlayer") > 0
			akNff.FollowerFollowMe(akActor, 0)
			Tell(name + " follows you again.", name + " is in the player's party and follows them again.")
		Else
			Tell(name + " is already in your party.", name + " is already in the player's party.")
		EndIf
		Return
	EndIf
	ReleaseFromMantella(akActor)
	akNff.RecruitFollower(akActor)
	float waited = 0.0
	While waited < JOIN_TIMEOUT && !InParty(akNff, akActor)
		Utility.Wait(0.5)
		waited += 0.5
	EndWhile
	If !InParty(akNff, akActor)
		Tell(name + " could not join: your party may be full.", name + " could not join the party; it may be full.")
	Else
		Tell(name + " joins your party.", name + " has joined the player's party.")
	EndIf
EndFunction

; Passive: never starts a fight and does not help in one (aggression 0, assistance 0). Fights freely: attacks
; enemies and helps allies (aggression 1, assistance 2). Set through NFF, which keeps the value in its own
; factions; the faction ranks are set too because NFF only writes them the first time.
Function Behave(nwsFollowerControllerScript akNff, Actor akActor, bool abPassive)
	ReferenceAlias slot = akNff.SearchAlias(akActor, 1)
	int aggression = 1
	int assistance = 2
	If abPassive
		aggression = 0
		assistance = 0
	EndIf
	akNff.SetBehavior(slot, 0, aggression)
	akNff.SetBehavior(slot, 1, assistance)
	Faction aggrFac = Game.GetFormFromFile(0x081748, NFF_PLUGIN) as Faction
	Faction assistFac = Game.GetFormFromFile(0x081749, NFF_PLUGIN) as Faction
	If aggrFac
		akActor.SetFactionRank(aggrFac, aggression)
	EndIf
	If assistFac
		akActor.SetFactionRank(assistFac, assistance)
	EndIf
	string name = akActor.GetDisplayName()
	If abPassive
		akActor.StopCombat()
		akActor.StopCombatAlarm()
		Tell(name + " stays out of fights.", name + " now stays out of fights.")
	Else
		Tell(name + " fights freely.", name + " now fights freely and helps the party.")
	EndIf
	akActor.EvaluatePackage()
EndFunction

; Attack: the enemy named in "target", else the enemy the player points at, else the nearest enemy. Someone who is no
; enemy (not hostile to the player and not fighting the party) is refused, and the NPCs are told why.
Function Attack(nwsFollowerControllerScript akNff, Actor akActor, string asTarget)
	Actor[] members = PartyMembers(akNff)
	AttackFound(akNff, akActor, FindTarget(akNff, akActor, asTarget, members), members)
EndFunction

; akMembers: the party, taken once (PartyMembers), so the scan does not ask NFF about every actor nearby.
Function AttackFound(nwsFollowerControllerScript akNff, Actor akActor, Actor target, Actor[] akMembers)
	string name = akActor.GetDisplayName()
	If !target
		Tell(name + " sees no enemy to attack.", name + " sees no enemy to attack.")
		Return
	EndIf
	string targetName = target.GetDisplayName()
	If target.IsDead()  ; the scan takes a moment; someone else may have killed it meanwhile
		Tell(targetName + " is already dead.", targetName + " is already dead; " + name + " has nobody to attack.")
		Return
	EndIf
	If !IsEnemy(target, akMembers)
		Tell(name + " will not attack " + targetName + ".", name + " refuses to attack " + targetName + ", who is not an enemy.")
		Return
	EndIf
	akActor.StartCombat(target)
	Tell(name + " attacks " + targetName + ".", name + " attacks " + targetName + ".")
EndFunction

Actor Function FindTarget(nwsFollowerControllerScript akNff, Actor akActor, string asTarget, Actor[] akMembers)
	Actor named = None
	Actor nearest = None
	float nearestDistance = 0.0
	; MiscUtil.ScanCellNPCs crashes the game in Skyrim VR.
	ObjectReference[] nearby = PO3_SKSEFunctions.FindAllReferencesOfFormType(PlayerRef, 62, SCAN_RADIUS)
	int i = 0
	While i < nearby.Length
		Actor other = nearby[i] as Actor
		If other && other != akActor && other != PlayerRef && !other.IsDead()
			bool enemy = IsEnemy(other, akMembers)
			; String comparison is case-insensitive in Papyrus. A hostile namesake wins over a friendly one.
			If asTarget != "" && other.GetDisplayName() == asTarget && (!named || enemy)
				named = other
			EndIf
			If enemy
				float distance = other.GetDistance(PlayerRef)
				If !nearest || distance < nearestDistance
					nearest = other
					nearestDistance = distance
				EndIf
			EndIf
		EndIf
		i += 1
	EndWhile
	; The reference scan misses persistent NPCs that have moved (PO3 FindAllReferencesOfFormType): look for the named
	; target among the people in Mantella's conversation too.
	If !named && asTarget != ""
		MantellaConversation talk = Talk()
		If talk && talk.IsRunning()
			int j = talk.CountActorsInConversation()
			While j > 0 && !named
				j -= 1
				Actor inTalk = talk.GetActorInConversationByIndex(j)
				If inTalk && inTalk != akActor && inTalk != PlayerRef && !inTalk.IsDead() && inTalk.GetDisplayName() == asTarget
					named = inTalk
				EndIf
			EndWhile
		EndIf
	EndIf
	If named
		Return named
	EndIf
	Actor aimed = Game.GetCurrentCrosshairRef() as Actor
	If aimed && aimed != akActor && aimed != PlayerRef && !aimed.IsDead() && IsEnemy(aimed, akMembers)
		Return aimed
	EndIf
	Return nearest
EndFunction

; akMembers: NFF's party (PartyMembers), taken once by the caller.
bool Function IsEnemy(Actor akActor, Actor[] akMembers)
	If akActor == PlayerRef || akActor.IsDead() || akActor.IsPlayerTeammate() || akMembers.Find(akActor) >= 0
		Return false
	ElseIf akActor.IsHostileToActor(PlayerRef)
		Return true
	EndIf
	Actor fighting = akActor.GetCombatTarget()
	Return fighting && (fighting == PlayerRef || akMembers.Find(fighting) >= 0)
EndFunction

; NFF's follow range: faction rank 1 close, 0 medium, 2 far (NFF menu "Set Follow Range").
Function FollowDistance(nwsFollowerControllerScript akNff, Actor akActor, string asDistance)
	string name = akActor.GetDisplayName()
	int range = -1
	If asDistance == "near"
		range = 1
	ElseIf asDistance == "normal"
		range = 0
	ElseIf asDistance == "far"
		range = 2
	EndIf
	If range < 0
		Tell("", "Nothing happened: the game was not told which follow distance for " + name + ".")
		Return
	ElseIf !akNff.varScript
		Tell(name + "'s follow distance can't be changed right now.", "Nothing happened: " + name + "'s follow distance could not be changed.")
		Return
	ElseIf akActor.IsInFaction(akNff.varScript.nwsFF_DefaultFollow)
		Tell(name + " keeps the default follow package (NFF setting).", name + " keeps the usual follow distance; Nether's Follower Framework is set to the default follow behavior.")
		Return
	EndIf
	akNff.PerformTask(10, akActor, range, akNff.SearchAlias(akActor, 1))
	Tell(name + " follows at " + asDistance + " distance.", name + " now follows the player at " + asDistance + " distance.")
EndFunction

; NFF combat styles (index in its list): 0 Mercenary (melee), 3 Archer (ranged), 6 Wizard (magic). NFF sets them on
; the actor base, so like NFF's own menu this only works for unique NPCs.
Function CombatStyle(nwsFollowerControllerScript akNff, Actor akActor, string asStyle)
	string name = akActor.GetDisplayName()
	int style = -1
	If asStyle == "melee"
		style = 0
	ElseIf asStyle == "ranged"
		style = 3
	ElseIf asStyle == "magic"
		style = 6
	EndIf
	If style < 0
		Tell("", "Nothing happened: the game was not told which fighting style for " + name + ".")
		Return
	ElseIf !akNff.varScript
		Tell(name + "'s combat style can't be changed right now.", "Nothing happened: " + name + "'s fighting style could not be changed.")
		Return
	ElseIf !akActor.GetActorBase().IsUnique()
		Tell(name + " can't change combat style (not a unique NPC).", name + " can't change fighting style.")
		Return
	ElseIf akActor.IsInFaction(akNff.varScript.nwsFF_DefaultCombat)
		Tell(name + " keeps the default combat style (NFF setting).", name + " keeps the usual way of fighting; Nether's Follower Framework is set to the default combat style.")
		Return
	EndIf
	akNff.SetCombatST(akNff.SearchAlias(akActor, 1), akActor, 1, style)
	Tell(name + " now fights " + asStyle + ".", name + " now fights in " + asStyle + " style.")
	If style == 3 && !HasBow(akActor)
		Tell("", name + " has no bow or crossbow to shoot with.")
	EndIf
EndFunction

bool Function HasBow(Actor akActor)
	int i = akActor.GetNumItems()
	While i > 0
		i -= 1
		Weapon item = akActor.GetNthForm(i) as Weapon
		If item && (item.GetWeaponType() == 7 || item.GetWeaponType() == 9)
			Return true
		EndIf
	EndWhile
	Return false
EndFunction

; NFF roles: 0 standard, 1 healer, 2 tank, with the same stamina and magicka limits as NFF's menu.
Function Role(nwsFollowerControllerScript akNff, Actor akActor, string asRole)
	string name = akActor.GetDisplayName()
	int role = -1
	bool able = true
	If asRole == "none"
		role = 0
	ElseIf asRole == "healer"
		role = 1
		able = akActor.GetActorValue("Magicka") >= 80.0 || akActor.GetActorValue("Stamina") >= 50.0
	ElseIf asRole == "tank"
		role = 2
		able = akActor.GetActorValue("Stamina") >= 30.0
	EndIf
	If role < 0
		Tell("", "Nothing happened: the game was not told which role for " + name + ".")
		Return
	ElseIf !able
		Tell(name + " can't be a " + asRole + " yet.", name + " is not strong enough yet to be the party's " + asRole + ".")
		Return
	EndIf
	akNff.SetFollowerRole(akActor, role)
	If role == 0
		Tell(name + " has no special role now.", name + " has no special role in the party now.")
	Else
		Tell(name + " is now the party's " + asRole + ".", name + " is now the party's " + asRole + ".")
	EndIf
EndFunction

; Sit on the seat the player points at. She waits there afterwards, so she doesn't get up to follow at once.
Function Sit(nwsFollowerControllerScript akNff, Actor akActor)
	string name = akActor.GetDisplayName()
	ObjectReference seat = Game.GetCurrentCrosshairRef()
	If !seat || !(seat.GetBaseObject() as Furniture)
		Tell("Look at a seat for " + name + " to sit on.", "There is no seat where the player points for " + name + ".")
		Return
	ElseIf seat.IsFurnitureInUse()
		Tell("That seat is taken.", "The seat the player points at is taken.")
		Return
	EndIf
	akNff.FollowerWaitHere(akActor, 0, 0)
	seat.Activate(akActor)
	Tell(name + " sits down there.", name + " sits down and waits there until asked to follow again.")
EndFunction

; Torch on: NFF gives back the torches it stored; with none stored she takes one from the player. Torch off: NFF
; takes her torches and keeps the count.
Function Torch(nwsFollowerControllerScript akNff, Actor akActor, string asState)
	string name = akActor.GetDisplayName()
	If asState != "on" && asState != "off"
		Tell("", "Nothing happened: the game was not told whether " + name + " should carry a torch.")
		Return
	ElseIf !akNff.varScript
		Tell(name + "'s torch can't be changed right now.", "Nothing happened: " + name + "'s torch could not be changed.")
		Return
	EndIf
	Form torchItem = akNff.varScript.Torch01
	ReferenceAlias slot = akNff.SearchAlias(akActor, 1)
	If asState == "off"
		akNff.TakeTorches(slot)
		Tell(name + " puts the torches away.", name + " puts the torches away.")
		Return
	EndIf
	akNff.GiveTorches(slot)
	If akActor.GetItemCount(torchItem) == 0
		If PlayerRef.GetItemCount(torchItem) == 0
			Tell(name + " has no torch.", name + " has no torch, and the player has none to give.")
			Return
		EndIf
		PlayerRef.RemoveItem(torchItem, 1, true, akActor)
	EndIf
	Tell(name + " carries a torch in the dark.", name + " carries a torch in the dark.")
EndFunction

; Turns on NFF's relax mode: the party relaxes nearby while the player stays put.
Function Relax()
	nwsFollowerControllerScript nff = Controller()
	If !nff || !nff.varScript
		Tell("", "Nothing happened: the party could not be told to relax.")
		Return
	ElseIf nff.varScript.nwsAllowSandbox.GetValue() >= 1.0
		Tell("The party already relaxes when you stay put.", "The party already relaxes nearby whenever the player stays put.")
		Return
	EndIf
	nff.ToggleSandbox()
	Tell("The party relaxes while you stay put.", "The party relaxes nearby while the player stays put.")
EndFunction

Function Loot(bool abOn)
	nwsFollowerControllerScript nff = Controller()
	If !nff
		Tell("", "Nothing happened: the party could not be told about looting.")
		Return
	ElseIf nff.QueryLooting() == abOn
		If abOn
			Tell("", "The party already loots bodies and containers nearby.")
		Else
			Tell("", "The party already leaves bodies and containers alone.")
		EndIf
		Return
	EndIf
	nff.CallLooting(abOn, !abOn, false)
	If abOn
		Tell("The party loots nearby.", "The party loots bodies and containers nearby.")
	Else
		Tell("The party stops looting.", "The party stops looting.")
	EndIf
EndFunction

; The followers near the player follow (NFF task 14: within 2048 units; followers parked far away stay where they
; are). A following member farther than WARP_DISTANCE but within GATHER_RADIUS and out of sight is moved right behind
; the player, so nobody pops into view. NFF's WarpAll is never used: it would pull every member, parked ones too.
; True when both are in the same interior cell, or both outside in the same worldspace.
bool Function SameSpace(ObjectReference akA, ObjectReference akB)
	If akA.IsInInterior() != akB.IsInInterior()
		Return false
	ElseIf akA.IsInInterior()
		Return akA.GetParentCell() == akB.GetParentCell()
	EndIf
	Return akA.GetWorldSpace() == akB.GetWorldSpace()
EndFunction

Function Gather()
	nwsFollowerControllerScript nff = Controller()
	If !nff
		Tell("", "Nothing happened: the party could not be gathered.")
		Return
	EndIf
	Actor[] members = PartyMembers(nff)
	If !members[0]
		Tell("You have no party.", "The player has no party to gather.")
		Return
	EndIf
	nff.DoTaskAll(14, 0)
	float angle = PlayerRef.GetAngleZ()
	int moved = 0
	int i = 0
	While i < members.Length && members[i]
		Actor member = members[i]
		float distance = member.GetDistance(PlayerRef)
		; GetDistance between an interior and the world outside compares raw coordinates, so a member far away in
		; another cell could look close and be warped over (seen live: a follower pulled out of Dragonsreach).
		If SameSpace(member, PlayerRef) && member.GetActorValue("WaitingForPlayer") <= 0 && distance > WARP_DISTANCE && distance <= GATHER_RADIUS && !PlayerRef.HasLOS(member)
			member.MoveTo(PlayerRef, -64.0 * Math.Sin(angle), -64.0 * Math.Cos(angle), 0.0)
			moved += 1
		EndIf
		i += 1
	EndWhile
	If moved > 0
		Tell("The followers near you catch up.", "The followers near the player catch up with them.")
	Else
		Tell("The followers near you gather around you.", "The followers near the player gather around them.")
	EndIf
	AfterPartyOrder(nff, false)
EndFunction

; Every NFF party member (NFF keeps them in the vanilla follower quest's aliases). Reads the same aliases NFF's own
; SearchAlias does (its max follower count, at most 10, plus 2), so a filled one is a member without asking NFF again.
Actor[] Function PartyMembers(nwsFollowerControllerScript akNff)
	Actor[] result = new Actor[12]
	Quest followers = Game.GetFormFromFile(0x0750BA, "Skyrim.esm") as Quest
	int slots = 12
	If akNff && akNff.varScript && akNff.varScript.nwsFollowerMaxCount
		slots = (akNff.varScript.nwsFollowerMaxCount.GetValue() as int) + 2
		If slots > 12
			slots = 12
		EndIf
	EndIf
	int n = 0
	int i = 0
	While followers && i < slots
		ReferenceAlias slot = followers.GetAlias(i) as ReferenceAlias
		If slot
			Actor member = slot.GetActorReference()
			If member
				result[n] = member
				n += 1
			EndIf
		EndIf
		i += 1
	EndWhile
	Return result
EndFunction

; ---------------------------------------------------------------------------
; Default vs given clothes: what an NPC wears is her own choice, except clothes that came from the player.
; ---------------------------------------------------------------------------

Event OnNpcAdded(Form akActor)
	TimingRow("OnNpcAdded_start")
	Actor npc = akActor as Actor
	nwsFollowerControllerScript nff = Controller()
	If npc && npc != PlayerRef
		WriteNffField(nff, npc)
		If nff && !npc.IsDead() && InParty(nff, npc)
			MLWF_Facts.Track(npc)
			FactsFor(nff, npc)
		Else
			; The file is shared by every save: someone not in this party keeps only what this save knows of them.
			MLWF_Facts.Write(nff, npc, NpcPath(npc), None, false, "")
		EndIf
	EndIf
	CheckClothes(npc)
	TimingRow("OnNpcAdded_end")
EndEvent

; Sends "(Mjoll wears Steel Armor, which Player gave her.)" when she wears body, hand, foot or head armor the player
; handed over, and returns that line ("" = all her own).
string Function CheckClothes(Actor akActor)
	If !akActor || akActor == PlayerRef || akActor.IsDead()
		Return ""
	EndIf
	string line = GivenClothesLine(akActor)
	If line != ""
		Tell("", line)
	EndIf
	Return line
EndFunction

; Only NPCs the player could have handed clothes: party members, teammates, NPCs with an NFF outfit and close
; friends (spouse, housecarl). Strangers whose mods dress them from their inventory are left alone.
string Function GivenClothesLine(Actor akActor)
	nwsFollowerControllerScript nff = Controller()
	nwsFollowerSetsScript sets = Sets()
	bool hasNffOutfit = sets && akActor.IsInFaction(sets.nwsFF_storedFac)
	If !(hasNffOutfit || akActor.IsPlayerTeammate() || (nff && InParty(nff, akActor)) || akActor.GetRelationshipRank(PlayerRef) >= 3)
		Return ""
	EndIf
	; Given = the player once handed it to this NPC (MLWF_GiftsAlias). Many follower mods dress their NPC from the
	; inventory with no outfit record at all, so the outfit can't tell what is her own.
	; Head (30), hair or hood (31), body (32), hands (33), feet (37). Weapons and jewelry don't count.
	int[] masks = new int[5]
	masks[0] = 0x00000001
	masks[1] = 0x00000002
	masks[2] = 0x00000004
	masks[3] = 0x00000008
	masks[4] = 0x00000080
	Form[] seen = new Form[5]
	; Pieces of her own outfit record are hers even if the player once carried the same item for her (Lydia's
	; Steel Armor after she was used as a pack mule).
	Outfit own = akActor.GetLeveledActorBase().GetOutfit()
	string names = ""
	int count = 0
	int i = 0
	While i < masks.Length
		Form item = akActor.GetWornForm(masks[i])
		If item && seen.Find(item) < 0
			seen[i] = item
			If StorageUtil.FormListHas(akActor, "MLWF_GivenClothes", item) && !InOutfit(own, item)
				If count > 0
					names += " and "
				EndIf
				names += item.GetName()
				count += 1
			EndIf
		EndIf
		i += 1
	EndWhile
	If count == 0
		Return ""
	EndIf
	string pronoun = "him"
	If akActor.GetLeveledActorBase().GetSex() == 1  ; the leveled base: a templated NPC's sex comes from the template
		pronoun = "her"
	EndIf
	Return "(" + akActor.GetDisplayName() + " wears " + names + ", which " + PlayerRef.GetDisplayName() + " gave " + pronoun + ".)"
EndFunction

bool Function InOutfit(Outfit akOutfit, Form akItem)
	If !akOutfit
		Return false
	EndIf
	int i = akOutfit.GetNumParts()
	While i > 0
		i -= 1
		If akOutfit.GetNthPart(i) == akItem
			Return true
		EndIf
	EndWhile
	Return false
EndFunction


; ---------------------------------------------------------------------------
; Wear this: the player hands over clothes in the trade window; on close she puts on the new pieces and they
; become her NFF outfit for where she is now (adventuring, town or home).
; ---------------------------------------------------------------------------

Function OpenForClothes(Actor akActor)
	If wearActor
		Tell("", "The player is already handing clothes to " + wearActor.GetDisplayName() + ".")
		Return
	EndIf
	wearActor = akActor
	SnapshotArmor(akActor)
	RegisterForMenu("ContainerMenu")
	akActor.OpenInventory(true)
	; If the trade window never opens, the latch would turn the next container the player closes into this trade.
	int tries = 0
	While wearActor == akActor && !UI.IsMenuOpen("ContainerMenu") && tries < 8
		Utility.WaitMenuMode(0.25)
		tries += 1
	EndWhile
	If wearActor == akActor && !UI.IsMenuOpen("ContainerMenu")
		UnregisterForMenu("ContainerMenu")
		wearActor = None
		Tell("", akActor.GetDisplayName() + " could not open the trade window right now.")
	EndIf
EndFunction

Event OnMenuClose(string asMenuName)
	UnregisterForMenu("ContainerMenu")
	Actor npc = wearActor
	If !npc
		Return
	EndIf
	Lock()
	; Changing clothes floods Mantella with equip lines; the hub mutes them for a few seconds.
	MLW_Hub hub = Hub()
	If hub
		hub.Quiet("followers")
	EndIf
	Form[] added = NewArmor(npc)
	If added.Length == 0 || !added[0]
		Tell(npc.GetDisplayName() + " got nothing new to wear.", npc.GetDisplayName() + " was given nothing new to wear.")
	Else
		string names = ""
		int i = 0
		While i < added.Length && added[i]
			npc.EquipItem(added[i], false, true)
			If i > 0
				names += ", "
			EndIf
			names += added[i].GetName()
			i += 1
		EndWhile
		Utility.Wait(1.0)
		; Where the player is decides the outfit: 0 adventuring, 1 town, 2 home (NFF's own location check).
		nwsFollowerSetsScript sets = Sets()
		int situation = 0
		If sets
			; Switch style 1 flips NFF's own toggle on every check, and NFF checks again while storing the outfit.
			nwsFollowerControllerScript nff = Controller()
			If !nff || nff.outfitSwitchStyle != 1
				sets.CheckPlayerLoc()
			EndIf
			situation = sets.lastLocType
			If situation < 0 || situation > 2
				situation = 0
			EndIf
		EndIf
		If SaveOutfit(npc, situation, WornArmor(npc), true)
			Hud(npc.GetDisplayName() + " now wears this as the " + SituationName(situation) + " outfit.")
			Tell("", npc.GetDisplayName() + " put on the clothes the player gave: " + names + ".")
		Else
			Tell("", npc.GetDisplayName() + " put on the clothes, but Nether's Follower Framework could not store them as an outfit.")
		EndIf
	EndIf
	If hub
		hub.Unquiet("followers", 10.0)
	EndIf
	wearActor = None
	Unlock()
EndEvent

; Sized to the NPC's item count (an NPC can carry more than 128 kinds of armor); at least 1, at most 4096.
Function SnapshotArmor(Actor akActor)
	int total = akActor.GetNumItems()
	int size = total
	If size < 1
		size = 1
	ElseIf size > 4096
		size = 4096
	EndIf
	wearForms = Utility.CreateFormArray(size)
	wearCounts = Utility.CreateIntArray(size)
	int n = 0
	int i = 0
	While i < total && n < size
		Form item = akActor.GetNthForm(i)
		If item as Armor
			wearForms[n] = item
			wearCounts[n] = akActor.GetItemCount(item)
			n += 1
		EndIf
		i += 1
	EndWhile
EndFunction

; Armor the NPC has more of than before the trade window opened.
Form[] Function NewArmor(Actor akActor)
	Form[] result = new Form[32]
	int n = 0
	int i = 0
	int total = akActor.GetNumItems()
	While i < total && n < 32
		Form item = akActor.GetNthForm(i)
		If item as Armor
			int before = 0
			int at = wearForms.Find(item)
			If at >= 0
				before = wearCounts[at]
			EndIf
			If akActor.GetItemCount(item) > before
				result[n] = item
				n += 1
			EndIf
		EndIf
		i += 1
	EndWhile
	Return result
EndFunction

; Every armor piece the NPC wears now, once each.
Form[] Function WornArmor(Actor akActor)
	Form[] result = new Form[32]
	int n = 0
	int i = 0
	While i < 32
		Form item = akActor.GetWornForm(Math.LeftShift(1, i))
		If item && result.Find(item) < 0
			result[n] = item
			n += 1
		EndIf
		i += 1
	EndWhile
	Return result
EndFunction

string Function OrderName(int aiOrder)
	string[] orders = new string[14]
	orders[0] = "join"
	orders[1] = "leave"
	orders[2] = "wait"
	orders[3] = "follow"
	orders[4] = "passive"
	orders[5] = "aggressive"
	orders[6] = "wear this"
	orders[7] = "attack"
	orders[8] = "stay behind"
	orders[9] = "follow distance"
	orders[10] = "combat style"
	orders[11] = "role"
	orders[12] = "sit there"
	orders[13] = "torch"
	Return orders[aiOrder]
EndFunction

string Function SituationName(int aiType)
	If aiType == 1
		Return "town"
	ElseIf aiType == 2
		Return "home"
	EndIf
	Return "adventuring"
EndFunction

; Stores akItems as the NPC's NFF outfit for one situation (0 adventuring, 1 town, 2 home), the same way NFF's own
; "Set Outfit" does after the player fills the outfit chest. abTakeFromActor moves the pieces out of her
; inventory (clothes she was given); otherwise new copies are created.
bool Function SaveOutfit(Actor akActor, int aiType, Form[] akItems, bool abTakeFromActor)
	nwsFollowerSetsScript sets = Sets()
	nwsFollowerControllerScript nff = Controller()
	If !sets || !nff || sets.isProcessing
		Return false
	EndIf
	bool isNew = !akActor.IsInFaction(sets.nwsFF_storedFac)
	int slot
	If isNew
		slot = sets.outfitActors.Find(None)
		If slot < 0
			Hud("Nether's Follower Framework has no free outfit slot.")
			Return false
		EndIf
		ReferenceAlias follower = nff.SearchAlias(akActor, 1)
		If !follower
			Return false
		EndIf
		akActor.AddToFaction(sets.nwsFF_storedFac)
		akActor.SetFactionRank(sets.nwsFF_storedFac, slot)
		sets.outfitActors[slot] = akActor
		akActor.AddToFaction(sets.nwsFF_OutTypeFac)
		akActor.SetFactionRank(sets.nwsFF_OutTypeFac, aiType)
		sets.mcmScr.outfitsInUse[slot] = sets.CreateListName(slot, akActor)
		(follower as followeraliasscript).myContainer = sets.nwsFFSatchelList.GetAt(slot) as ObjectReference
		sets.outfitActor = akActor
		sets.StoreOriginalOutfit(slot)
	Else
		slot = akActor.GetFactionRank(sets.nwsFF_storedFac)
	EndIf
	sets.AddOutfitFaction(akActor, aiType)
	ObjectReference chest
	If aiType == 1
		chest = sets.nwsFFTownChestList.GetAt(slot) as ObjectReference
	ElseIf aiType == 2
		chest = sets.nwsFFHomeChestList.GetAt(slot) as ObjectReference
	Else
		chest = sets.nwsFFOutfitChestList.GetAt(slot) as ObjectReference
	EndIf
	; A previous outfit for this situation goes back into her inventory, nothing is lost.
	chest.RemoveAllItems(akActor, false, true)
	int i = 0
	While i < akItems.Length
		If akItems[i]
			If abTakeFromActor && akActor.GetItemCount(akItems[i]) > 0
				akActor.RemoveItem(akItems[i], 1, true, chest)
			Else
				chest.AddItem(akItems[i], 1, true)
			EndIf
		EndIf
		i += 1
	EndWhile
	; NFF's preview mode would move her whole inventory; the stored outfit works without it.
	int oldView = sets.viewMode
	sets.viewMode = 0
	sets.outfitActor = akActor
	sets.createType = aiType
	sets.newOutfit = isNew
	sets.currentSlot = slot
	sets.outfitChest = chest
	sets.CompleteOutfit()
	sets.viewMode = oldView
	Return true
EndFunction

; ---------------------------------------------------------------------------
; Helpers
; ---------------------------------------------------------------------------

MLW_Hub Function Hub()
	Return Game.GetFormFromFile(0x000820, "Mantella Living World - Integration Hub.esp") as MLW_Hub
EndFunction

; Mantella's conversation quest (None without Mantella).
MantellaConversation Function Talk()
	Return Game.GetFormFromFile(0x03D41A, "Mantella.esp") as MantellaConversation
EndFunction

; True when akActor is in the running Mantella talk akTalk.
bool Function InTalk(MantellaConversation akTalk, Actor akActor)
	If !akTalk || !akTalk.IsRunning()
		Return false
	EndIf
	int i = akTalk.CountActorsInConversation()
	While i > 0
		i -= 1
		If akTalk.GetActorInConversationByIndex(i) == akActor
			Return true
		EndIf
	EndWhile
	Return false
EndFunction

nwsFollowerControllerScript Function Controller()
	Return Game.GetFormFromFile(0x00434F, NFF_PLUGIN) as nwsFollowerControllerScript
EndFunction

nwsFollowerSetsScript Function Sets()
	Return Game.GetFormFromFile(0x0487C1, NFF_PLUGIN) as nwsFollowerSetsScript
EndFunction

bool Function InParty(nwsFollowerControllerScript akNff, Actor akActor)
	Return akNff.SearchAlias(akActor, 1) != None
EndFunction

; Mantella's own follower faction (None without Mantella).
Faction Function MantellaFollowingFaction()
	Return Game.GetFormFromFile(0x003806, "Mantella.esp") as Faction
EndFunction

bool Function IsMantellaFollower(Actor akActor)
	Faction following = MantellaFollowingFaction()
	Return following && akActor.IsInFaction(following)
EndFunction

; Takes an NPC out of Mantella's own follower quest, if it put them there, so only NFF manages her.
Function ReleaseFromMantella(Actor akActor)
	If !IsMantellaFollower(akActor)
		Return
	EndIf
	Faction following = MantellaFollowingFaction()
	Quest followerQuest = Game.GetFormFromFile(0x021211, "Mantella.esp") as Quest
	akActor.RemoveFromFaction(following)
	akActor.SetPlayerTeammate(false)
	If followerQuest
		followerQuest.Reset()
		followerQuest.Stop()
		Utility.Wait(0.5)
		followerQuest.Start()
	EndIf
	akActor.EvaluatePackage()
EndFunction

; Shows a notification (if any) and tells the NPCs in the conversation what happened.
Function Tell(string asNotification, string asEvent)
	Hud(asNotification)
	If asEvent != ""
		lastEvent = asEvent
	EndIf
	int handle = ModEvent.Create("MantellaAddEvent")
	If handle
		ModEvent.PushString(handle, asEvent)
		ModEvent.Send(handle)
	EndIf
EndFunction

; A HUD line, unless the Integration Hub's "Action notifications" (its global 0x80D) is off; without the Hub it shows.
Function Hud(string asText) global
	If asText == ""
		Return
	EndIf
	string hubPlugin = "Mantella Living World - Integration Hub.esp"
	GlobalVariable on = None
	If Game.GetModByName(hubPlugin) != 255 || Game.GetLightModByName(hubPlugin) != 65535
		on = Game.GetFormFromFile(0x00080D, hubPlugin) as GlobalVariable
	EndIf
	If !on || on.GetValueInt() != 0
		Debug.Notification(asText)
	EndIf
EndFunction

; A holder needs a few seconds at most (Join waits out JOIN_TIMEOUT). A lock older than LOCK_TIMEOUT, or taken in an
; earlier session (real time starts at 0 again: a save made inside the lock whose stack was dropped by an update) is
; stale and taken over, so Join and "wear this" never hang for good.
float Property LOCK_TIMEOUT = 30.0 AutoReadOnly

Function Lock()
	float now = Utility.GetCurrentRealTime()
	While busy && now >= busyAt && now - busyAt < LOCK_TIMEOUT
		Utility.WaitMenuMode(0.25)
		now = Utility.GetCurrentRealTime()
	EndWhile
	busy = true
	busyAt = Utility.GetCurrentRealTime()
EndFunction

Function Unlock()
	busy = false
EndFunction

; Testing: the NPC's NFF state as text.
string Function TestState(Actor akActor)
	nwsFollowerControllerScript nff = Controller()
	nwsFollowerSetsScript sets = Sets()
	If !nff || !sets
		Return "no NFF"
	EndIf
	string text = "party=" + InParty(nff, akActor) + " waiting=" + akActor.GetActorValue("WaitingForPlayer") + " aggression=" + akActor.GetActorValue("Aggression") + " assistance=" + akActor.GetActorValue("Assistance") + " outfitSlot=" + akActor.GetFactionRank(sets.nwsFF_storedFac) + " situation=" + sets.OutfitTypeTarget(akActor)
	nwsFollowerVariableScript vars = nff.varScript
	If vars
		text += " range=" + akActor.GetFactionRank(vars.nwsFF_NCRangeFac) + " style=" + akActor.GetFactionRank(vars.nwsFF_CSFac) + " role=" + akActor.GetFactionRank(vars.nwsFF_RoleFac) + " torches=" + akActor.GetItemCount(vars.Torch01) + " relax=" + vars.nwsAllowSandbox.GetValue()
	EndIf
	Return text + " looting=" + nff.QueryLooting() + " combat=" + akActor.IsInCombat() + " sit=" + akActor.GetSitState()
EndFunction

; Speed testing (off by default): one stage-time row for this script.
Function TimingRow(string asStage)
	If StorageUtil.GetIntValue(None, "MLW_TimingOn", 0) == 1
		MiscUtil.WriteToFile("Data/SKSE/Plugins/StorageUtilData/MantellaLivingWorld/timing_game.csv", StorageUtil.GetIntValue(None, "MLW_TimingTalk", 0) + "," + Utility.GetCurrentRealTime() + ",MLWF_Main," + asStage + ",\n", true, false)
	EndIf
EndFunction

; Testing: the NPC's Followers facts in their file, " || " between them.
string Function TestFacts(Actor akActor)
	string path = NpcPath(akActor)
	string[] factKeys = new string[8]
	factKeys[0] = "fact_mlwf_orders"
	factKeys[1] = "fact_mlwf_party"
	factKeys[2] = "fact_mlwf_together"
	factKeys[3] = "fact_mlwf_waited"
	factKeys[4] = "fact_mlwf_back"
	factKeys[5] = "fact_mlwf_grown"
	factKeys[6] = "fact_mlwf_habits"
	factKeys[7] = "fact_mlwf_loyalty"
	string text = "nff_days=" + JsonUtil.GetIntValue(path, "nff_days", -1)
	int i = 0
	While i < factKeys.Length
		text += " || " + factKeys[i] + "=" + JsonUtil.GetStringValue(path, factKeys[i])
		i += 1
	EndWhile
	Return text
EndFunction

; Testing: the last line sent to Mantella; forgets it.
string Function TestTakeEvent()
	string line = lastEvent
	lastEvent = ""
	Return line
EndFunction
