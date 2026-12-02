Scriptname MLWQ_PlayerAlias extends ReferenceAlias
{Player alias of the Quests quest: registers its events again on every game load.}

Event OnPlayerLoadGame()
	MLWQ_Main main = GetOwningQuest() as MLWQ_Main
	If main
		main.Register()
	EndIf
EndEvent
