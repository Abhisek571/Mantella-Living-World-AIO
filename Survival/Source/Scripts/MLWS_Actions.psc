Scriptname MLWS_Actions extends MLWS_Job
{Mantella Living World - Survival: the four actions.
  ShareFood: party members only; one real item moves between the NPC and the player and the one who received it eats it.
  OfferFood: anyone outside the party, offered only while the player looks hungry (gate surv_offer, setting offer_food):
           the NPC hands over one food item of their own and the player eats it, as with ShareFood.
  EatThis: the player eats something the NPC gave them or from their own pack (ShareFood with direction player_eats;
           the separate EatThis action of the previous version is still handled for one version). Hunger is restored through SMI's API when
           SMI is on, otherwise the item is simply eaten.
  WarmYou: an NPC who really has a fire spell makes a show of flames (a vanilla shader, no damage) and SMI's cold need
           comes down. Refused without SMI.
Each refuses with an event line when it cannot apply. Every path tells Mantella the action is done.}

MLWS_Job Property Food Auto
MLWS_Job Property Condition Auto
MLWS_Facts Property Facts Auto  ; rewrites the NPC's facts after an action, so the running talk sees the change

string Property ACTION_SHARE = "mantella_mlws_share_food" AutoReadOnly
string Property ACTION_EAT = "mantella_mlws_eat_this" AutoReadOnly
string Property ACTION_WARM = "mantella_mlws_warm_you" AutoReadOnly
string Property ACTION_OFFER = "mantella_mlws_offer_food" AutoReadOnly
string Property ADVANCED = "MantellaConversation_Advanced_Action_" AutoReadOnly
string Property LEGACY = "MantellaConversation_Action_" AutoReadOnly
float Property FOOD_COOLDOWN = 0.02 AutoReadOnly   ; half an hour of game time
float Property WARM_COOLDOWN = 0.1 AutoReadOnly
int Property HUNGER_SEEN = 3 AutoReadOnly          ; the hunger stage anyone sees (MLWS_Condition NeedFact)

Function Register()
	RegisterForModEvent(ADVANCED + ACTION_SHARE, "OnShareAdvanced")
	RegisterForModEvent(LEGACY + ACTION_SHARE, "OnShareLegacy")
	; the separate EatThis action of an earlier version (now ShareFood with direction player_eats) is still answered for
	; one version, so a stale action file or a talk running across the update does not wait for a reply that never comes
	RegisterForModEvent(ADVANCED + ACTION_EAT, "OnEatAdvanced")
	RegisterForModEvent(LEGACY + ACTION_EAT, "OnEatLegacy")
	RegisterForModEvent(ADVANCED + ACTION_WARM, "OnWarmAdvanced")
	RegisterForModEvent(LEGACY + ACTION_WARM, "OnWarmLegacy")
	RegisterForModEvent(ADVANCED + ACTION_OFFER, "OnOfferAdvanced")
	RegisterForModEvent(LEGACY + ACTION_OFFER, "OnOfferLegacy")
EndFunction

Event OnShareAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	string direction = SKSE_HTTP.getString(aiArguments, "direction", "npc_gives")
	If direction == "player_eats"
		MLWS_Util.Send(EatThis(akSpeaker as Actor))
	Else
		MLWS_Util.Send(ShareFood(akSpeaker as Actor, direction))
	EndIf
	MLWS_Util.ActionDone(ACTION_SHARE)
	WriteFactsAfter(akSpeaker as Actor)  ; after the reply is on its way, not before
EndEvent

; The NPC's facts again after an action, so the running talk sees the change; after ActionDone, so the reply is not held.
Function WriteFactsAfter(Actor akNpc)
	If akNpc && !akNpc.IsDead()
		Facts.Write(akNpc)
	EndIf
EndFunction

; Mantella sent no arguments: the NPC gives.
Event OnShareLegacy(Form akSpeaker)
	MLWS_Util.Send(ShareFood(akSpeaker as Actor, "npc_gives"))
	MLWS_Util.ActionDone(ACTION_SHARE)
	WriteFactsAfter(akSpeaker as Actor)
EndEvent

; The old EatThis action: the same as ShareFood with direction player_eats.
Event OnEatAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	MLWS_Util.Send(EatThis(akSpeaker as Actor))
	MLWS_Util.ActionDone(ACTION_EAT)
	WriteFactsAfter(akSpeaker as Actor)
EndEvent

Event OnEatLegacy(Form akSpeaker)
	MLWS_Util.Send(EatThis(akSpeaker as Actor))
	MLWS_Util.ActionDone(ACTION_EAT)
	WriteFactsAfter(akSpeaker as Actor)
EndEvent

Event OnWarmAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	MLWS_Util.Send(WarmYou(akSpeaker as Actor))
	MLWS_Util.ActionDone(ACTION_WARM)
	WriteFactsAfter(akSpeaker as Actor)
EndEvent

Event OnWarmLegacy(Form akSpeaker)
	MLWS_Util.Send(WarmYou(akSpeaker as Actor))
	MLWS_Util.ActionDone(ACTION_WARM)
	WriteFactsAfter(akSpeaker as Actor)
EndEvent

Event OnOfferAdvanced(Form akSpeaker, Form akConversation, int aiArguments)
	MLWS_Util.Send(OfferFood(akSpeaker as Actor))
	MLWS_Util.ActionDone(ACTION_OFFER)
	WriteFactsAfter(akSpeaker as Actor)
EndEvent

Event OnOfferLegacy(Form akSpeaker)
	MLWS_Util.Send(OfferFood(akSpeaker as Actor))
	MLWS_Util.ActionDone(ACTION_OFFER)
	WriteFactsAfter(akSpeaker as Actor)
EndEvent

; ---------------------------------------------------------------------------
; The actions: each returns the event line
; ---------------------------------------------------------------------------

string Function ShareFood(Actor akNpc, string asDirection)
	string player = MLWS_Util.PlayerName()
	If !Usable(akNpc)
		Return "Nobody could share food just now."
	EndIf
	string name = akNpc.GetDisplayName()
	If !MLWS_Util.IsParty(akNpc)
		Return name + " is not travelling with " + player + "."
	EndIf
	If SharedJustNow(akNpc)
		Return name + " shared food moments ago; nothing more changed hands."
	EndIf
	Actor giver = akNpc
	Actor taker = PlayerRef
	If asDirection == "player_gives"
		giver = PlayerRef
		taker = akNpc
	EndIf
	bool blood = MLWS_Util.IsVampire(taker)
	If blood && taker == PlayerRef && !KnowsPlayerVampire(akNpc)
		blood = false  ; a hidden vampire takes plain food like anyone; the event line is heard by the whole talk
	EndIf
	Form item = MLWS_Native.PickFood(giver, blood)
	If !item
		If blood
			Return giver.GetDisplayName() + " has no blood to give, and " + taker.GetDisplayName() + " has no use for anything else."
		EndIf
		Return giver.GetDisplayName() + " has no food to give."
	EndIf
	Return GiveFood(giver, taker, akNpc, item)
EndFunction

; One food item of the NPC's own to the hungry player, who eats it. The gate offers it only while the player looks hungry
; (WriteFacts); called anyway, it still checks.
string Function OfferFood(Actor akNpc)
	string player = MLWS_Util.PlayerName()
	If !Usable(akNpc)
		Return "Nobody could offer food just now."
	EndIf
	string name = akNpc.GetDisplayName()
	If MLWS_Util.IsVampire(PlayerRef) && KnowsPlayerVampire(akNpc)
		Return player + " has no need of food."  ; otherwise a hidden vampire eats like anyone
	EndIf
	If SharedJustNow(akNpc)
		Return name + " offered food moments ago; nothing more changed hands."
	EndIf
	int hunger = (Condition as MLWS_Condition).Stage(0)
	If hunger >= 0 && hunger < 2
		Return player + " is not hungry and took no food from " + name + "."
	EndIf
	Form item = MLWS_Native.PickFood(akNpc, false)
	If !item
		Return name + " has no food to give."
	EndIf
	Return GiveFood(akNpc, PlayerRef, akNpc, item)
EndFunction

bool Function SharedJustNow(Actor akNpc)
	Return Utility.GetCurrentGameTime() - StorageUtil.GetFloatValue(akNpc, "MLWS_SharedAt", -1000.0) < FOOD_COOLDOWN
EndFunction

; The item moves from giver to taker, who eats it; the NPC's cooldown starts. Returns the event line.
string Function GiveFood(Actor akGiver, Actor akTaker, Actor akNpc, Form akItem)
	string itemName = akItem.GetName()
	akGiver.RemoveItem(akItem, 1, true, akTaker)
	(Food as MLWS_Food).Record(akTaker, itemName, MLWS_Native.FoodFlags(akItem), true)  ; before the equip, so its event is known
	akTaker.EquipItem(akItem, false, true)
	StorageUtil.SetFloatValue(akNpc, "MLWS_SharedAt", Utility.GetCurrentGameTime())
	Return akGiver.GetDisplayName() + " gave " + itemName + " to " + akTaker.GetDisplayName() + ", who ate it."
EndFunction

string Function EatThis(Actor akNpc)
	string player = MLWS_Util.PlayerName()
	If !Usable(akNpc)
		Return "Nobody could hand over food just now."
	EndIf
	If !MLWS_Util.IsParty(akNpc)
		Return akNpc.GetDisplayName() + " is not travelling with " + player + "."
	EndIf
	If MLWS_Util.IsVampire(PlayerRef) && KnowsPlayerVampire(akNpc)
		Return player + " has no need of food."  ; otherwise a hidden vampire eats like anyone
	EndIf
	string name = akNpc.GetDisplayName()
	float now = Utility.GetCurrentGameTime()
	If SharedJustNow(akNpc)
		Return name + " shared food moments ago; " + player + " did not eat again."
	EndIf
	bool smi = MLWS_Util.SmiLoaded() && MLWS_Util.SurvivalOn()
	int hunger = (Condition as MLWS_Condition).Stage(0)  ; Survival Mode's own hunger, with or without SMI
	If hunger >= 0 && hunger < 2
		Return player + " is not hungry and did not eat."
	EndIf
	Actor giver = akNpc
	Form item = MLWS_Native.PickFood(akNpc, false)
	If !item
		giver = PlayerRef
		item = MLWS_Native.PickFood(PlayerRef, false)
	EndIf
	If !item
		Return "Neither " + name + " nor " + player + " has any food."
	EndIf
	string itemName = item.GetName()
	int flags = MLWS_Native.FoodFlags(item)
	(Food as MLWS_Food).Record(PlayerRef, itemName, flags, !smi)  ; before any equip, so its event is known
	If smi
		; Removed, not equipped: SMI would restore hunger for the same item a second time.
		giver.RemoveItem(item, 1, true)
		MLWS_SMI.RestoreHunger(MLWS_Util.SettingFloat("eat_this_hunger", 80.0))
	Else
		If giver != PlayerRef
			giver.RemoveItem(item, 1, true, PlayerRef)
		EndIf
		PlayerRef.EquipItem(item, false, true)
	EndIf
	StorageUtil.SetFloatValue(akNpc, "MLWS_SharedAt", now)
	Return player + " ate " + itemName + " at " + name + "'s urging."
EndFunction

string Function WarmYou(Actor akNpc)
	string player = MLWS_Util.PlayerName()
	If !Usable(akNpc)
		Return "Nobody could conjure warmth just now."
	EndIf
	string name = akNpc.GetDisplayName()
	If !MLWS_Native.KnowsFire(akNpc)
		Return name + " knows no fire spell and conjured no warmth."
	EndIf
	If !MLWS_Util.SmiLoaded() || !MLWS_Util.SurvivalOn()
		Return name + " conjured no warmth: it would change nothing here."
	EndIf
	If (Condition as MLWS_Condition).Stage(1) < 2
		Return player + " is not cold; " + name + " conjured no warmth."
	EndIf
	float now = Utility.GetCurrentGameTime()
	If now - StorageUtil.GetFloatValue(akNpc, "MLWS_WarmedAt", -1000.0) < WARM_COOLDOWN
		Return name + " warmed " + player + " moments ago and cannot do more yet."
	EndIf
	EffectShader flames = Game.GetFormFromFile(0x02ACD8, "Skyrim.esm") as EffectShader  ; FireCloakFXShader
	If flames
		flames.Play(akNpc, 4.0)
	EndIf
	MLWS_SMI.RestoreCold(MLWS_Util.SettingFloat("warm_you_cold", 150.0))
	StorageUtil.SetFloatValue(akNpc, "MLWS_WarmedAt", now)
	Return name + " conjured flames and warmed " + player + "."
EndFunction

; The same NPCs MLWS_Vampire tells: close party members and witnesses of a feeding. The event line is heard by the
; whole talk, so every NPC in it must know.
bool Function KnowsPlayerVampire(Actor akNpc)
	If !KnowsOne(akNpc)
		Return false
	EndIf
	If !MLWS_Util.PluginLoaded("Mantella.esp")
		Return true
	EndIf
	MantellaConversation talk = Game.GetFormFromFile(0x03D41A, "Mantella.esp") as MantellaConversation
	If !talk || !talk.IsRunning()
		Return true
	EndIf
	int i = talk.CountActorsInConversation()
	While i > 0
		i -= 1
		Actor other = talk.GetActorInConversationByIndex(i)
		If other && other != PlayerRef && other != akNpc && !KnowsOne(other)
			Return false
		EndIf
	EndWhile
	Return true
EndFunction

bool Function KnowsOne(Actor akNpc)
	; Only unique NPCs are told (MLWS_Vampire.PlayerFacts): NPCs of one record share one file.
	Return akNpc.GetActorBase().IsUnique() && (MLWS_Util.IsClose(akNpc) || MLWS_Util.SawVampire(akNpc))
EndFunction

bool Function Usable(Actor akNpc)
	Return akNpc && akNpc != PlayerRef && !akNpc.IsDead() && !akNpc.IsInCombat()
EndFunction

; ---------------------------------------------------------------------------
; Gates the Hub's action filter reads
; ---------------------------------------------------------------------------

; surv_warm opens WarmYou only for an NPC with a fire spell while SMI's cold need is running.
; surv_offer opens OfferFood for an NPC outside the party while anyone can see the player is hungry (the hunger fact's
; own stage), never for a vampire player (no hunger).
Function WriteFacts(Actor akNpc, string asPath, bool abParty, float afNow, bool abSurvivalOn, bool abPlayerVampire, string asPlayer)
	bool canWarm = MLWS_Util.SmiLoaded() && abSurvivalOn && MLWS_Native.KnowsFire(akNpc)
	JsonUtil.SetIntValue(asPath, "surv_warm", canWarm as int)
	bool canOffer = !abParty && !abPlayerVampire && MLWS_Util.SettingInt("offer_food", 1) == 1 		&& (Condition as MLWS_Condition).StageOn(0, abSurvivalOn) >= HUNGER_SEEN
	JsonUtil.SetIntValue(asPath, "surv_offer", canOffer as int)
EndFunction
