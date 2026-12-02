Scriptname MLW_Pace Hidden
{Mantella Living World - Integration Hub: chattiness, the pacing for talks nobody asked for (banter, reactions, an NPC
walking up to talk). Every module asks TrySpeak(source, priority, speaker, cooldown) before it speaks; a yes records
the claim, the rest are dropped, never queued. A module whose talk then fails to start gives the claim back with
Release(source). Modules never report that they spoke: the Hub stamps the start and end of every Mantella
conversation itself (MLW_Hub hears Mantella's MantellaConversation_Started / _Ended and calls TalkStarted / TalkEnded).

Priorities: 3 urgent (a critical warning) skips the gap, the hourly cap and the speaker's cooldown, but is still
counted; 2 owed (a walk-up with a reason, the talk after a scene, waking up together) keeps the gap and the cap;
1 flavour (banter) keeps everything. Every priority waits while the Hub is quiet or a Mantella conversation runs, and
for its module's own cooldown. Priorities 1 and 2 also wait in combat, while sneaking, sprinting, mounted or in a menu.

The MCM's Chattiness setting (MLW_Chattiness: 0 Quiet, 1 Normal, 2 Chatty) picks the numbers in the table below. The
gap after an unprompted talk is scaled by where the player is (inn, own house or a camp shorter; wilderness and
dungeons longer), and doubles (up to x4) each time an unprompted talk with the player ends within 20 seconds (ignored);
it goes back to x1 when the player starts a talk or an unprompted one lasts longer.

Clock: stamps are game time turned into real seconds with the timescale (Now()). They live in the save's co-save with
the game time they were taken at, so loading any save, earlier or later, compares like with like. Real time restarts
at zero on every launch, which made an old stamp look recent. Waiting or sleeping counts as time passed.

TryClaim(source, cooldown) is the old entry point and keeps its exact signature for modules built before this.
TryReact(source, speaker, cooldown) is for an answer inside a talk that is already running (Touch).}

string Function HUB_PLUGIN() global
	Return "Mantella Living World - Integration Hub.esp"
EndFunction

int Function URGENT() global
	Return 3
EndFunction

int Function OWED() global
	Return 2
EndFunction

int Function FLAVOUR() global
	Return 1
EndFunction

; Two claims are never closer than this, whatever the priority below urgent: the first talk may not have started yet.
float Function MIN_CLAIM_GAP() global
	Return 10.0
EndFunction

; A talk that starts this soon after a claim is the claimed (unprompted) one.
float Function CLAIM_STARTS_TALK() global
	Return 15.0
EndFunction

; An unprompted talk with the player that ends sooner than this was ignored.
float Function IGNORED_UNDER() global
	Return 20.0
EndFunction

float Function MAX_BACKOFF() global
	Return 4.0
EndFunction

float Function HOUR() global
	Return 3600.0
EndFunction

; Elapsed time for a stamp that is missing, or later than now (a timescale change), so it never blocks anything.
float Function LONG_AGO() global
	Return 1000000.0
EndFunction

; ---------------------------------------------------------------------------
; Asking
; ---------------------------------------------------------------------------

; Old entry point, kept exactly: a flavour line without a speaker.
bool Function TryClaim(string asSource, float afCooldown) global
	Return TrySpeak(asSource, 1, None, afCooldown)
EndFunction

; "May I speak now?" A yes records the claim; give it back with Release(asSource) when the talk does not start.
bool Function TrySpeak(string asSource, int aiPriority, Actor akSpeaker, float afCooldown) global
	float now = Now()
	string why = RefusalReason(asSource, aiPriority, akSpeaker, afCooldown, now)
	If why != ""
		Refuse(asSource, aiPriority, why)
		Return false
	EndIf
	Grant(asSource, aiPriority, akSpeaker, now)
	Return true
EndFunction

; Gives back the last claim when asSource made it and no talk has started since: its cooldowns and count are undone.
Function Release(string asSource) global
	If StorageUtil.GetIntValue(None, "MLW_PaceClaimOpen", 0) != 1 || StorageUtil.GetStringValue(None, "MLW_PaceClaimSource") != asSource
		Log("release ignored: " + asSource + " holds no open claim")
		Return
	EndIf
	float claimedAt = StorageUtil.GetFloatValue(None, "MLW_PaceClaimAt", -1.0)
	RestoreFloat(None, "MLW_PaceSourceAt_" + asSource, StorageUtil.GetFloatValue(None, "MLW_PacePrevSourceAt", -1.0))
	RestoreFloat(None, "MLW_PaceClaimAt", StorageUtil.GetFloatValue(None, "MLW_PacePrevClaimAt", -1.0))
	Actor speaker = StorageUtil.GetFormValue(None, "MLW_PaceClaimSpeaker") as Actor
	If speaker
		RestoreFloat(speaker, "MLW_PaceSpokeAt", StorageUtil.GetFloatValue(None, "MLW_PacePrevSpokeAt", -1.0))
	EndIf
	StorageUtil.FloatListRemove(None, "MLW_PaceTimes2", claimedAt, false)
	StorageUtil.SetIntValue(None, "MLW_PaceClaimOpen", 0)
	Log("released: " + asSource)
EndFunction

; "May an NPC in the running talk answer something that just happened to them, without the player speaking?" (Touch's
; live reactions.) TrySpeak always waits while a talk runs, so reactions inside one have their own rule: the Hub not
; quiet, a Mantella conversation running, and the source's own cooldown (scaled by Chattiness) passed. A yes stamps
; the source; it never counts toward the hourly cap or the gap, which are for talks nobody asked for.
bool Function TryReact(string asSource, Actor akSpeaker, float afCooldown) global
	float now = Now()
	string why = ReactRefusal(asSource, afCooldown, now)
	If why != ""
		Refuse(asSource, 0, why)
		Return false
	EndIf
	StorageUtil.SetFloatValue(None, "MLW_PaceReactAt_" + asSource, now)
	Log("reaction granted: " + asSource + SpeakerText(akSpeaker))
	Return true
EndFunction

; "" when a reaction in the running talk may go ahead, otherwise why not.
string Function ReactRefusal(string asSource, float afCooldown, float afNow) global
	MLW_Hub hub = Game.GetFormFromFile(0x000820, HUB_PLUGIN()) as MLW_Hub
	If hub && hub.IsQuiet()
		Return "hub quiet"
	EndIf
	Quest talk = Game.GetFormFromFile(0x03D41A, "Mantella.esp") as Quest
	If !talk || !talk.IsRunning()
		Return "no Mantella conversation running"
	EndIf
	float wanted = afCooldown * CooldownScale()
	float since = Since(StorageUtil.GetFloatValue(None, "MLW_PaceReactAt_" + asSource, -1.0), afNow)
	If since < wanted
		Return "reaction cooldown (" + (since as int) + " of " + (wanted as int) + " s)"
	EndIf
	Return ""
EndFunction

; Clears every claim, gap, back-off and speaker cooldown, for every source (testing, and the MCM's reset button).
Function Reset() global
	StorageUtil.ClearAllPrefix("MLW_Pace")
	Log("reset")
EndFunction

; Kept for modules built before TrySpeak: the reason a flavour line would be refused now, "" when it may go ahead.
string Function Blocked(string asSource, float afCooldown, float afNow) global
	Return RefusalReason(asSource, 1, None, afCooldown, Now())
EndFunction

; ---------------------------------------------------------------------------
; Rules
; ---------------------------------------------------------------------------

; "" when the claim may go ahead, otherwise why not.
string Function RefusalReason(string asSource, int aiPriority, Actor akSpeaker, float afCooldown, float afNow) global
	string why = SharedRefusal()
	If why == "" && aiPriority < URGENT()
		why = BusyRefusal()
	EndIf
	If why == ""
		why = CooldownRefusal(asSource, aiPriority, afCooldown, afNow)
	EndIf
	If why != "" || aiPriority >= URGENT()
		Return why
	EndIf
	why = GapRefusal(afNow)
	If why == ""
		why = HourlyRefusal(afNow)
	EndIf
	If why == "" && aiPriority <= FLAVOUR()
		why = SpeakerRefusal(akSpeaker, afNow)
	EndIf
	Return why
EndFunction

; Every priority waits for these.
string Function SharedRefusal() global
	MLW_Hub hub = Game.GetFormFromFile(0x000820, HUB_PLUGIN()) as MLW_Hub
	If hub && hub.IsQuiet()
		Return "hub quiet"
	EndIf
	Quest talk = Game.GetFormFromFile(0x03D41A, "Mantella.esp") as Quest
	If talk && talk.IsRunning()
		Return "Mantella conversation running"
	EndIf
	Return ""
EndFunction

; The player is doing something an NPC would not talk into.
string Function BusyRefusal() global
	Actor player = Game.GetPlayer()
	If player.IsInCombat()
		Return "player in combat"
	ElseIf player.IsSneaking()
		Return "player sneaking"
	ElseIf player.IsSprinting()
		Return "player sprinting"
	ElseIf player.IsOnMount()
		Return "player mounted"
	ElseIf Utility.IsInMenuMode()
		Return "menu open"
	EndIf
	Return ""
EndFunction

; The module's own cooldown, scaled by Chattiness below urgent.
string Function CooldownRefusal(string asSource, int aiPriority, float afCooldown, float afNow) global
	float wanted = afCooldown
	If aiPriority < URGENT()
		wanted = afCooldown * CooldownScale()
	EndIf
	float since = Since(StorageUtil.GetFloatValue(None, "MLW_PaceSourceAt_" + asSource, -1.0), afNow)
	If since < wanted
		Return "own cooldown (" + (since as int) + " of " + (wanted as int) + " s)"
	EndIf
	Return ""
EndFunction

; Too soon after the last claim, after an unprompted talk ended, or after a talk the player started.
string Function GapRefusal(float afNow) global
	float sinceClaim = Since(StorageUtil.GetFloatValue(None, "MLW_PaceClaimAt", -1.0), afNow)
	If sinceClaim < MIN_CLAIM_GAP()
		Return "another line just now"
	EndIf
	float sinceEnd = Since(StorageUtil.GetFloatValue(None, "MLW_PaceEndAt", -1.0), afNow)
	float wanted = WaitAfterLastTalk()
	If sinceEnd < wanted
		Return "gap after the last talk (" + (sinceEnd as int) + " of " + (wanted as int) + " s)"
	EndIf
	Return ""
EndFunction

; Seconds the next unprompted talk waits after the last talk ended: 0 when no talk ended yet.
float Function WaitAfterLastTalk() global
	int endKind = StorageUtil.GetIntValue(None, "MLW_PaceEndKind", 0)  ; 0 none, 1 unprompted, 2 the player's
	If endKind == 2
		Return PlayerQuiet()
	ElseIf endKind != 1
		Return 0.0
	EndIf
	float roll = StorageUtil.GetFloatValue(None, "MLW_PaceGapRoll", 0.5)
	float base = GapMin() + roll * (GapMax() - GapMin())
	Return base * PlaceFactor() * Backoff()
EndFunction

; The rolling hour of claims, all sources together.
string Function HourlyRefusal(float afNow) global
	DropOldClaims(afNow)
	int count = StorageUtil.FloatListCount(None, "MLW_PaceTimes2")
	If count >= HourlyCap()
		Return "hourly limit (" + count + " of " + HourlyCap() + ")"
	EndIf
	Return ""
EndFunction

; The same NPC does not speak up again too soon.
string Function SpeakerRefusal(Actor akSpeaker, float afNow) global
	If !akSpeaker
		Return ""
	EndIf
	float since = Since(StorageUtil.GetFloatValue(akSpeaker, "MLW_PaceSpokeAt", -1.0), afNow)
	If since < SpeakerCooldown()
		Return akSpeaker.GetDisplayName() + " spoke up " + (since as int) + " s ago"
	EndIf
	Return ""
EndFunction

; Forget claims older than an hour, or later than now.
Function DropOldClaims(float afNow) global
	int i = StorageUtil.FloatListCount(None, "MLW_PaceTimes2")
	While i > 0
		i -= 1
		If Since(StorageUtil.FloatListGet(None, "MLW_PaceTimes2", i), afNow) > HOUR()
			StorageUtil.FloatListRemoveAt(None, "MLW_PaceTimes2", i)
		EndIf
	EndWhile
EndFunction

; ---------------------------------------------------------------------------
; Recording
; ---------------------------------------------------------------------------

Function Grant(string asSource, int aiPriority, Actor akSpeaker, float afNow) global
	StorageUtil.SetFloatValue(None, "MLW_PacePrevSourceAt", StorageUtil.GetFloatValue(None, "MLW_PaceSourceAt_" + asSource, -1.0))
	StorageUtil.SetFloatValue(None, "MLW_PacePrevClaimAt", StorageUtil.GetFloatValue(None, "MLW_PaceClaimAt", -1.0))
	StorageUtil.SetFloatValue(None, "MLW_PaceSourceAt_" + asSource, afNow)
	StorageUtil.SetFloatValue(None, "MLW_PaceClaimAt", afNow)
	StorageUtil.SetStringValue(None, "MLW_PaceClaimSource", asSource)
	StorageUtil.SetFormValue(None, "MLW_PaceClaimSpeaker", akSpeaker)
	StorageUtil.SetIntValue(None, "MLW_PaceClaimOpen", 1)
	StorageUtil.FloatListAdd(None, "MLW_PaceTimes2", afNow)
	If akSpeaker
		StorageUtil.SetFloatValue(None, "MLW_PacePrevSpokeAt", StorageUtil.GetFloatValue(akSpeaker, "MLW_PaceSpokeAt", -1.0))
		StorageUtil.SetFloatValue(akSpeaker, "MLW_PaceSpokeAt", afNow)
	EndIf
	Log("granted: " + asSource + " (priority " + aiPriority + ")" + SpeakerText(akSpeaker))
EndFunction

Function Refuse(string asSource, int aiPriority, string asWhy) global
	StorageUtil.SetStringValue(None, "MLW_PaceLastRefusal", asSource + ": " + asWhy)
	Log("refused: " + asSource + " (priority " + aiPriority + "): " + asWhy)
EndFunction

; A Mantella conversation started: unprompted when a claim was made just before it.
Function TalkStarted() global
	float now = Now()
	bool claimed = StorageUtil.GetIntValue(None, "MLW_PaceClaimOpen", 0) == 1
	bool unprompted = claimed && Since(StorageUtil.GetFloatValue(None, "MLW_PaceClaimAt", -1.0), now) <= CLAIM_STARTS_TALK()
	StorageUtil.SetIntValue(None, "MLW_PaceClaimOpen", 0)
	StorageUtil.SetFloatValue(None, "MLW_PaceTalkAt", now)
	StorageUtil.SetIntValue(None, "MLW_PaceTalkUnprompted", unprompted as int)
	StorageUtil.SetIntValue(None, "MLW_PaceTalkWithPlayer", PlayerInTalk() as int)
	If unprompted
		Log("talk started: unprompted (" + StorageUtil.GetStringValue(None, "MLW_PaceClaimSource") + ")")
	Else
		Log("talk started by the player")
	EndIf
EndFunction

; A Mantella conversation ended: stamps the end, rolls the next gap and updates the back-off.
Function TalkEnded() global
	float now = Now()
	float startedAt = StorageUtil.GetFloatValue(None, "MLW_PaceTalkAt", -1.0)
	float lasted = Since(startedAt, now)
	bool unprompted = startedAt >= 0.0 && StorageUtil.GetIntValue(None, "MLW_PaceTalkUnprompted", 0) == 1
	StorageUtil.UnsetFloatValue(None, "MLW_PaceTalkAt")
	StorageUtil.SetFloatValue(None, "MLW_PaceEndAt", now)
	If !unprompted
		StorageUtil.SetIntValue(None, "MLW_PaceEndKind", 2)
		StorageUtil.SetFloatValue(None, "MLW_PaceBackoff", 1.0)
		Log("player's talk ended: quiet for " + (PlayerQuiet() as int) + " s")
		Return
	EndIf
	StorageUtil.SetIntValue(None, "MLW_PaceEndKind", 1)
	StorageUtil.SetFloatValue(None, "MLW_PaceGapRoll", Utility.RandomFloat(0.0, 1.0))
	If StorageUtil.GetIntValue(None, "MLW_PaceTalkWithPlayer", 0) == 1
		UpdateBackoff(lasted)
	EndIf
	Log("unprompted talk ended after " + (lasted as int) + " s: next one in " + (WaitAfterLastTalk() as int) + " s")
EndFunction

; Ignored (ended within IGNORED_UNDER seconds): the gap doubles, up to MAX_BACKOFF. Longer: back to x1.
Function UpdateBackoff(float afLasted) global
	float backoff = 1.0
	If afLasted < IGNORED_UNDER()
		backoff = Backoff() * 2.0
		If backoff > MAX_BACKOFF()
			backoff = MAX_BACKOFF()
		EndIf
	EndIf
	StorageUtil.SetFloatValue(None, "MLW_PaceBackoff", backoff)
EndFunction

bool Function PlayerInTalk() global
	MantellaConversation talk = Game.GetFormFromFile(0x03D41A, "Mantella.esp") as MantellaConversation
	Return talk && talk.IsPlayerInConversation()
EndFunction

Function RestoreFloat(Form akKey, string asKey, float afValue) global
	If afValue < 0.0
		StorageUtil.UnsetFloatValue(akKey, asKey)
	Else
		StorageUtil.SetFloatValue(akKey, asKey, afValue)
	EndIf
EndFunction

; ---------------------------------------------------------------------------
; Chattiness table (Quiet / Normal / Chatty) and context
; ---------------------------------------------------------------------------

; 0 Quiet, 1 Normal, 2 Chatty (MLW_Chattiness, the MCM's World page).
int Function Chattiness() global
	GlobalVariable setting = Game.GetFormFromFile(0x000818, HUB_PLUGIN()) as GlobalVariable
	If !setting
		Return 1
	EndIf
	Return PapyrusUtil.ClampInt(setting.GetValueInt(), 0, 2)
EndFunction

; The value of one table row for the current Chattiness.
float Function ByChattiness(float afQuiet, float afNormal, float afChatty) global
	float[] row = new float[3]
	row[0] = afQuiet
	row[1] = afNormal
	row[2] = afChatty
	Return row[Chattiness()]
EndFunction

float Function GapMin() global
	Return ByChattiness(300.0, 150.0, 60.0)
EndFunction

float Function GapMax() global
	Return ByChattiness(600.0, 300.0, 150.0)
EndFunction

float Function PlayerQuiet() global
	Return ByChattiness(120.0, 60.0, 20.0)
EndFunction

int Function HourlyCap() global
	Return ByChattiness(4.0, 8.0, 16.0) as int
EndFunction

float Function SpeakerCooldown() global
	Return ByChattiness(1800.0, 900.0, 300.0)
EndFunction

float Function CooldownScale() global
	Return ByChattiness(2.0, 1.0, 0.5)
EndFunction

float Function Backoff() global
	Return StorageUtil.GetFloatValue(None, "MLW_PaceBackoff", 1.0)
EndFunction

; Gap factor for where the player is: the first location keyword that matches (Skyrim.esm), else the wilderness.
float Function PlaceFactor() global
	Actor player = Game.GetPlayer()
	Location here = player.GetCurrentLocation()
	If !here
		Return WildernessFactor(player)
	EndIf
	int[] keywordIds = new int[7]
	float[] factors = new float[7]
	keywordIds[0] = 0x0FC1A3  ; LocTypePlayerHouse
	factors[0] = 0.5
	keywordIds[1] = 0x01CB87  ; LocTypeInn
	factors[1] = 0.5
	keywordIds[2] = 0x0130DB  ; LocTypeDungeon
	factors[2] = 2.0
	keywordIds[3] = 0x013168  ; LocTypeCity
	factors[3] = 1.0
	keywordIds[4] = 0x013166  ; LocTypeTown
	factors[4] = 1.0
	keywordIds[5] = 0x0130DC  ; LocTypeDwelling
	factors[5] = 1.0
	keywordIds[6] = 0x039793  ; LocTypeHabitation
	factors[6] = 1.0
	int i = 0
	While i < keywordIds.Length
		Keyword locType = Game.GetFormFromFile(keywordIds[i], "Skyrim.esm") as Keyword
		If locType && here.HasKeyword(locType)
			Return factors[i]
		EndIf
		i += 1
	EndWhile
	Return WildernessFactor(player)
EndFunction

; Out in the wild: sitting down (by a fire, on a log) counts as a camp, x0.5; anything else x1.5.
float Function WildernessFactor(Actor akPlayer) global
	If akPlayer.GetSitState() == 3
		Return 0.5
	EndIf
	Return 1.5
EndFunction

; ---------------------------------------------------------------------------
; Clock, log, report
; ---------------------------------------------------------------------------

; Game time in real seconds (days x 86400 / timescale): kept in the save, so stamps survive save and load.
float Function Now() global
	GlobalVariable timeScale = Game.GetFormFromFile(0x00003A, "Skyrim.esm") as GlobalVariable
	float scale = 20.0
	If timeScale && timeScale.GetValue() > 0.0
		scale = timeScale.GetValue()
	EndIf
	Return Utility.GetCurrentGameTime() * 86400.0 / scale
EndFunction

; Seconds since afStamp; LONG_AGO for a missing stamp or one later than now.
float Function Since(float afStamp, float afNow) global
	If afStamp < 0.0 || afStamp > afNow
		Return LONG_AGO()
	EndIf
	Return afNow - afStamp
EndFunction

Function Log(string asText) global
	MLW_Hub hub = Game.GetFormFromFile(0x000820, HUB_PLUGIN()) as MLW_Hub
	If hub
		hub.Log("pace", asText)
	EndIf
EndFunction

string Function SpeakerText(Actor akSpeaker) global
	If !akSpeaker
		Return ""
	EndIf
	Return ", " + akSpeaker.GetDisplayName()
EndFunction

string Function ChattinessName() global
	string[] names = new string[3]
	names[0] = "Quiet"
	names[1] = "Normal"
	names[2] = "Chatty"
	Return names[Chattiness()]
EndFunction

; One line for the troubleshooting report.
string Function ReportText() global
	float now = Now()
	DropOldClaims(now)
	string s = "chattiness " + ChattinessName() + ", " + StorageUtil.FloatListCount(None, "MLW_PaceTimes2") + " of " + HourlyCap() + " lines this hour"
	float sinceClaim = Since(StorageUtil.GetFloatValue(None, "MLW_PaceClaimAt", -1.0), now)
	If sinceClaim < LONG_AGO()
		s += ", last " + StorageUtil.GetStringValue(None, "MLW_PaceClaimSource") + " " + (sinceClaim as int) + " s ago"
	EndIf
	float wait = WaitAfterLastTalk() - Since(StorageUtil.GetFloatValue(None, "MLW_PaceEndAt", -1.0), now)
	If wait > 0.0
		s += ", next unprompted talk in " + (wait as int) + " s"
	EndIf
	If Backoff() > 1.0
		s += ", back-off x" + (Backoff() as int)
	EndIf
	string refused = StorageUtil.GetStringValue(None, "MLW_PaceLastRefusal")
	If refused != ""
		s += ", last refused: " + refused
	EndIf
	Return s
EndFunction
