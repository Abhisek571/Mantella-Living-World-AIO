Scriptname SOC_Loans Hidden
{Compile stub: the functions of Septims on Credit that MLWW_LoanMod calls. The real script binds at runtime.}

int Function Owed(Actor akNpc) global
	Return 0
EndFunction
int Function Kind(Actor akNpc) global
	Return 0
EndFunction
int Function MaxLoan(Actor akNpc) global
	Return 0
EndFunction
int Function AskedRate(Actor akNpc) global
	Return 0
EndFunction
int Function Interest(int aiBase, int aiRate) global
	Return 0
EndFunction
bool Function Make(Actor akNpc, int aiAmount, int aiRate, int aiDays, bool abGiveGold = true) global
	Return false
EndFunction
int Function Pay(Actor akNpc, int aiAmount, bool abTakeGold = true) global
	Return 0
EndFunction
bool Function Extend(Actor akNpc, int aiDays = 3, bool abAnyway = false, int aiRate = 0, int aiTotal = 0) global
	Return false
EndFunction
string Function Text(Actor akNpc, string asPlayer) global
	Return ""
EndFunction
string Function TermsText(Actor akNpc) global
	Return ""
EndFunction
int Function InterestDays() global
	Return 0
EndFunction
string Function RateText(int aiRate, int aiEvery) global
	Return ""
EndFunction
bool Function Lend(Actor akNpc, int aiAmount, int aiRate, int aiDays, int aiEvery, bool abGiveGold = true) global
	Return false
EndFunction
Function GiveNotebook(bool abAgain) global
EndFunction
int Function Version() global
	Return 0
EndFunction
bool Function VisitFor(Actor akDebtor, string asCreditor, int aiOwed) global
	Return false
EndFunction
