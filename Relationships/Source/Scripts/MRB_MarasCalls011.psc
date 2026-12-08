Scriptname MRB_MarasCalls011 Hidden
{The M.A.R.A.S calls that changed in 2.x or are gone from it, as 0.11.1 declares them. Only called on 0.11.1.}

Function Promote(Actor akNpc, string asStatus) global
	MARAS.PromoteNPCToStatus(akNpc, asStatus)
EndFunction

Function SetScore(Actor akNpc, int aiScore) global
	MARAS.SetPermanentAffection(akNpc, aiScore)
EndFunction

; MARAS's native proposal chance, 0.0-1.0, with no intimacy adjustment. 2.x no longer has it.
float Function Chance(Actor akNpc) global
	Return MARAS.CalculateMarriageSuccessChance(akNpc, 0.0, Game.QueryStat("Most Gold Carried"), Game.QueryStat("Houses Owned"), \
		Game.QueryStat("Horses Owned"), Game.QueryStat("Quests Completed"), Game.QueryStat("Dungeons Cleared"), \
		Game.QueryStat("Dragon Souls Collected"), StorageUtil.GetIntValue(None, "PlayerKiller") == 1)
EndFunction
