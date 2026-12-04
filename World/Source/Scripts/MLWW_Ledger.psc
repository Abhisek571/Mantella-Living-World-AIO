Scriptname MLWW_Ledger extends MLWW_Job
{Mantella Living World - World: debts and contracts the player typed (a "deal:" event or an Absolute Command) become real. The
Integration Hub writes them to MantellaLivingWorld/deals.json; each is asked about once, and what came of it goes to
deal_results.json (real, story, not_possible, cancelled). Between the player and an NPC MLWW_Loans keeps the debt; between two
NPCs, and for contracts, MLWW_Debts does.

Looked for while a Mantella talk runs and a minute after it, or while a request waits for a good moment. Once a game hour, only
while something is open: contracts (MLWW_Contracts), and once a day debts between NPCs (MLWW_Settle) and letters from lenders.
Switches in world_settings.json (missing = on): debts_real (off: typed debts stay stories) and loan_collect (off: no letters).}

string Property REQUESTS = "MantellaLivingWorld/deals.json" AutoReadOnly
string Property RESULTS = "MantellaLivingWorld/deal_results.json" AutoReadOnly
string Property KEY_DONE = "MLWW_DealsDone" AutoReadOnly  ; on None: ids handled in this save
string Property KEY_TALKS = "MLWW_Talks" AutoReadOnly   ; on None: the Hub's ids of this save's last talks
int Property MAX_KEPT = 50 AutoReadOnly
float Property LOOK_EVERY = 5.0 AutoReadOnly      ; seconds
float Property LOOK_AFTER_TALK = 60.0 AutoReadOnly
float Property LOCK_SECONDS = 60.0 AutoReadOnly   ; a pass that died gives way after this
float Property OLD = 1.0 AutoReadOnly             ; days between a request and this save: more is another save's
float Property DAYS_KEPT = 7.0 AutoReadOnly       ; an ended row stays in the facts this long
int Property MAX_LETTERS = 3 AutoReadOnly         ; for one debt

string lastStamp = ""      ; the deals.json all of which was handled
float lookingAt = -1.0     ; real time a pass began
float talkEndedAt = -1.0   ; real time
bool waiting = false       ; a request waits for a good moment
bool reading = false       ; the letters are being answered

MLWW_Ledger Function Get() global
	Return Game.GetFormFromFile(0x000809, "Mantella Living World - World.esp") as MLWW_Ledger
EndFunction

; Something is open now: the clock starts when it stood still.
Function WakeUp() global
	MLWW_Ledger ledger = Get()
	If ledger
		ledger.Wake()
	EndIf
EndFunction

Function Register()
	lastStamp = ""
	lookingAt = -1.0
	talkEndedAt = -1.0
	waiting = false
	reading = false
	MLWW_LoanMod.LookUp()
	MLWW_Debts.ReleaseAll()
	RegisterForModEvent("MantellaConversation_Started", "OnTalkStarted")
	RegisterForModEvent("MantellaConversation_Ended", "OnTalkEnded")
	RegisterForModEvent("MantellaConversation_NPC_Added", "OnNpcAdded")
	RegisterForModEvent("SOC_OtherDebt", "OnOtherDebt")
	MLWW_DebtText.WriteNotebook()
	RegisterForSingleUpdate(LOOK_EVERY)
	Wake()
EndFunction

Event OnTalkStarted()
	RegisterForSingleUpdate(LOOK_EVERY)
EndEvent

Event OnTalkEnded()
	talkEndedAt = Utility.GetCurrentRealTime()
	RegisterForSingleUpdate(1.0)
EndEvent

Event OnNpcAdded(Form akActor)
	Actor npc = akActor as Actor
	If !npc || npc == PlayerRef
		Return
	EndIf
	MLWW_Purse.Travelled(npc)
	MLWW_Purse.Has(npc)  ; notices gold the player took back from them
	If MLWW_Loans.TheyOwe(npc) > 0  ; lent before there was a list
		MLWW_Loans.Listed("MLWW_Borrowers", npc, true)
	EndIf
EndEvent

Event OnUpdate()
	HandleRequests()
	If waiting || Talking() || JustTalked()
		RegisterForSingleUpdate(LOOK_EVERY)
	EndIf
EndEvent

bool Function Talking()
	MantellaConversation talk = Conversation()
	Return talk && talk.IsRunning()
EndFunction

MantellaConversation Function Conversation()
	Return Game.GetFormFromFile(0x03D41A, "Mantella.esp") as MantellaConversation
EndFunction

; Real time starts at 0 with the game, so a time from an earlier session can lie ahead.
bool Function JustTalked()
	float since = Utility.GetCurrentRealTime() - talkEndedAt
	Return talkEndedAt >= 0.0 && since >= 0.0 && since < LOOK_AFTER_TALK
EndFunction

; The player can read and answer a question now.
bool Function GoodMoment()
	Return !Utility.IsInMenuMode() && !PlayerRef.IsInCombat() && !PlayerRef.IsDead() && !PlayerRef.IsBleedingOut()
EndFunction

; ---------------------------------------------------------------------------
; Requests
; ---------------------------------------------------------------------------

Function HandleRequests()
	float now = Utility.GetCurrentRealTime()
	If lookingAt >= 0.0 && now >= lookingAt && now - lookingAt < LOCK_SECONDS
		Return
	EndIf
	lookingAt = now
	waiting = false
	NoteTalk()
	If JsonUtil.JsonExists(REQUESTS)
		JsonUtil.Unload(REQUESTS, false, false)  ; the Hub rewrites it: Load alone keeps the old copy
		JsonUtil.Load(REQUESTS)
		string stamp = JsonUtil.GetPathStringValue(REQUESTS, ".stamp")
		If stamp != lastStamp
			HandleAll(stamp)
		EndIf
	EndIf
	lookingAt = -1.0
EndFunction

; Every row of the file, one question after the other. Stops when the player is busy; the rest waits.
Function HandleAll(string asStamp)
	int count = JsonUtil.PathCount(REQUESTS, ".requests")
	int i = 0
	While i < count
		string row = ".requests[" + i + "]"
		string id = Text(row, ".deal_id")
		If id != "" && ForThisPlayer(row) && Fresh(row) && !IsDone(id)
			If !GoodMoment()
				waiting = true
				Return
			EndIf
			If StorageUtil.StringListAdd(None, KEY_DONE, id, false) >= 0  ; before the box: never asked twice
				RecordResult(id, Handle(row, id))
				lookingAt = Utility.GetCurrentRealTime()
			EndIf
		EndIf
		i += 1
	EndWhile
	lastStamp = asStamp
EndFunction

; Another character's request stays in the file for them.
bool Function ForThisPlayer(string asRow)
	string name = Text(asRow, ".deal_player")
	Return name == "" || name == PlayerRef.GetDisplayName()
EndFunction

; Agreed near this save's day, in a talk this save had. From a later save, or long ago, it is not this story's.
bool Function Fresh(string asRow)
	float day = JsonUtil.GetPathFloatValue(REQUESTS, asRow + ".deal_day", -1.0)
	Return day < 0.0 || (Math.Abs(Utility.GetCurrentGameTime() - day) <= OLD && HadTalk(Text(asRow, ".deal_talk")))
EndFunction

; The running talk's id (MLW_Timeline of the Hub keeps it in the save) is kept too, as the Hub only knows the last one.
Function NoteTalk()
	string talk = StorageUtil.GetStringValue(None, "MLW_TalkId")
	If talk == "" || StorageUtil.StringListFind(None, KEY_TALKS, talk) >= 0
		Return
	EndIf
	StorageUtil.StringListAdd(None, KEY_TALKS, talk)
	While StorageUtil.StringListCount(None, KEY_TALKS) > MAX_KEPT
		StorageUtil.StringListRemoveAt(None, KEY_TALKS, 0)
	EndWhile
EndFunction

; A request of an older Hub names no talk: its day alone counts.
bool Function HadTalk(string asTalk)
	Return asTalk == "" || asTalk == StorageUtil.GetStringValue(None, "MLW_TalkLast") || StorageUtil.StringListFind(None, KEY_TALKS, asTalk) >= 0
EndFunction

; Keys are written out whole, dot and all: the game keeps one spelling of a word for all scripts, and a path must match the file's
; letter for letter ("kind" became "Kind" here once another script had a function Kind).
string Function Text(string asRow, string asKey)
	Return JsonUtil.GetPathStringValue(REQUESTS, asRow + asKey)
EndFunction

int Function Number(string asRow, string asKey)
	Return JsonUtil.GetPathIntValue(REQUESTS, asRow + asKey)
EndFunction

; One request. Returns its result.
string Function Handle(string asRow, string asId)
	string kind = Text(asRow, ".deal_kind")
	If kind == "cancel"
		Cancel(Text(asRow, ".deal_target"))
		Return "cancelled"
	ElseIf !MLWW_Util.SettingOn("debts_real")
		Return "story"
	EndIf
	; read before the box: the file can be another one after it
	int gold = Number(asRow, ".deal_amount")
	int days = Number(asRow, ".deal_days")
	bool first = Number(asRow, ".deal_pay_first") == 1
	string why = Text(asRow, ".deal_why")
	string whomName = Text(asRow, ".deal_whom")
	Actor who = Side(asRow, ".deal_who", ".deal_who_ref", ".deal_who_player")
	Actor whom = Side(asRow, ".deal_whom", ".deal_whom_ref", ".deal_whom_player")
	If whom
		whomName = whom.GetDisplayName()
	EndIf
	Return Make(asId, kind, who, whom, whomName, gold, days, why, first)
EndFunction

Actor Function Side(string asRow, string asNameKey, string asRefKey, string asPlayerKey)
	If Number(asRow, asPlayerKey) == 1
		Return PlayerRef
	EndIf
	Return MLWW_People.Find(Text(asRow, asNameKey), Text(asRow, asRefKey), Conversation())
EndFunction

; Asks (abAsk; tests call it without) and writes the deal down. akWhom None: a creditor known by name only. Returns the result.
string Function Make(string asId, string asKind, Actor akWho, Actor akWhom, string asWhomName, int aiGold, int aiDays, string asWhy, bool abFirst, bool abAsk = true)
	If !Possible(asKind, akWho, akWhom) || aiGold <= 0 || aiDays <= 0
		Return "not_possible"
	ElseIf abAsk && SkyMessage.Show(Question(asKind, akWho, asWhomName, akWhom, aiGold, aiDays, asWhy, abFirst), "Make it real", "Only as a story") != "Make it real"
		Return "story"
	EndIf
	If asKind == "owe"
		Owe(asId, akWho, akWhom, asWhomName, aiGold, aiDays, asWhy)
	Else
		string refused = MLWW_Contracts.Start(asKind, asId, akWho, akWhom, aiGold, aiDays, asWhy, abFirst)
		If refused != ""
			If abAsk
				SkyMessage.Show(refused, "OK")
			EndIf
			Return "not_possible"
		EndIf
	EndIf
	Wake()
	Return "real"
EndFunction

; Never a child, the dead or one person with themselves. Only a debt between NPCs can do with a creditor's name alone.
bool Function Possible(string asKind, Actor akWho, Actor akWhom)
	If !akWho || akWho == akWhom || akWho.IsChild() || akWho.IsDead()
		Return false
	ElseIf akWhom && (akWhom.IsChild() || akWhom.IsDead())
		Return false
	ElseIf asKind == "owe"
		Return akWhom || akWho != PlayerRef
	ElseIf asKind == "follow"
		Return akWhom == PlayerRef
	EndIf
	Return asKind == "task" && akWhom
EndFunction

string Function Question(string asKind, Actor akWho, string asWhomName, Actor akWhom, int aiGold, int aiDays, string asWhy, bool abFirst)
	string who = akWho.GetDisplayName()
	string whom = asWhomName
	string owes = who + " owes "
	string does = who + " does this for "
	If akWho == PlayerRef
		owes = "You owe "
		does = "You do this for "
	ElseIf akWhom == PlayerRef
		whom = "you"
	EndIf
	string gold = MLWW_DebtText.Sum(aiGold)
	string days = MLWW_DebtText.Days(aiDays)
	If asKind == "owe"
		Return owes + whom + " " + gold + MLWW_DebtText.ForWhat(asWhy) + ", due in " + days + "."
	EndIf
	string pay = gold + ", paid when it is done."
	If abFirst
		pay = gold + ", paid now."
	EndIf
	If asKind == "follow"
		Return who + " travels with " + whom + " for " + days + " for " + pay
	EndIf
	Return does + whom + " within " + days + ": " + asWhy + ".\n\nPay: " + pay
EndFunction

; No gold moves: it was lent, lost or promised in the story.
Function Owe(string asId, Actor akWho, Actor akWhom, string asWhomName, int aiGold, int aiDays, string asWhy)
	If akWho != PlayerRef && akWhom != PlayerRef
		MLWW_Debts.SyncBoth(MLWW_Debts.Add("owe", asId, akWho, akWhom, asWhomName, aiGold, aiDays, asWhy))
		Return
	EndIf
	int row = MLWW_Debts.Add("loan", asId, akWho, akWhom, asWhomName, aiGold, aiDays, asWhy)
	If akWho == PlayerRef
		MLWW_Loans.LendTyped(row, akWhom, aiGold, aiDays, asWhy)
		MLWW_Facts.Sync(akWhom)
	Else
		MLWW_Loans.LendTyped(row, akWho, -aiGold, aiDays, asWhy)
		MLWW_Facts.Sync(akWho)
	EndIf
EndFunction

; The deal of that request was taken back: what it made ends, without a question. Gold paid in advance stays where it is.
Function Cancel(string asSource)
	int row = MLWW_Debts.FromSource(asSource)
	If row == 0
		Return
	EndIf
	Actor who = MLWW_Debts.Side(row, "who")
	Actor whom = MLWW_Debts.Side(row, "whom")
	If MLWW_Debts.Is(row, "loan")
		If who == PlayerRef && whom
			MLWW_Loans.TakeBack(row, whom, true)
		ElseIf who && who != PlayerRef
			MLWW_Loans.TakeBack(row, who, false)
		EndIf
	EndIf
	MLWW_Debts.Remove(row)
	If who && who != PlayerRef
		MLWW_Facts.Sync(who)
	EndIf
	If whom && whom != PlayerRef
		MLWW_Facts.Sync(whom)
	EndIf
	MLWW_DebtText.WriteNotebook()
EndFunction

; ---------------------------------------------------------------------------
; Results
; ---------------------------------------------------------------------------

; Handled in this save. The results file does not count: after loading an older save the debt is not there, so it is asked again.
bool Function IsDone(string asId)
	Return StorageUtil.StringListFind(None, KEY_DONE, asId) >= 0
EndFunction

; Adds {id, result} for the Hub; the newest MAX_KEPT stay.
Function RecordResult(string asId, string asResult)
	While StorageUtil.StringListCount(None, KEY_DONE) > MAX_KEPT
		StorageUtil.StringListRemoveAt(None, KEY_DONE, 0)
	EndWhile
	JsonUtil.Unload(RESULTS, false, false)
	JsonUtil.Load(RESULTS)
	string rows = ""
	int count = JsonUtil.PathCount(RESULTS, ".results")
	int i = 0
	If count >= MAX_KEPT
		i = count - MAX_KEPT + 1
	EndIf
	While i < count
		string at = ".results[" + i + "]"
		rows += ResultRow(JsonUtil.GetPathStringValue(RESULTS, at + ".id"), JsonUtil.GetPathStringValue(RESULTS, at + ".result")) + ","
		i += 1
	EndWhile
	JsonUtil.SetRawPathValue(RESULTS, ".results", "[" + rows + ResultRow(asId, asResult) + "]")
	JsonUtil.Save(RESULTS)
	JsonUtil.Unload(RESULTS, false, false)
	MLWW_Util.Log("deal " + asId + ": " + asResult)
EndFunction

string Function ResultRow(string asId, string asResult)
	Return "{\"id\":" + MLWW_Util.Quote(asId) + ",\"result\":" + MLWW_Util.Quote(asResult) + "}"
EndFunction

; ---------------------------------------------------------------------------
; The clock
; ---------------------------------------------------------------------------

; The clock runs only while something is open.
Function Wake()
	If MLWW_Debts.Count() > 0 || StorageUtil.FormListCount(None, "MLWW_Lenders") > 0 || StorageUtil.FormListCount(None, "MLWW_Borrowers") > 0
		RegisterForSingleUpdateGameTime(1.0)
	EndIf
EndFunction

Event OnUpdateGameTime()
	Hourly(GoodMoment() && !Talking())
	Wake()
EndEvent

; abMayAsk: the player can answer a question now. Testing calls this directly.
Function Hourly(bool abMayAsk)
	MLWW_Contracts.Look(abMayAsk)
	int today = MLWW_Util.Today()
	If StorageUtil.GetIntValue(None, "MLWW_LedgerDay", -1) != today
		StorageUtil.SetIntValue(None, "MLWW_LedgerDay", today)
		Daily()
	EndIf
EndFunction

Function Daily()
	Tidy()
	MLWW_Settle.Daily()
	SendLetters()
	MLWW_DebtText.WriteNotebook()
EndFunction

; Takes rows away: somebody died or is gone, a loan that is repaid, or ended long enough ago.
Function Tidy()
	float now = Utility.GetCurrentGameTime()
	int i = MLWW_Debts.Count()
	While i > 0
		i -= 1
		int row = MLWW_Debts.At(i)
		bool over = !MLWW_Debts.IsOpen(row) && now - MLWW_Debts.Day(row, "ended") > DAYS_KEPT
		If over || MLWW_Debts.SideLost(row, true) || LoanRepaid(row)
			Actor who = MLWW_Debts.Side(row, "who")
			Actor whom = MLWW_Debts.Side(row, "whom")
			MLWW_Debts.Remove(row)
			SyncLiving(who)
			SyncLiving(whom)
		EndIf
	EndWhile
EndFunction

Function SyncLiving(Actor akNpc)
	If akNpc && akNpc != PlayerRef && !akNpc.IsDead()
		MLWW_Facts.Sync(akNpc)
	EndIf
EndFunction

bool Function LoanRepaid(int aiRow)
	If !MLWW_Debts.Is(aiRow, "loan")
		Return false
	EndIf
	If MLWW_Debts.Number(aiRow, "tracked") == 1
		If MLWW_Debts.Number(aiRow, "open") <= 0
			Return true
		ElseIf Utility.GetCurrentGameTime() - MLWW_Debts.Day(aiRow, "made") <= DAYS_KEPT
			Return false  ; set off against another debt: it can still be taken back
		EndIf
	EndIf
	Actor who = MLWW_Debts.Side(aiRow, "who")
	Actor whom = MLWW_Debts.Side(aiRow, "whom")
	If !who || !whom
		Return false
	ElseIf who == PlayerRef
		Return MLWW_Loans.Owed(whom) <= 0
	EndIf
	Return MLWW_Loans.TheyOwe(who) <= 0
EndFunction

; ---------------------------------------------------------------------------
; Collectors of the loan mod
; ---------------------------------------------------------------------------

; They spoke with the player about what akSender owes somebody (MLWW_LoanMod.SendCollectors).
Event OnOtherDebt(string asEvent, string asResult, float afGold, Form akSender)
	int row = MLWW_Settle.WaitingFor(akSender as Actor)
	If row > 0
		MLWW_Settle.Visited(row, asResult, afGold as int)
		MLWW_Debts.SyncBoth(row)
	ElseIf asResult == "paid" && afGold > 0.0
		PlayerRef.AddItem(MLWW_Purse.Gold(), afGold as int)  ; the debt ended while they were on their way
	EndIf
EndEvent

; ---------------------------------------------------------------------------
; Letters: what the player owes and the loan mod does not look after
; ---------------------------------------------------------------------------

; The game's courier brings one letter for every lender whose day passed, once per due day.
Function SendLetters()
	If !MLWW_Util.SettingOn("loan_collect")
		Return
	EndIf
	bool any = false
	int i = StorageUtil.FormListCount(None, "MLWW_Lenders")
	While i > 0
		i -= 1
		Actor lender = StorageUtil.FormListGet(None, "MLWW_Lenders", i) as Actor
		If lender && !lender.IsDead() && LetterDue(lender)  ; None: in a place that is not loaded
			StorageUtil.SetFloatValue(lender, "MLWW_LoanLetterDue", StorageUtil.GetFloatValue(lender, "MLWW_LoanDue"))
			StorageUtil.AdjustIntValue(lender, "MLWW_LoanAsks", 1)
			any = true
		EndIf
	EndWhile
	If any
		WICourierScript courier = Game.GetFormFromFile(0x039F82, "Skyrim.esm") as WICourierScript
		courier.addItemToContainer(Game.GetFormFromFile(0x00080A, "Mantella Living World - World.esp"))
	EndIf
EndFunction

bool Function LetterDue(Actor akLender)
	Return MLWW_Loans.Own(akLender) > 0 && MLWW_Loans.Overdue(akLender) && StorageUtil.GetIntValue(akLender, "MLWW_LoanAsks") < MAX_LETTERS \
		&& StorageUtil.GetFloatValue(akLender, "MLWW_LoanLetterDue") != StorageUtil.GetFloatValue(akLender, "MLWW_LoanDue")
EndFunction

; The player opened the letter (MLWW_DebtLetter): everyone it is from, one after the other.
Function ReadLetters()
	If reading
		Return
	EndIf
	reading = true
	Utility.Wait(0.2)  ; until the book is closed
	bool any = false
	int i = StorageUtil.FormListCount(None, "MLWW_Lenders")
	While i > 0
		i -= 1
		Actor lender = StorageUtil.FormListGet(None, "MLWW_Lenders", i) as Actor
		If lender && !lender.IsDead() && MLWW_Loans.Own(lender) > 0 && MLWW_Loans.Overdue(lender)
			any = true
			Answer(lender)
		EndIf
	EndWhile
	If !any
		Debug.Notification("This debt is settled")
	EndIf
	reading = false
EndFunction

Function Answer(Actor akLender)
	string who = akLender.GetDisplayName()
	int owed = MLWW_Loans.Own(akLender)
	int pay = MLWW_Loans.Smaller(owed, PlayerRef.GetItemCount(MLWW_Purse.Gold()))
	string body = who + " wants the " + MLWW_DebtText.Sum(owed) + " you owe" + MLWW_DebtText.For(akLender) + ".\n\nYou have " + MLWW_DebtText.Sum(PlayerRef.GetItemCount(MLWW_Purse.Gold())) + "."
	string payButton = "Pay " + MLWW_DebtText.Sum(pay)
	string answer = ""
	If pay > 0
		answer = SkyMessage.Show(body, payButton, "Ask for 7 more days", "Later")
	Else
		answer = SkyMessage.Show(body, "Ask for 7 more days", "Later")
	EndIf
	If answer == payButton && pay > 0
		Pay(akLender, pay)
	ElseIf answer == "Ask for 7 more days"
		StorageUtil.SetFloatValue(akLender, "MLWW_LoanDue", Utility.GetCurrentGameTime() + 7.0)
		Debug.Notification("You have 7 more days to pay " + who)
	EndIf
	MLWW_Facts.Sync(akLender)
EndFunction

; The courier takes it along.
Function Pay(Actor akLender, int aiGold)
	If !MLWW_Purse.Move(PlayerRef, akLender, aiGold)
		Return
	EndIf
	MLWW_Loans.SetOwed(akLender, MLWW_Loans.Own(akLender) - aiGold)
	MLWW_Loans.NotePaid(akLender, true, false, aiGold)
	int left = MLWW_Loans.Own(akLender)
	If left > 0
		Debug.Notification("You still owe " + akLender.GetDisplayName() + " " + MLWW_DebtText.Sum(left))
	Else
		Debug.Notification("Your debt to " + akLender.GetDisplayName() + " is paid")
	EndIf
EndFunction
