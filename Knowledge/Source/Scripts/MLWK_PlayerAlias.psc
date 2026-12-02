Scriptname MLWK_PlayerAlias extends ReferenceAlias
{Player alias of the Knowledge map quest: re-registers its events on every game load, and notes the places the
player's teammates go with the player (MLWK_Checks.NoteVisits) a few seconds after each location change, once
followers who came through the door with the player have arrived.}

float Property VISIT_DELAY = 6.0 AutoReadOnly

Event OnPlayerLoadGame()
	MLWK_Map map = GetOwningQuest() as MLWK_Map
	If map
		map.Register()
	EndIf
	MLWK_Checks checks = GetOwningQuest() as MLWK_Checks
	If checks
		checks.Register()
	EndIf
EndEvent

Event OnLocationChange(Location akOldLoc, Location akNewLoc)
	If akNewLoc
		RegisterForSingleUpdate(VISIT_DELAY)  ; a quick run through several places notes only where the player stays
	EndIf
EndEvent

Event OnUpdate()
	MLWK_Checks checks = GetOwningQuest() as MLWK_Checks
	If checks
		checks.NoteVisits(Game.GetPlayer().GetCurrentLocation())
	EndIf
EndEvent
