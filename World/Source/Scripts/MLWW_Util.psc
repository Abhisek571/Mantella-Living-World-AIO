Scriptname MLWW_Util Hidden
{Shared helpers for Mantella Living World - World.}

string Function HUB_PLUGIN() global
	Return "Mantella Living World - Integration Hub.esp"
EndFunction

; The Integration Hub, or None when it is not installed.
MLW_Hub Function Hub() global
	If Game.GetModByName(HUB_PLUGIN()) == 255 && Game.GetLightModByName(HUB_PLUGIN()) == 65535  ; the Hub is a light plugin
		Return None
	EndIf
	Return Game.GetFormFromFile(0x000820, HUB_PLUGIN()) as MLW_Hub
EndFunction

Function Log(string asText) global
	MLW_Hub hub = Hub()
	If hub
		hub.Log("world", asText)
	EndIf
EndFunction

; Sends one event line to the running Mantella conversation and keeps the last ten for the troubleshooting report.
Function Send(string asSource, string asLine) global
	If asLine == ""
		Return
	EndIf
	int handle = ModEvent.Create("MantellaAddEvent")
	If handle
		ModEvent.PushString(handle, asLine)
		ModEvent.Send(handle)
	EndIf
	StorageUtil.StringListAdd(None, "MLWW_Sent", asSource + ": " + asLine)
	While StorageUtil.StringListCount(None, "MLWW_Sent") > 10
		StorageUtil.StringListRemoveAt(None, "MLWW_Sent", 0)
	EndWhile
	Log(asSource + ": " + asLine)
EndFunction

; A short HUD line for what an action did, unless "Action notifications" is off in the Hub's MCM (MLW_ActionHud; an
; older Hub without it counts as on). Same switch as the Hub's MLW_Notify.Hud, read here so World needs no new Hub script.
Function Hud(string asText) global
	If asText == ""
		Return
	EndIf
	GlobalVariable on = None
	If Hub()
		on = Game.GetFormFromFile(0x00080D, HUB_PLUGIN()) as GlobalVariable
	EndIf
	If !on || on.GetValueInt() != 0
		Debug.Notification(asText)
	EndIf
EndFunction

; What an action did: a HUD line (Hud) and the same news for the NPCs in the talk as an in-game event line, so they know
; whether it worked. asSource names the job in the troubleshooting report.
Function Result(string asSource, string asHud, string asFact) global
	Hud(asHud)
	Send(asSource, asFact)
EndFunction

; Tells Mantella an action that requires a response has finished.
Function ActionDone(string asIdentifier) global
	int handle = ModEvent.Create("Mantella_ActionResponseCompleted")
	If handle
		ModEvent.PushString(handle, asIdentifier)
		ModEvent.Send(handle)
	EndIf
EndFunction

; Upper-case hex of the low aiDigits digits, zero padded.
string Function Hex(int aiValue, int aiDigits) global
	string digits = "0123456789ABCDEF"
	string out = ""
	int v = aiValue
	int i = 0
	While i < aiDigits
		out = StringUtil.GetNthChar(digits, Math.LogicalAnd(v, 0xF)) + out
		v = Math.RightShift(v, 4)
		i += 1
	EndWhile
	Return out
EndFunction

; The base id Mantella uses for an NPC (last six hex digits of the base form), as in npc/<baseid>.json.
string Function BaseId(Actor akActor) global
	; GetActorBase like the Hub: a leveled NPC's leveled base is a temporary form shared by unrelated people
	Return Hex(akActor.GetActorBase().GetFormID(), 6)
EndFunction

; npc/<baseid>.json is shared by NPCs of different plugins whose base ids end in the same digits. The Integration Hub
; gives it to the one in the talk ("base_full"): true when that is another NPC than akActor.
bool Function FileIsOthers(Actor akActor, string asPath) global
	string owner = JsonUtil.GetStringValue(asPath, "base_full")
	Return owner != "" && owner != Hex(akActor.GetActorBase().GetFormID(), 8)
EndFunction

string Function Replace(string asText, string asFind, string asWith) global
	int flen = StringUtil.GetLength(asFind)
	If flen == 0
		Return asText
	EndIf
	string out = ""
	string rest = asText
	int at = StringUtil.Find(rest, asFind)
	While at >= 0
		If at > 0
			out += StringUtil.Substring(rest, 0, at)
		EndIf
		out += asWith
		If at + flen >= StringUtil.GetLength(rest)
			rest = ""
			at = -1
		Else
			rest = StringUtil.Substring(rest, at + flen)
			at = StringUtil.Find(rest, asFind)
		EndIf
	EndWhile
	Return out + rest
EndFunction

; A JSON string literal, quotes included.
string Function Quote(string asText) global
	Return "\"" + Replace(Replace(asText, "\\", "\\\\"), "\"", "\\\"") + "\""
EndFunction

; A JSON array of strings.
string Function QuoteAll(string[] akItems) global
	string out = "["
	int i = 0
	While akItems && i < akItems.Length
		If i > 0
			out += ","
		EndIf
		out += Quote(akItems[i])
		i += 1
	EndWhile
	Return out + "]"
EndFunction

; World's player switches: int keys in MantellaLivingWorld/world_settings.json (JsonUtil keeps them under "int").
; A missing key or file is on, so the shipped behaviour needs no file.
bool Function SettingOn(string asKey) global
	Return JsonUtil.GetIntValue("MantellaLivingWorld/world_settings.json", asKey, 1) != 0
EndFunction

; A switch the Integration Hub's Annoyances page keeps in its bridge file (MantellaLivingWorld/annoyances.json, int map,
; 0 = off; a missing key or file is on). Read as a file: World needs no Hub script for it.
bool Function HubSwitchOn(string asKey) global
	Return JsonUtil.GetIntValue("MantellaLivingWorld/annoyances.json", asKey, 1) != 0
EndFunction

string Function PlayerName() global
	Return Game.GetPlayer().GetDisplayName()
EndFunction

; Today as a whole game day.
int Function Today() global
	Return Utility.GetCurrentGameTime() as int
EndFunction

; ---------------------------------------------------------------------------
; Thalmor
; ---------------------------------------------------------------------------

; In the Thalmor (ThalmorFaction, Skyrim.esm 0x039F26).
bool Function IsThalmor(Actor akActor) global
	Faction thalmor = Game.GetFormFromFile(0x039F26, "Skyrim.esm") as Faction
	Return akActor && thalmor && akActor.IsInFaction(thalmor)
EndFunction

; Thalmor, or the Imperial Legion (CWImperialFaction, Skyrim.esm 0x02BF9A): company that minds harm to a Thalmor.
bool Function SidesWithThalmor(Actor akActor) global
	Faction legion = Game.GetFormFromFile(0x02BF9A, "Skyrim.esm") as Faction
	Return IsThalmor(akActor) || (akActor && legion && akActor.IsInFaction(legion))
EndFunction

; In one of the big walled cities (LocTypeCity: Whiterun, Solitude, Windhelm, Markarth, Riften), inside a building too.
bool Function InCity(Location akLocation) global
	Keyword city = Game.GetFormFromFile(0x013168, "Skyrim.esm") as Keyword
	Location here = akLocation
	int depth = 0
	While here && city && depth < 8
		If here.HasKeyword(city)
			Return true
		EndIf
		here = PO3_SKSEFunctions.GetParentLocation(here)
		depth += 1
	EndWhile
	Return false
EndFunction

; The city, town or settlement (LocTypeCity, LocTypeTown, LocTypeSettlement) akLocation lies in, itself included; None
; in the wilds.
Location Function TownOf(Location akLocation) global
	Keyword city = Game.GetFormFromFile(0x013168, "Skyrim.esm") as Keyword
	Keyword town = Game.GetFormFromFile(0x013166, "Skyrim.esm") as Keyword
	Keyword settlement = Game.GetFormFromFile(0x013167, "Skyrim.esm") as Keyword
	Location here = akLocation
	int depth = 0
	While here && depth < 8
		If here.HasKeyword(city) || here.HasKeyword(town) || here.HasKeyword(settlement)
			Return here
		EndIf
		here = PO3_SKSEFunctions.GetParentLocation(here)
		depth += 1
	EndWhile
	Return None
EndFunction

; A werewolf (WerewolfBeastRace) or a vampire lord (DLC1VampireBeastRace).
bool Function InBeastForm(Actor akActor) global
	Race r = akActor.GetRace()
	Return r && (r == Game.GetFormFromFile(0x0CDD84, "Skyrim.esm") as Race || r == Game.GetFormFromFile(0x00283A, "Dawnguard.esm") as Race)
EndFunction

; ---------------------------------------------------------------------------
; Gifts and goods
; ---------------------------------------------------------------------------

; The item in akIn whose name is exactly asName (any case), or None.
Form Function FindNamed(ObjectReference akIn, string asName) global
	If !akIn || asName == ""
		Return None
	EndIf
	Form[] forms = akIn.GetContainerForms()
	int i = 0
	While forms && i < forms.Length && i < 300
		If forms[i] && forms[i].GetName() == asName  ; Papyrus compares strings without case
			Return forms[i]
		EndIf
		i += 1
	EndWhile
	Return None
EndFunction

; Whether akItem suits akNpc's trade: a lookup table of vanilla job factions (Skyrim.esm) and the vendor keywords of
; the goods they work with (four slots per job, 0 for none): ingots to a smith, a soul gem to a court wizard.
bool Function SuitsTrade(Actor akNpc, Form akItem) global
	If !akNpc || !akItem
		Return false
	EndIf
	int[] jobs = new int[7]
	int[] goods = new int[28]
	jobs[0] = 0x05091D    ; JobBlacksmithFaction
	goods[0] = 0x0914EC   ; VendorItemOreIngot
	goods[1] = 0x08F958   ; VendorItemWeapon
	goods[2] = 0x08F959   ; VendorItemArmor
	goods[3] = 0x0914EE   ; VendorItemTool
	jobs[1] = 0x05091C    ; JobApothecaryFaction
	goods[4] = 0x08CDEB   ; VendorItemIngredient
	goods[5] = 0x08CDEC   ; VendorItemPotion
	goods[6] = 0x08CDED   ; VendorItemPoison
	jobs[2] = 0x05091B    ; JobInnkeeperFaction
	goods[8] = 0x08CDEA   ; VendorItemFood
	goods[9] = 0x0A0E56   ; VendorItemFoodRaw
	jobs[3] = 0x05091E    ; JobCourtWizardFaction
	goods[12] = 0x0937A3  ; VendorItemSoulGem
	goods[13] = 0x0937A5  ; VendorItemSpellTome
	goods[14] = 0x0937A4  ; VendorItemStaff
	goods[15] = 0x0A0E57  ; VendorItemScroll
	jobs[4] = 0x050921    ; JobSpellFaction (spell merchants): as the court wizard
	goods[16] = 0x0937A3
	goods[17] = 0x0937A5
	goods[18] = 0x0937A4
	goods[19] = 0x0A0E57
	jobs[5] = 0x0806A9    ; JobJewelerFaction
	goods[20] = 0x0914ED  ; VendorItemGem
	goods[21] = 0x08F95A  ; VendorItemJewelry
	jobs[6] = 0x0806A8    ; JobTailorFaction
	goods[24] = 0x08F95B  ; VendorItemClothing
	goods[25] = 0x0914EA  ; VendorItemAnimalHide
	int job = 0
	While job < jobs.Length
		Faction trade = Game.GetFormFromFile(jobs[job], "Skyrim.esm") as Faction
		If trade && akNpc.IsInFaction(trade) && HasAnyKeyword(akItem, goods, job * 4)
			Return true
		EndIf
		job += 1
	EndWhile
	Return false
EndFunction

; Whether akItem has one of the four keywords (Skyrim.esm form ids, 0 for none) from akIds[aiFrom].
bool Function HasAnyKeyword(Form akItem, int[] akIds, int aiFrom) global
	int i = aiFrom
	While i < aiFrom + 4
		If akIds[i] != 0
			Keyword kw = Game.GetFormFromFile(akIds[i], "Skyrim.esm") as Keyword
			If kw && akItem.HasKeyword(kw)
				Return true
			EndIf
		EndIf
		i += 1
	EndWhile
	Return false
EndFunction

; Weapons, armour and jewellery: what someone can be seen wearing or carrying.
bool Function Wearable(Form akItem) global
	Return akItem as Weapon || akItem as Armor
EndFunction

; Keeps a wearable akItem at the end of the list asKey on akOwner (the last 10), with a told state of 0 beside it in
; asKey + "Use" (MLWW_Personal.GiftInUse / GotInUse).
Function KeepItem(Form akOwner, string asKey, Form akItem) global
	If !akOwner || !Wearable(akItem)
		Return
	EndIf
	int at = StorageUtil.FormListFind(akOwner, asKey, akItem)
	If at >= 0
		StorageUtil.FormListRemoveAt(akOwner, asKey, at)
		StorageUtil.IntListRemoveAt(akOwner, asKey + "Use", at)
	EndIf
	StorageUtil.FormListAdd(akOwner, asKey, akItem)
	StorageUtil.IntListAdd(akOwner, asKey + "Use", 0)
	While StorageUtil.FormListCount(akOwner, asKey) > 10
		StorageUtil.FormListRemoveAt(akOwner, asKey, 0)
		StorageUtil.IntListRemoveAt(akOwner, asKey + "Use", 0)
	EndWhile
EndFunction

; Harm the player did to a Thalmor, as one clause for a fact line: "the victim was Thalmor", plus "folk here do not much
; care" outside the big walled cities when neither akNpc nor anyone in the running talk is Thalmor or Legion (ordinary
; Nords and village folk have no love for the Thalmor and their Talos ban). Only words: bounties stay the game's.
string Function ThalmorClause(Actor akNpc) global
	If InCity(Game.GetPlayer().GetCurrentLocation()) || SidesWithThalmor(akNpc)
		Return "the victim was Thalmor"
	EndIf
	MantellaConversation talk = Game.GetFormFromFile(0x03D41A, "Mantella.esp") as MantellaConversation
	If talk && talk.IsRunning()
		int i = talk.CountActorsInConversation()
		While i > 0
			i -= 1
			If SidesWithThalmor(talk.GetActorInConversationByIndex(i))
				Return "the victim was Thalmor"
			EndIf
		EndWhile
	EndIf
	Return "the victim was Thalmor, and folk here do not much care"
EndFunction
