Scriptname MLWT_PlayerAlias extends ReferenceAlias
{Player alias of the Touch quest: re-registers its events on every game load (saves made before the quest existed
never ran OnInit again), and lets the consent rules forget the refusals Awwww dropped with the load.}

Event OnPlayerLoadGame()
	MLWT_Touch touch = GetOwningQuest() as MLWT_Touch
	If touch
		touch.Register()
	EndIf
	MLWT_Consent consent = GetOwningQuest() as MLWT_Consent
	If consent
		consent.Register()
	EndIf
EndEvent
