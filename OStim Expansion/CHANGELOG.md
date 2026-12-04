# Changelog

Every change to Mantella Living World - OStim Expansion. The Nexus page lists only the main changes for each version.

## 1.3.1 (2026-12-04)

### Fixed
- A child coming near now ends your scene also with "Live scene lines" off in the MCM. Before, turning the lines off turned this check off too. The switch only silences the lines: the scene still counts as a time together and the minutes of aftercare still open.
- Outdoors, a child just across a cell border is seen too. A child added to a running scene ends it.
- After a child ended a scene, nothing more is told about it while the stop waits out a climax, and it no longer counts as a scene together.
- Partner sets the pace works on saves from before 1.3.0 also without built flows.
- Undressing a second time takes off what the game had put back on in between.
- Favourite positions noted in a later save no longer stay after you load an older one.
- Two NPCs from different mods whose ids end in the same digits no longer get each other's affection facts and scene mark.

## 1.3.0

### New
- Favourite positions go on the NPC's character sheet (Integration Hub, Preferences): "Favourite positions with <you>: ...". Written when she rates them, when she joins a talk and after each scene with you; removed when she has none.
- Times together: each partner remembers how often she and the player have been intimate and when the last time was. A scene's first line says "It is the first time..." or "...have been intimate 6 times before, the last time 3 days ago", and with the Integration Hub her memory keeps it as a fact. Skipped (faded to black) scenes count too, kept apart from real ones. A scene where nothing sexual happened does not count.
- How she is holding up: a partner who has gone four minutes without a climax is told as flushed and breathing hard, and after two climaxes (or one and six minutes) as spent and out of breath. Said once per change, with her next reply; it never interrupts.
- The player close to climax: your partner can tell when you are about to finish and may react, once per scene, with the same talk chance and gap as her own lines.
- Where it happened: the end-of-scene summary says where, from the furniture and who owns it: in her own bed, in a bed in her home, in your bed or your rented bed, in an inn bed, in someone else's bed, on a chair, against a wall, out in the open.
- Aftercare: for three minutes after a scene (or a skipped one) your partner can hug you, cuddle or kiss you even if she is not close to you otherwise, and the end-of-scene line says a hug or cuddling would fit. The lap dance and the dance from a chair still need an intimate partner. It ends early when either of you starts fighting or a new scene starts.
- She sets the pace: when your partner clearly asks for it, the scene really goes slower or faster, one step at most every 15 seconds and never during a climax. MCM: "Partner sets the pace" (on by default). New ScenePace action, offered only to an intimate partner during a scene.
- Your words move her: what you say during a scene can bring her closer to a climax or cool her off (her own excitement only, at most every 20 seconds, never into a climax by itself and never during one). Same ScenePace action.
- Someone walks in: a person who comes into the room and can see your scene is told to Mantella once per scene, and your partner may react. MCM: "Onlookers noticed" (on by default). A child coming within about 11 m ends the scene at once, whatever the setting; a short note on screen tells you why (nothing is said to Mantella).
- She picks the place: when she agrees to sex she may want a bed or a chair, and the scene then starts on the nearest free one within about 20 m. A bed or chair someone else owns is never used (a bed you rented is yours). With none free, or no scene for it, it starts where you stand and she is told so. MCM: "Partner picks the place" (on by default); off, scenes always start where you stand.

- Someone walks in, under a cover: after a custom event typed "unseen:" (Integration Hub), nobody walking in is named for the cover's game time, as long as you stay in that place (outdoors, anywhere in that hold). A child in range still ends the scene.

### Fixed
- Someone walks in: while you are invisible or sneaking, only a person who has actually spotted you counts as an onlooker; before, anyone with a clear line to you did. A child in range still ends the scene either way.

## 1.2.3 (2026-11-29)

### Fixed
- Possible crash in OStim.dll during a climax: ending a scene, changing the act or position, and moving to the next stage of a flow now wait while OStim is in a climax (a climax scene, anyone at full excitement, or the 8 seconds after a climax), for at most 15 seconds. A flow also never changes the scene while that scene is being ended. The Hub's debug log notes each wait.
- A position asked for right after the partner's climax is no longer replaced a moment later by a new set of the flow.

## 1.2.2 (2026-11-24)

### Changed
- Code cleanup of the flow generator and the offline test tools: long functions split into smaller steps, new tests. No change in game behaviour.

## 1.2.1 (2026-11-18)

### New
- A child in the talk who is far from you (another room or building, farther than about 15 m, or out of sight past about 5 m) is taken out of the talk by the game before your next line goes out: checked every 3 seconds while you talk, when Mantella's text box opens and before every scene action. A child close by still blocks every scene. Distances in SKSE\Plugins\StorageUtilData\MantellaAdultExpansion\child_settings.json.
- ChildLeaves action: a child in the talk leaves it when you or an adult send them away. Offered only while a child is in the talk.
- Children near you but not in the talk are told to the Integration Hub, which adds one cautionary line; nothing is blocked.
- The NPC decides: the sex, group sex and sex between NPCs actions carry the NPC's own decision (accept or decline) and a short reason. A decline starts nothing; it shows on screen, is told back to the NPCs in the talk and is remembered with the talk. A no between two NPCs names the other person only when they are an adult in the conversation. Accept goes on as before, Yes/No box included. Works with the Integration Hub's Intimacy setting: NPC decides (the default) offers the scene to every adult; Lovers only keeps the old rule.

### Changed
- Direct AI Connect's Setup Backend.cmd now builds the flows too when this module is installed. Build Flows.cmd stays, for after you add or remove animation packs.
- Change position and rate favourite positions are offered only while that NPC is in an OStim scene (kisses, hugs and dances do not count), instead of with every talk. The NPC's file says so: set when a scene starts, cleared when it ends, and checked again after a load, at a talk's end and whenever someone joins a talk, so it cannot stay on. Needs an Integration Hub that knows this; with an older Hub these two actions are not offered at all.
- Shorter descriptions for the Affection, ChangePosition, RateFavoritePositions, Undress and Redress actions (less text sent to the model on every reply; same rules). The sex actions are unchanged.

### Fixed
- The scene box names the system and what each answer does: "OStim scene: <name> wants to have sex with you now", with Yes, Skip and No explained.
- The end-of-scene line is told at once with a turn of its own when Mantella waits for you, instead of with your next line.
- Scene lines, climax lines and the end-of-scene summary go only to a talk the player is in: a radiant talk between NPCs nearby no longer hears them, and the summary is kept for the partner's next talk instead.
- A child who joins the talk while the Yes/No/Skip box is open hears nothing about the scene, whatever the player answers.
- An accepted sex action that starts nothing (nobody named is intimate with the player, the box is already open, the player is in another scene) now tells the talk so, and a group scene that starts with fewer people names who takes part.
- The day an NPC accepted a scene is marked only when the scene really starts or is skipped, not on a No or a failed start.
- Affection scenes are never started from a radiant talk the player is not in.
- SexWithNPC sent twice in a row no longer reports a failed start while the first scene runs.
- The list of affection kinds is worked out again after an update that changes affection.json.
- A scene decision other than accept ("no", "refuse") is now a decline. Before, only the exact word decline counted as no.
- Rating favourite positions with no position name that matches is asked again at the next scene (up to three times), instead of leaving the favourites empty for good.
- SexWithNPC is between two NPCs only; its text no longer offers the player as the target (SexWithPlayer is for that).
- A child who joins the talk while an affection scene is still starting (the walk together can take 45 seconds) now ends it at once, with no line about it in the talk; the end line is not told either while a child is in the talk.
- An NPC naming a child in Undress, Redress or SexWithNPC no longer puts a line about the child into the talk; the action is just refused.
- Any OStim scene with a child in it is stopped as soon as it starts, whoever started it (for example someone added in OStim's own actor picker).
- Only the player's partner in the scene can change its position; someone else in the talk asking for a position change is ignored.
- Less stutter when someone joins a talk: the affection kinds come from a cache without copying OStim's whole scene list each time, and chairs are only looked for when a chair kind is installed.
- Scene, climax, pace and end-of-scene lines are never sent for an OStim scene with a child in it, including a child added after the scene began.
- Nobody riding a horse can agree to a scene, and no scene starts while the player is mounted.
- Bystander remarks during a scene come only from people still in the talk, not from someone who already left it.
- Build Flows names the Mod Organizer 2 profile it reads (the one last selected in Mod Organizer 2) and how to pick another. A copy that is not enabled in that profile builds nothing (Direct AI Connect's setup then uses an enabled copy).
- A scene with the player that ends while no Mantella conversation is running (started from another mod's dialogue, for example) is no longer forgotten: each partner is told about it, with how long ago, when she next joins a talk. More than three such scenes are not lost: the oldest are counted and told as more scenes before these.
- A wary stranger is no longer told which affection (a kiss, a hug, a dance) they could share with you right now; only NPCs close to you, Always willing ones, or someone who said yes to a scene with you today are.
- A scene that ended with no conversation going on now comes with its game time, so the Integration Hub dates it and places it after the dialogue that led to it.
- Rating favourite positions now says plainly that the choice is never spoken; the reply carries on with the scene.
- With the Integration Hub, a scene that ended with no conversation going on is kept until the Hub has stored it, and sent again at each talk until then; a talk that ended early no longer loses it. Without the Hub it is sent once, as before.
- A scene longer than a minute was described as lasting "minuteS".
- Undress never leaves an NPC unable to dress: anyone still undressed is dressed again when the talk or the scene ends, and after a load.
- A talk between NPCs no longer hears about the player's scenes or favourite positions, and kept scenes wait for the player's own talk.
- The affection kinds an NPC can share are worked out once per pair of sexes and scene library, not for every NPC who joins.

## 1.2.0 (2026-11-09)

### New
- Affection actions: a couple dance with any NPC you can talk to; kiss, hug, hold hands, cuddle and head pat for close NPCs; lap dance and solo dance for intimate ones.
- Undress, redress and sex actions need the "intimate" check and the NPC's agreement. Radiant talks between NPCs get none of them.
- The five action files that replace the Community Resources actions now have their own descriptions.
- Consent and child checks run before every affection scene, and again when a running scene is changed.

### Fixed
- Changing a running affection scene skipped the consent and child checks.
- Event lines said "The Player" instead of your name.
- A position swap no longer doubles lines.
- Ask, live, positions and flow fixes.

## 1.1.0 (2026-11-01)
- Ask first: a box asks Yes, No or Skip before an NPC starts a scene with you. Skip fades to black, half an hour passes, and it counts as done. Lover's Ledger and favourite positions do not count a skipped scene. Turn it off with "Ask before a scene" in the MCM.
- Your control: OStim's scene menu stays usable during a flow. Pick a scene and the flow steps back for that scene.
- The sex actions fire on a clear yes in conversation, not only on an event saying sex is starting.
- No need to run Build Flows again.

## 1.0.1 (2026-11-01)
- Build Flows finds Mod Organizer 2 when its mods folder is set elsewhere, including global instances. If it still can't, it asks for the folder.
- Build Flows handles any profile name, such as one with brackets.
- Build Flows says when it failed instead of printing Done. With no animation packs it stops and keeps your old flows.

## 1.0.0 (2026-10-30)
- First release. Requires Mantella Living World - Integration Hub and OStim Standalone. Build Flows works with Mod Organizer 2 and Vortex.
