Scriptname MLW_Annoyances Hidden
{Mantella Living World - Integration Hub: the MCM's Annoyances page. Nine group switches (Hub globals 0x811-0x817, then
0x819-0x81A for Gossip and reputation and Grudges; on = the behaviour is allowed) each set the fine switches the modules
already read. Rows() is the one table to edit. Gossip and reputation off still lets a witness react to a killing they
just watched. Grudges off only stops lines being brought up (the worst wrong, a broken promise, kin's grief, a hit,
theft, waking or a taken bed); what NPCs remember is kept. With Losing favour off (the default) the Hub sends a
follower's leave only when the player asked for it.

A row's switch is written when its group is ticked or unticked in the MCM. After a loading screen only what is not in
step yet is written: a switch of a module installed later, or one whose module was missing when the group changed.
A group that stays on never turns a switch back on that the player turned off elsewhere (OStim's MCM, the Module
switches page), and "on" never lowers a number switch the player raised (innkeeper nights).
A module that is not installed is skipped; no module learns about the Hub. Consent prompts, the child check and the
Yes/No before paying or borrowing are not in any group.

The same groups are on the Annoyances page in Mantella's Living World tab, which writes CHOICE_FILE() (see SyncChoice).
The last change wins, there or in the MCM.}

string Function HUB_PLUGIN() global
	Return "Mantella Living World - Integration Hub.esp"
EndFunction

; The first group's global; groups 0-6 are FIRST_GLOBAL + i, in the order of Groups().
int Function FIRST_GLOBAL() global
	Return 0x000811
EndFunction

; 0x818 was already MLW_Chattiness, so the groups added later (7 on) are LATER_GLOBAL + (i - 7).
int Function LATER_GLOBAL() global
	Return 0x000819
EndFunction

int Function FIRST_GROUPS() global
	Return 7
EndFunction

int Function GroupFormId(int aiGroup) global
	If aiGroup < FIRST_GROUPS()
		Return FIRST_GLOBAL() + aiGroup
	EndIf
	Return LATER_GLOBAL() + aiGroup - FIRST_GROUPS()
EndFunction

; The web page's choice: {"int": {"<group>": 1 or 0}, "string": {"changed": "<stamp>", "changed_by": "page" or "mcm"}}.
string Function CHOICE_FILE() global
	Return "MantellaLivingWorld/annoyance_groups.json"
EndFunction

; "name|MCM label", in the order of their globals (the MCM page shows them in its own order).
string[] Function Groups() global
	string[] groups = new string[9]
	groups[0] = "walkups|NPCs start talking to you"
	groups[1] = "followers|Follower remarks and party banter"
	groups[2] = "scenes|Scene interruptions"
	groups[3] = "favour|Losing favour"
	groups[4] = "money|Money and bounties"
	groups[5] = "reminders|Reminders and repeated remarks"
	groups[6] = "hearing|Talk limits"
	groups[7] = "gossip|Gossip and reputation"
	groups[8] = "grudges|Grudges"
	Return groups
EndFunction

; The lookup table: "group|kind|plugin|where|switch|on value|0". Off is always 0. The last column only stands on a
; switch its module ships off: an allowed group turns it on (ApplyRow).
;   global: where = the global's FormID (hex) in plugin
;   json:   where = the module's own PapyrusUtil file; plugin = the module, which must be loaded
;   hub:    where = the Hub's bridge file read by Mantella's side and the Hub server (plugin "-"): off writes 0, on
;           removes the key so Mantella's own setting is in charge again
string[] Function Rows() global
	string W = "Mantella Living World - World.esp"
	string R = "Mantella Living World - Relationships.esp"
	string O = "Mantella Living World - OStim Expansion.esp"
	string Q = "Mantella Living World - Quests.esp"
	string T = "Mantella Living World - Touch.esp"
	string S = "Mantella Living World - Survival.esp|MantellaLivingWorld/survival_settings.json"
	string F = "Mantella Living World - Followers.esp|MantellaLivingWorld/followers_settings.json"
	string M = "Mantella Living World - Missives.esp|MantellaLivingWorld/missives_settings.json"
	string WJ = "Mantella Living World - World.esp|MantellaLivingWorld/world_settings.json"
	string A = "Mantella Living World - Arousal.esp|MantellaOSLA/settings.json"
	string H = "-|MantellaLivingWorld/annoyances.json"
	string TJ = "Mantella Living World - Touch.esp|MantellaLivingWorld/touch_settings.json"
	string RJ = "Mantella Living World - Relationships.esp|MantellaLivingWorld/relationships_settings.json"
	string[] rows = new string[64]
	rows[0] = "walkups|global|" + W + "|812|MLWW_InitiativeOn|1"
	rows[1] = "walkups|json|" + S + "|woke_together|1"
	rows[2] = "walkups|json|" + S + "|critical_warning|1"
	rows[3] = "walkups|global|" + R + "|805|MRB_AfterSceneTalk|1"
	rows[4] = "followers|global|" + W + "|810|MLWW_BanterOn|1"
	rows[5] = "followers|json|" + F + "|waited|1"
	rows[6] = "followers|json|" + F + "|habits|1"
	rows[7] = "followers|json|" + M + "|follower_jobs|1"
	rows[8] = "followers|json|" + S + "|night_watch|1"
	rows[9] = "followers|hub|" + H + "|group_followers|1"
	rows[10] = "followers|global|" + Q + "|816|MLWQ_FollowerObjective|1"
	rows[11] = "scenes|global|" + O + "|814|MAE_Onlookers|1"
	rows[12] = "scenes|global|" + O + "|813|MAE_PartnerPace|1"
	rows[13] = "scenes|global|" + O + "|802|MAE_BystanderComments|1"
	rows[14] = "scenes|global|" + O + "|815|MAE_PartnerPlace|1"
	rows[15] = "scenes|json|" + A + "|mood_blockers|1"
	rows[16] = "scenes|json|" + A + "|couple_glances|1"
	rows[17] = "favour|global|" + R + "|808|MRB_StandingDown|1|0"
	rows[18] = "favour|global|" + R + "|803|MRB_Losses|1|0"
	rows[19] = "favour|global|" + T + "|801|MLWT_PartnerSees|1"
	rows[20] = "money|json|" + WJ + "|loan_collect|1"
	rows[21] = "reminders|json|" + WJ + "|undress_line|1"
	rows[22] = "reminders|json|" + WJ + "|onlooker_remarks|1"
	rows[23] = "reminders|json|" + A + "|seen_undressed|1"
	rows[24] = "reminders|json|" + M + "|carry_count|1"
	rows[25] = "reminders|json|" + S + "|innkeeper_nights|3"
	rows[26] = "reminders|global|" + Q + "|815|MLWQ_GreetingFollowUp|1"
	rows[27] = "reminders|hub|" + H + "|talked_often|1"
	rows[28] = "hearing|hub|" + H + "|group_earshot|1"
	rows[29] = "hearing|global|" + Q + "|814|MLWQ_PrivateGuild|1"
	rows[30] = "hearing|hub|" + H + "|stranger_names|1"
	rows[31] = "hearing|hub|" + H + "|combat_short_replies|1"
	rows[32] = "scenes|json|" + TJ + "|touch_consent|1"
	rows[33] = "scenes|json|" + TJ + "|touch_busy|1"
	rows[34] = "scenes|json|" + TJ + "|touch_privacy|1"
	rows[35] = "scenes|json|" + TJ + "|touch_escalation|1"
	rows[36] = "scenes|json|" + TJ + "|touch_retry|1"
	rows[37] = "scenes|json|" + TJ + "|touch_preferences|1"
	rows[38] = "favour|json|" + TJ + "|touch_upset|1"
	rows[39] = "hearing|json|" + TJ + "|touch_earshot|1"
	rows[40] = "gossip|hub|" + H + "|gossip_news|1"
	rows[41] = "gossip|hub|" + H + "|reputation_line|1"
	rows[42] = "gossip|json|" + S + "|vampire_seen|1"
	rows[43] = "gossip|hub|" + H + "|strangeness|1"
	rows[44] = "grudges|hub|" + H + "|broken_promises|1"
	rows[45] = "grudges|hub|" + H + "|grudges|1"
	rows[46] = "grudges|json|" + WJ + "|personal_lines|1"
	rows[47] = "grudges|json|" + RJ + "|family_grief|1"
	rows[48] = "grudges|json|" + S + "|bed_owner|1"
	rows[49] = "favour|json|" + F + "|own_leave|1"
	rows[50] = "money|json|" + WJ + "|crime_report|1"
	rows[51] = "money|hub|" + H + "|debt_lines|1"
	rows[52] = "reminders|json|" + S + "|condition_lines|1"
	rows[53] = "reminders|hub|" + H + "|intimacy_lines|1"
	rows[54] = "reminders|json|" + WJ + "|meeting_changes|1"
	rows[55] = "followers|json|" + S + "|follower_needs|1"
	Return rows
EndFunction

; ---------------------------------------------------------------------------
; Apply
; ---------------------------------------------------------------------------

; After every loading screen (MLW_Setup.Sync), when the MCM opens or closes and on each toggle. First takes the web
; page's choice (SyncChoice); then does nothing while the group switches and the number of loaded plugins are as they
; were the last time.
Function ApplyAll() global
	SyncChoice()
	string fingerprint = Fingerprint()
	If fingerprint == StorageUtil.GetStringValue(None, "MLW_AnnoyPrint")
		Return
	EndIf
	string[] groups = Groups()
	string[] rows = Rows()
	int i = 0
	While i < groups.Length
		string[] group = StringUtil.Split(groups[i], "|")
		ApplyGroup(group[0], GroupState(i), rows)
		i += 1
	EndWhile
	StorageUtil.SetStringValue(None, "MLW_AnnoyPrint", fingerprint)
EndFunction

; ---------------------------------------------------------------------------
; The web page's choice (CHOICE_FILE)
; ---------------------------------------------------------------------------

; The file always holds the latest choice, made on the page or in the MCM. The page writes every group with a new
; "changed" stamp; MLW_AnnoyStamp is the stamp this save last took or wrote. Group by group:
;   - a stamp this save has not taken yet is a page change made since: its value goes into the global, unless the group
;     was changed in the game since the last apply (an MCM toggle applies at once, so that change is the newer one);
;   - a global that differs from the file afterwards (an MCM toggle, a console SetGlobal, the first run with no file) is
;     written back, so a stale file can never flip it back. An MCM toggle gets a new stamp, so other saves take it up
;     too; a plain catch-up keeps the stamp and changes no other save.
Function SyncChoice() global
	string file = CHOICE_FILE()
	Fresh(file)
	string stamp = JsonUtil.GetStringValue(file, "changed", "")
	bool pageNewer = stamp != "" && stamp != StorageUtil.GetStringValue(None, "MLW_AnnoyStamp")
	string[] groups = Groups()
	bool changedInGame = false
	bool differs = false
	int i = 0
	While i < groups.Length
		string[] group = StringUtil.Split(groups[i], "|")
		int groupState = GroupState(i)
		If groupState >= 0
			bool inFile = JsonUtil.HasIntValue(file, group[0])
			int fileState = (JsonUtil.GetIntValue(file, group[0], 1) != 0) as int
			If ChangedInGame(group[0], groupState)
				changedInGame = true
			ElseIf pageNewer && inFile && fileState != groupState
				groupState = SetGroup(i, fileState)
			EndIf
			If !inFile || fileState != groupState
				differs = true
			EndIf
		EndIf
		i += 1
	EndWhile
	If pageNewer
		StorageUtil.SetStringValue(None, "MLW_AnnoyStamp", stamp)
		Log("took the Annoyances page's choice")
	EndIf
	If differs
		WriteChoice(changedInGame)
	EndIf
EndFunction

; Every group's global into the file; abNewStamp marks it as a change made in the game (the MCM).
Function WriteChoice(bool abNewStamp) global
	string file = CHOICE_FILE()
	string[] groups = Groups()
	int i = 0
	While i < groups.Length
		string[] group = StringUtil.Split(groups[i], "|")
		int groupState = GroupState(i)
		If groupState >= 0
			JsonUtil.SetIntValue(file, group[0], groupState)
		EndIf
		i += 1
	EndWhile
	If abNewStamp
		string stamp = "mcm-" + Utility.RandomInt(0, 999999) + "-" + Utility.RandomInt(0, 999999)
		JsonUtil.SetStringValue(file, "changed", stamp)
		JsonUtil.SetStringValue(file, "changed_by", "mcm")
		StorageUtil.SetStringValue(None, "MLW_AnnoyStamp", stamp)
	EndIf
	JsonUtil.Save(file)
EndFunction

; The group's global differs from the state last applied (ApplyGroup): changed in the game since.
bool Function ChangedInGame(string asGroup, int aiState) global
	string groupKey = "MLW_AnnoyGroup_" + asGroup
	Return StorageUtil.HasIntValue(None, groupKey) && StorageUtil.GetIntValue(None, groupKey) != aiState
EndFunction

; Sets a group's global (the caller has checked it exists); returns the new state.
int Function SetGroup(int aiGroup, int aiState) global
	GroupGlobal(aiGroup).SetValueInt(aiState)
	Return aiState
EndFunction

GlobalVariable Function GroupGlobal(int aiGroup) global
	Return Game.GetFormFromFile(GroupFormId(aiGroup), HUB_PLUGIN()) as GlobalVariable
EndFunction

; 1 on, 0 off, -1 when the group's global cannot be found.
int Function GroupState(int aiGroup) global
	GlobalVariable setting = GroupGlobal(aiGroup)
	If !setting
		Return -1
	EndIf
	Return (setting.GetValueInt() != 0) as int
EndFunction

; Raised when Rows() or ApplyRow() change what a save already in step must get: every save then applies once more.
int Function TABLE_VERSION() global
	Return 2
EndFunction

string Function Fingerprint() global
	string print = TABLE_VERSION() + "/" + Game.GetModCount() + "." + Game.GetLightModCount() + ":"
	int count = Groups().Length
	int i = 0
	While i < count
		print += GroupState(i)
		i += 1
	EndWhile
	Return print
EndFunction

; A group the player just changed writes all of its switches; otherwise only the ones not in step yet.
Function ApplyGroup(string asGroup, int aiState, string[] akRows) global
	If aiState < 0
		Return
	EndIf
	bool changed = ChangedInGame(asGroup, aiState)
	StorageUtil.SetIntValue(None, "MLW_AnnoyGroup_" + asGroup, aiState)
	If changed
		Log("group " + asGroup + " set to " + aiState)
	EndIf
	int i = 0
	While i < akRows.Length && akRows[i] != ""
		string[] row = StringUtil.Split(akRows[i], "|")
		If row[0] == asGroup
			ApplyRow(row, aiState, changed)
		EndIf
		i += 1
	EndWhile
EndFunction

Function ApplyRow(string[] akRow, int aiState, bool abChanged) global
	If !PluginLoaded(akRow[2])
		Return  ; not installed: picked up after a later load
	EndIf
	string doneKey = "MLW_AnnoySwitch_" + akRow[4]
	bool known = StorageUtil.HasIntValue(None, doneKey)
	bool shipsOff = akRow.Length > 6 && akRow[6] == "0"
	int done = aiState
	If shipsOff && aiState == 1
		done = 2  ; saves from before 1.4.1 hold 1 here without the switch ever written
	EndIf
	If !abChanged
		If known && StorageUtil.GetIntValue(None, doneKey) == done
			Return
		EndIf
		If !known && aiState == 1 && !shipsOff
			StorageUtil.SetIntValue(None, doneKey, 1)  ; an allowed group leaves the module's own value as it is
			Return
		EndIf
	EndIf
	If WriteSwitch(akRow, aiState)
		StorageUtil.SetIntValue(None, doneKey, done)
	EndIf
EndFunction

bool Function WriteSwitch(string[] akRow, int aiState) global
	string kind = akRow[1]
	If kind == "global"
		Return WriteGlobal(akRow[2], HexToInt(akRow[3]), aiState, akRow[5] as int)
	ElseIf kind == "json"
		Return WriteJson(akRow[3], akRow[4], aiState, akRow[5] as int)
	ElseIf kind == "hub"
		Return WriteHub(akRow[3], akRow[4], aiState)
	EndIf
	Return false
EndFunction

bool Function WriteGlobal(string asPlugin, int aiFormId, int aiState, int aiOn) global
	GlobalVariable setting = Game.GetFormFromFile(aiFormId, asPlugin) as GlobalVariable
	If !setting
		Return false
	EndIf
	If aiState == 0
		setting.SetValueInt(0)
	ElseIf setting.GetValueInt() == 0
		setting.SetValueInt(aiOn)
	EndIf
	Return true
EndFunction

; JsonUtil changes this one key and keeps the rest of the module's file.
bool Function WriteJson(string asFile, string asKey, int aiState, int aiOn) global
	Fresh(asFile)
	If aiState == 0
		JsonUtil.SetIntValue(asFile, asKey, 0)
	ElseIf JsonUtil.GetIntValue(asFile, asKey, aiOn) == 0
		JsonUtil.SetIntValue(asFile, asKey, aiOn)
	Else
		Return true  ; already on (missing = on)
	EndIf
	Return JsonUtil.Save(asFile)
EndFunction

bool Function WriteHub(string asFile, string asKey, int aiState) global
	Fresh(asFile)
	If aiState == 0
		JsonUtil.SetIntValue(asFile, asKey, 0)
	ElseIf JsonUtil.HasIntValue(asFile, asKey)
		JsonUtil.UnsetIntValue(asFile, asKey)
	Else
		Return true
	EndIf
	Return JsonUtil.Save(asFile)
EndFunction

; The Hub server writes some of these files too: drop PapyrusUtil's copy (when nothing in it waits to be saved) so the
; change is made to what is on disk now.
Function Fresh(string asFile) global
	If !JsonUtil.IsPendingSave(asFile)
		JsonUtil.Unload(asFile, false)
	EndIf
EndFunction

bool Function PluginLoaded(string asPlugin) global
	If asPlugin == "-"
		Return true
	EndIf
	Return Game.GetModByName(asPlugin) != 255 || Game.GetLightModByName(asPlugin) != 65535
EndFunction

int Function HexToInt(string asHex) global
	int value = 0
	int i = 0
	While i < StringUtil.GetLength(asHex)
		value = value * 16 + StringUtil.Find("0123456789ABCDEF", StringUtil.GetNthChar(asHex, i))
		i += 1
	EndWhile
	Return value
EndFunction

Function Log(string asText) global
	MLW_Hub hub = Game.GetFormFromFile(0x000820, HUB_PLUGIN()) as MLW_Hub
	If hub
		hub.Log("annoyances", asText)
	EndIf
EndFunction

; ---------------------------------------------------------------------------
; Status (MCM button)
; ---------------------------------------------------------------------------

; Per group: on, off or mixed (a switch changed by hand since), and how many of its switches have no module installed.
string Function StatusText() global
	string[] groups = Groups()
	string[] rows = Rows()
	string text = ""
	int i = 0
	While i < groups.Length
		string[] group = StringUtil.Split(groups[i], "|")
		text += group[1] + ": " + GroupStatus(group[0], GroupState(i), rows) + "\n"
		i += 1
	EndWhile
	Return text
EndFunction

string Function GroupStatus(string asGroup, int aiState, string[] akRows) global
	If aiState < 0
		Return "not found"
	EndIf
	int present = 0
	int matching = 0
	int missing = 0
	int i = 0
	While i < akRows.Length && akRows[i] != ""
		string[] row = StringUtil.Split(akRows[i], "|")
		If row[0] == asGroup
			If !PluginLoaded(row[2])
				missing += 1
			Else
				present += 1
				If (SwitchOn(row) as int) == aiState
					matching += 1
				EndIf
			EndIf
		EndIf
		i += 1
	EndWhile
	string text = "off"
	If aiState == 1
		text = "on"
	EndIf
	If matching < present
		text = "mixed (" + matching + " of " + present + " as the group says)"
	EndIf
	If missing > 0
		text += ", " + missing + " not installed"
	EndIf
	Return text
EndFunction

bool Function SwitchOn(string[] akRow) global
	string kind = akRow[1]
	If kind == "global"
		GlobalVariable setting = Game.GetFormFromFile(HexToInt(akRow[3]), akRow[2]) as GlobalVariable
		If !setting
			Return false
		EndIf
		Return setting.GetValueInt() != 0
	EndIf
	Fresh(akRow[3])
	Return JsonUtil.GetIntValue(akRow[3], akRow[4], 1) != 0
EndFunction
