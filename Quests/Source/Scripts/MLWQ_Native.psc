Scriptname MLWQ_Native Hidden
{Native functions from Quests' SKSE plugin (MLWQ_Lines.dll).}

; The dialogue lines the player could pick with this NPC right now (top-level player dialogue of running quests whose
; conditions pass with the NPC as speaker and the player as target), as a JSON array:
; [{"n":1,"id":"0001A2B3","prompt":"...","response":"...","quest":"MQ101","quest_name":"...","quest_type":"Main Quest",
;   "kind":"quest|other|service","say_once":false,"continues":false}]
; Service lines (trade, rooms, training, goodbye) only while MLWQ_AllowService is on. "[]" for children and the dead.
string Function GetAvailableLines(Actor akNpc) global native

; Lists the NPC's lines into StorageUtilData/MantellaLivingWorld/quest_lines.json for Mantella's side; returns how many.
int Function RefreshLines(Actor akNpc) global native

; The info form id of line number aiNumber (1 = first) of the NPC's last list; 0 when there is no such line.
int Function ListedLine(Actor akNpc, int aiNumber) global native

; What the player would say for this info (its topic's text).
string Function LinePrompt(int aiInfo) global native

; The info belongs to a quest with a journal type, so firing it may move that quest on.
bool Function IsQuestLine(int aiInfo) global native

; Fires the info as if the NPC had just said it in the dialogue menu: its begin fragment now, its end fragment a second
; later, a Say Once info marked as said. False (nothing happens) unless it is one of the NPC's available lines now.
bool Function FireLine(Actor akNpc, int aiInfo) global native

; How many journal facts went into quest_lines.json with the NPC's last list: shown objectives that point at the
; NPC, and the shown objectives of a quest the NPC travels with the player in.
int Function FactCount(Actor akNpc) global native

; What went into and out of the player's inventory since the last fired line, and stops watching:
; [0] received ("Golden Claw, 500 Gold"), [1] gave; each "" when nothing moved that way.
string[] Function TakeOutcome() global native
