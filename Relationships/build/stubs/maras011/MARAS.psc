Scriptname MARAS Hidden
; Compile stub of M.A.R.A.S 0.11.1: only what the main scripts call, as 0.11.1 declares them. The real script ships
; with M.A.R.A.S. Built against this, so the build does not depend on which M.A.R.A.S is installed.
bool Function PromoteNPCToStatus(Actor npc, string statusType) global native
Function SetPermanentAffection(Actor npc, int amount) global native
float Function CalculateMarriageSuccessChance(Actor npc, float intimacyAdjustment, float mostGold, float housesOwned, float horsesOwned, float questsCompleted, float dungeonsCleared, float dragonSoulsCollected, bool playerKiller) global native
int Function GetHierarchyRank(Actor npc) global native
Actor[] Function GetNPCsByStatus(string statusType) global native
string Function GetNpcCurrentTypeName(Actor npc, string type) global native
int Function GetNpcStatusEnum(Actor npc) global native
string Function GetNpcStatusName(Actor npc) global native
int Function GetPermanentAffection(Actor npc) global native
Actor[] Function GetPlayerHouseTenants(Location playerHouse) global native
int Function GetStatusCount(string statusType) global native
Location Function GetTenantHouse(Actor npc) global native
bool Function IsNPCStatus(Actor npc, string statusType) global native
