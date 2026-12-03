Scriptname MLWW_LoanMod Hidden
{Mantella Living World - World: the only script that calls the loan mod "Septims on Credit" (its SOC_Loans functions).
With it installed, gold the player borrows in a talk is its loan: interest, a letter by courier, and its numbers here.
Without it nothing here is called and MLWW_Loans keeps its own plain loans. An older version lacks some functions, and calling
one that is missing writes an error to the log each time: Version() is looked up once per game load (LookUp, MLWW_Ledger).}

bool Function On() global
	Return Game.IsPluginInstalled("Septims on Credit.esp")  ; asked at every talk: a form lookup would log an error each time
EndFunction

; 0 without it; 100 before 1.2, 120 up to 1.3.0, from 1.3.1 on what it says itself.
int Function Version() global
	Return StorageUtil.GetIntValue(None, "MLWW_LoanModVersion")
EndFunction

Function LookUp() global
	StorageUtil.SetIntValue(None, "MLWW_LoanModVersion", FindVersion())
EndFunction

int Function FindVersion() global
	If !On()
		Return 0
	ElseIf Has(0x00082B)  ; SOC_Version
		Return SOC_Loans.Version()
	ElseIf Has(0x000824)  ; SOC_InterestRepeats
		Return 120
	EndIf
	Return 100
EndFunction

bool Function Has(int aiFormId) global
	Return Game.GetFormFromFile(aiFormId, "Septims on Credit.esp") != None
EndFunction

; Loans have interest days (its menu says how many).
bool Function Repeats() global
	Return Version() >= 120 && SOC_Loans.InterestDays() > 0
EndFunction

; The notebook lists what other mods write down for the player.
bool Function ShowsLines() global
	Return Version() >= 131
EndFunction

Function GiveNotebook() global
	SOC_Loans.GiveNotebook(false)
EndFunction

; Its collectors come to the player about what akDebtor owes asCreditor and only talk. The answer comes as the mod event
; SOC_OtherDebt from akDebtor. False: too old a version, or they are out already.
bool Function SendCollectors(Actor akDebtor, Actor akCreditor, int aiOwed) global
	Return Version() >= 131 && SOC_Loans.VisitFor(akDebtor, akCreditor.GetDisplayName(), aiOwed)
EndFunction

; Gold the player owes akNpc in the loan mod, 0 without it.
int Function Owed(Actor akNpc) global
	If !On()
		Return 0
	EndIf
	Return SOC_Loans.Owed(akNpc)
EndFunction

; They lend for a living: a merchant, a dodgy lender or a steward.
bool Function IsLender(Actor akNpc) global
	Return On() && SOC_Loans.Kind(akNpc) > 0
EndFunction

int Function MaxLoan(Actor akNpc) global
	Return SOC_Loans.MaxLoan(akNpc)
EndFunction

; The interest agreed in the talk; none named: what a lender asks, nothing from anyone else.
int Function Rate(Actor akNpc, int aiNamed) global
	If aiNamed > 0
		Return aiNamed
	ElseIf IsLender(akNpc)
		Return SOC_Loans.AskedRate(akNpc)
	EndIf
	Return 0
EndFunction

int Function ToRepay(int aiAmount, int aiRate) global
	Return aiAmount + SOC_Loans.Interest(aiAmount, aiRate)
EndFunction

; " at 15% interest every 7 days", "" without interest.
string Function RateText(int aiRate) global
	If aiRate <= 0
		Return ""
	ElseIf Repeats()
		Return " at " + SOC_Loans.RateText(aiRate, SOC_Loans.InterestDays())
	EndIf
	Return " at " + aiRate + "% interest"
EndFunction

; The gold was already handed over by the trade.
bool Function Make(Actor akNpc, int aiAmount, int aiRate, int aiDays) global
	If Repeats() && aiRate > 0
		Return SOC_Loans.Lend(akNpc, aiAmount, aiRate, aiDays, SOC_Loans.InterestDays(), false)
	EndIf
	Return SOC_Loans.Make(akNpc, aiAmount, aiRate, aiDays, false)
EndFunction

int Function Pay(Actor akNpc, int aiAmount) global
	Return SOC_Loans.Pay(akNpc, aiAmount, false)
EndFunction

; Agreed in the talk, so also after the mod's own limit. aiRate: a new interest for it, 0 the old one; aiTotal: the whole sum
; agreed instead, 0 none.
bool Function MoreTime(Actor akNpc, int aiDays, int aiRate, int aiTotal) global
	Return SOC_Loans.Extend(akNpc, aiDays, true, aiRate, aiTotal)
EndFunction

string Function Text(Actor akNpc, string asPlayer) global
	Return SOC_Loans.Text(akNpc, asPlayer) + ". If they agree to more time it counts only with the Trade action (more_time)"
EndFunction

; What they lend and how far they bargain; "" for anyone who lends nothing now.
string Function TermsText(Actor akNpc) global
	If !On()
		Return ""
	EndIf
	Return SOC_Loans.TermsText(akNpc)
EndFunction
