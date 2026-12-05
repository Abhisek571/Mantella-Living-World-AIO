# Changelog

Every change to Mantella Living World - Integration Hub. The Nexus page lists only the main changes for each version.

## Unreleased

### Fixed
- Ten steps that failed without a word, such as a deleted memory left in a locked archive or an NPC skipped by a memory wipe, now say so in Mantella's log.

## 1.4.1 (2026-12-04)

### Fixed
- Annoyances: Losing favour, when on, was shown as on but did nothing in a new game, or when Relationships was added later. It now turns on its two switches (NPCs can lower your standing, marriage losses). If you had turned one of those two off by hand with the group on, it is turned on once by this update; turn it off again if you like.
- Module switches changed on Mantella's Settings page while the game runs now count from the next talk, not only after loading a save.
- NPCs page: after Save bio the boxes showed the old bio and voice, and pressing Save again wrote the old bio back. Reset to Mantella's default had the same problem. The page now shows what was saved.
- NPCs page: Save as preset and Delete preset no longer replace text in the bio box that you have not saved yet.
- NPCs page: picking a preset in Version fills in the Background saved with it again.
- A save character made while Mantella runs shows up with Refresh on the Events page (custom events, Absolute commands, delete a save's memories) and in Export. With every save ticked, Export includes the new one by itself.
- Presets and the Living World settings are still read when an editor saved the file with a byte order mark (Notepad, PowerShell). A file with a typo is copied aside before a save replaces it.
- Status page: the Quests module is on the module map and in the module list.
- After loading an older save, what came after it no longer gets in the way: news an NPC heard in a talk you went back from reaches them again, the same debt or promise can be made again, a second killing of the same person or attack on the same town is news again, a spouse who died only in the other save is still the spouse (couples already split this way come back at the next talk), custom events from later on are not told as true, and gifts and great deeds from there are not counted or merged.
- A debt that was paid can be made again later; before, the NPC did not remember the new one when it was worded the same.
- Absolute Commands: "Forget the necklace I gave you yesterday" makes them forget the necklace, not both days. "Forget yesterday" and "Forget everything that happened today" still wipe the day.
- News of a death no longer comes from the dead person ("Alvor told you: Alvor has died"). The family still hears of it as early as before.
- Releasing an Absolute Command with "forget" also takes the older memories of that time, not only the newest ones.
- Typed debts and contracts: "the player" means you; "From now on, you ...", "Lydia, you ...", "You, Lydia, ...", "You now owe me ...", "Remember that Lydia ...", "Now Lydia ...", "So ...", "Know that ..." and the like work; "Forget that I owe you ...", "Lydia no longer owes me ..." and the like no longer make a debt.
- A typed debt or contract you edited or restored on the Events page is asked in the game also when your last talk was more than a day ago.
- A talk whose memory could not be made because the model did not answer is reported to Direct AI Connect, which can then keep it and try again (needs its new version).
- After loading an older save, the "Now" paragraph and the note for other NPCs no longer take in what only happened in the other save, and new memories count towards the next paragraph again.
- After loading an older save, a scene or menu talk saved when a talk starts no longer folds the other save's memories into the older ones for good, and a scene only the other save remembers is remembered again.
- Short bios: a damaged file is copied aside and a locked one is left alone; before, your hand-made short bios and "Use original" choices could be lost.
- NPCs page: how they feel about you, typed by you, now counts in older saves too. Open promises made after the loaded save are no longer shown.
- Character sheet: what came up in a talk (partner, standing, likes, dislikes, religion, feelings toward groups and so on) belongs to the save that had the talk. Load a save from before it and the value from before shows again; load the newer save and it is back. What you type on the NPCs page counts in every save, and changes made before this update stay as they are.
- A new character no longer hears what your modules noted about the last one (days in the party, orders, a wedding) when an NPC's file still holds it, and after loading an older save, notes dated later than the save are not told.
- Character sheet: that a relative married you is no longer shown as the NPC's own partner.
- Deleting one memory only takes the promises of that talk, not those of every talk that day.
- A talk is no longer lost when an NPC's memory file is locked (cloud sync, antivirus): it is kept and saved at the next launch. Needs Direct AI Connect 1.6.1.
- After a failed summary, an NPC no longer remembers the same menu dialogue twice, and the talk counts once.
- After loading an older save, NPCs no longer know your name from a talk that save never had.
- The follower diary only writes about talks of the loaded save, and is no longer held back by a day another save had reached.
- Two NPCs from different mods whose ids end in the same digits: news about one of them no longer empties what the other one, in your talk, is known for.
- A typed debt or contract is no longer asked about in a save from shortly before the talk it was typed in (needs World 1.4.1).
- Going from one save to another (an older one and back) no longer makes NPCs miss their newest memories in the first talk after loading.

## 1.4.0 (2026-12-03)

### New
- Debts and contracts you type become real with the World module: "<who> owes <whom> <n> gold [for what] [in N days]", "<who> follows <whom> for N days for <n> gold" and "<who> will <task> for <n> gold", in a custom event with deal: or as a sentence of an Absolute Command. Add "paid now" or "paid at the end". The game asks you once. Say no, and it stays a story as before. Taking the event back ends the debt.
- "for what" can be left out, no number of days means 7, and "you" is the NPC when only one is in the talk.
- NPCs know their debts and contracts with each other (Money and bounties on the Annoyances page turns that off).
- New World switch: typed debts and contracts are real (on by default).

## 1.3.0

### New
- Annoyances: two new switches, both on by default. Gossip and reputation: news of what you did reaching people who were not there, NPCs knowing your reputation, witnesses knowing you are a vampire or werewolf, and friends noticing someone you hold under a command. Turned off, someone who saw a killing with their own eyes still reacts to it. Grudges: NPCs bringing up the worst thing you did to them, a promise you broke, a recent death or a hit in their family, or that you struck them, stole from them, woke them or slept in their bed; their memories stay as they are. The page now shows the switches with the consequences together.
- Annoyances: the other switches cover more. Money costs is now Money and bounties and also stops a debt being brought up in every talk and guards adding a bounty on a witness's word. Reminders also stops remarks on your hunger, cold, wounds or illness, on what changed since you last met, and on how often you were intimate. Follower remarks also stops complaints about food and sleep. Losing favour also covers a follower walking out or refusing to join: since that switch is off by default, a follower's leave now goes through only when your own words send them away, and one who travelled with you before is told they may join again (children, guards, Jarls and stewards still cannot join).
- Custom events that change what is true, with three new prefixes that stack with silent: and react: in any order. "unseen:" (or "unseen 30:", at most 180 game minutes, 60 when no number is given): nobody else around noticed; what happens in that place meanwhile never becomes news and OStim Expansion names no onlookers; leaving the place ends it; outdoors, where the game names no location, it spans the whole hold. It never adds a witness and never undoes a bounty or a witness the game recorded. "proof:": everyone in the talk was shown proof and knows it is true, as a memory and a Knows line on their character sheet; only a proof that would change what the game decides for you or someone in the talk (marriage or partner, home, follower, faction membership, alive or dead) is kept as something they were shown, and the game's value stays on the sheet. "deal: Lydia owes me 500 gold for the horse in 7 days" ("I owe ...", "... owes me ..." too) makes a real debt in the debtor's memory, shown on the sheet like any other; proof of a deal later gives the debt to whoever is shown it. Someone who knows you only as a hooded stranger or a stranger keeps the proof or the debt without your name. Your word is law (no caps, no checks) except that nothing intimate, marriage or romance is ever stored about a child. Editing, taking back (undo) and restoring the event on the Events page change its effects too; the edit box shows the prefixes, so adding or removing one there adds or takes back that effect.
- Character sheet, Preferences: what the modules learned is shown after the typed likes and dislikes, in the prompt and on the NPC page (read-only): Touch's liked and disliked touches and OStim Expansion's favourite positions. A module that is not installed shows nothing. These lines are no longer repeated in the memory block.
- Character sheet: the facts each NPC keeps from your modules (World's rescues and fights together, Followers' time in your party and orders, Survival's beds and meals, Relationships' engagement, OStim Expansion's times together) are now in one place on their sheet, in the prompt and on the NPC page (read-only, labelled with the module), and no longer repeated in the memory block. A rescue or the times together the game counted replace the line worked out from memory. At most 2 "Together" and 3 "Habits" lines, and someone who knows you only as a stranger reads them without your name.
- Living World tab: an Annoyances page, in Simple and Advanced, with the same nine switches as the MCM's Annoyances page, a line on what each one stops and which of your modules it changes. The game takes your choice after the next loading screen, or when you open or close the MCM. The last change wins, on the page or in the MCM.
- Settings page: Clear Mantella voices (on by default). Off: Mantella's voices use Skyrim's 3D sound, so a speaker beside or behind you sounds quieter and duller.
- The tools for every NPC at once (apply or reset all overrides, short bios for all, facts from your dialogue mods, speed testing) moved from the Player page to the end of the NPCs page as "All NPCs at once" (Advanced). The Player page now only holds your player description.
- Living World tab: a Simple / Advanced switch at the top. It remembers your choice: the tab opens in Simple or Advanced, whichever you used last (Simple the first time). Simple has everything a player uses: every page, bio versions (presets), an NPC's Background, Now paragraph, memories and commands, player presets, the roleplay and memory settings, strangers and claims, module switches, and Export and import. Advanced adds cost and prompt details (cost per reply, prompt previews, short bios), fine-tuning (token limits, prompt rules, action filters, custom event settings), feelings toward groups, knowledge sliders, facts history, and the tools for all NPCs at once or a whole save.
- Tutorials: a Tutorial button at the top of every page shows that page's steps (and hides them again), and a new Help page holds Getting started plus every page's steps. Nothing opens by itself.
- Hover over any button on any page of the Living World tab (Status, NPCs, Player, Annoyances, Events, Settings and the Tutorial buttons) to see what it does, what it saves or changes, when that takes effect and whether it asks first; for example how Optimize with AI (rewrites the bio only) differs from Fill everything (drafts every section from a pasted mod page).
- NPCs page: Fill everything. Paste a follower's whole Nexus page or your notes into the bio box and one request to your own model drafts the bio, Background, facts, what they know about, a voice and their knowledge levels. You see the size of the request first, every part comes with a tick, and nothing is saved until you press Save ticked.
- NPCs page (Advanced): What they know (1-5), a template and a slider for each area and topic.
- Knowledge levels behind What they know: NPCs you have not rated get levels worked out from who they are (job, standing, schooling, travel, guild, an ageless race), with no model request; a child always stays low. Your own levels are kept in data/Skyrim/living_world_awareness.json in your Mantella folder and are never replaced automatically. With Knowledge installed, each NPC then only gets the facts their levels reach.
- Chattiness (MCM, World page: Quiet, Normal, Chatty) replaces "Ambient lines per hour". NPCs who start a talk on their own now wait after that talk ends (2.5-5 minutes on Normal), stay quiet for a minute after a talk you started, speak up less often per hour, and the same NPC does not pipe up again for 15 minutes. Shorter waits in an inn, your house or a camp, longer in the wild and in dungeons, none of it while you fight, sneak, sprint, ride or have a menu open. Walk away from such talks quickly and they wait longer. Urgent warnings (Survival) still get through. Waits now survive saving and loading, a walk-up or banter that fails to start no longer uses up the turn, and Reset pacing also clears Survival's wait.
- Living World tab: a closed "Missing mods" list under the module map names what you could add and what it gives: a module whose partner mod is installed without it (Awwww without Touch, Missives, NFF, OSL Aroused, OStim), optional mods an installed module uses (Survival Mode, Survival Mode Improved, Sleep in Bed, M.A.R.A.S, Lover's Ledger, OStim, Awwww, Missives Expansion) and helper modules (World for Knowledge, Missives for World). Optional pieces are never shown as problems. The yellow label now reads "Needs your attention".
- The Living World tab knows the new Touch module: a Status map row, what it does, and a note when neither Awwww - Interactive Touch nor I'm Glad You're Here is installed.
- Modules can ask for an NPC turn after their own event (used by Touch, so an NPC answers a touch at once).
- Answers to something that happens during a talk (Touch) now follow Chattiness too: at most one every 20 seconds on Normal (40 on Quiet, 10 on Chatty). They never count toward the hourly limit for NPCs who start talking on their own.
- Annoyances: Touch's switches join the groups. Scene interruptions covers NPCs refusing a touch (busy, not close enough, people watching, a touch they dislike) and ending one after too many of the same; Losing favour covers trying again soon after a no costing care; Talk limits covers only people who could see a touch being told about it.
- NPC files can carry "awww" (Touch writes it while you touch someone), so Touch's StopTouch action is offered only then.
- Mantella's log warns when a reply in the middle of a talk had to send the whole prompt again instead of reading it from the cache (Anthropic native), and names what changed: which actions or which part of the prompt.
- Place memories: each new memory keeps where the talk happened. Back in the same place, an older memory from there comes back a little more readily and is marked as having happened here, so an NPC can bring up what you said at that inn last month. It never brings back a memory that does not fit the talk.
- Promises settled by the game: pay back the gold you promised, or hand over the item you promised, and the NPC knows the promise is kept, and how many days late it was, without anyone saying so. Only the exact gold amount or the item's full name counts; anything looser leaves the promise as it was. Works the other way too, when an NPC hands you what they promised. Needs World's trading.
- Settings page: a Module switches section turns single Missives features (job givers seeing what you carry, followers knowing your jobs) and Followers features (standing orders, who else is in the party, time together, left waiting, your habits) on or off.
- Module switches also cover Survival (waking up together, night watch, NPCs giving you food when you look hungry, how many nights the innkeeper notices) and World (telling NPCs how undressed you are).
- MCM: a Relationships page with "NPCs may also lower their regard" (off by default). Does nothing without Mantella Living World - Relationships.
- An NPC you talked with 5 or more times in the last week knows it.
- When an NPC decides on an intimate scene, she knows how often you were intimate before and when the last time was (OStim Expansion).
- Other modules can leave a dated memory in an NPC's file; it becomes a normal memory of that NPC the next time they join a talk (used by Survival for food given in hard times).
- Strangers do not know your name: an NPC who never met you, in a hold where you are not famous or Thane, and who has heard no news naming you, calls you a stranger and does not use your name until you say it. Their memory of that talk says "the stranger" too. Needs World; switch under Settings > Strangers.
- MCM: a Quests page with the Quests module's switches (module on, ask before quest lines, service lines, journal facts, guild secrets, quest greeting). Does nothing without Mantella Living World - Quests.
- World news: a dungeon or lair you cleared out becomes local news (you are named only where you are famous), and an attack on a town by a dragon or three or more hostile fighters becomes news for the whole town; a second attack on the same town within three days is the same news.
- Claims checked against the game: say you are a Thane, the Dragonborn, in a guild or its head when the game says you are not, and the NPC is told; one who would know may doubt you. True claims change nothing. Needs World; switch under Settings > Strangers and claims.
- Group talks: a whisper, or a line said where an NPC could not hear it, stays out of that NPC's memory. NPCs who were not whispered to remember only that you whispered to someone; an NPC out of earshot remembers that you said something they did not hear. Needs a Direct AI Connect that marks who heard each line; without it memories are saved as before.
- MCM: an Annoyances page with one switch per kind of nuisance: NPCs start talking to you, follower remarks and party banter, scene interruptions, losing favour (off by default), money costs, reminders and repeated remarks, and talk limits. Each switch sets every matching setting of the installed modules at once; single settings stay on their own pages and can still be changed afterwards. A module installed later picks up the state after a load. "What the groups set now" shows each group as on, off or mixed. The Yes/No before a scene or a quest line, the child check and the Yes/No before paying or borrowing are never changed by it.
- MCM, Quests page: "Followers know the tracked objective" (the Quests module's new switch).

### Fixed
- MCM: the Annoyances and Quests pages could be empty, because the game had already stored their names in lower case. The pages are now called Annoyances settings, World settings, Relationships settings and Quests settings.
- The place of a talk could be an old one for an NPC who was just brought to you, so an event typed "unseen:" covered the wrong place. An NPC in the same room as you now counts as where you are.
- An NPC who tells you what they believe, like or cannot stand now has it written on their character sheet the first time they say it, and a new like joins the ones already there.
- Telling a follower to go home now takes them out of your party. Before, they could agree and still count as your follower.
- When someone's husband or wife dies, they are no longer listed as married, also when you never spoke to the one who died.
- NPCs remember a loan correctly. Before, someone who lent you gold could remember that nothing changed hands.
- NPCs no longer say their plans aloud before they act ("The player is offering to repay. I should take the gold...").
- An NPC who only knows you as a hooded stranger no longer has your name slip into a memory when it was written with "the" in front.
- A fight that only you and your party (followers and summons) saw no longer spreads as news to their families and the town; those who fought still remember it. It still spreads when someone else saw it, when you fought a dragon or a named foe, or when someone on your side died. Needs this version of World (its fight records now say whether onlookers were recorded); with an older World such a fight spreads as before.
- Fill everything on a mod follower Mantella has not seen yet now writes their race and sex into the override (the closest Skyrim race when the page does not say), and their Background lines are found once the game shows their real race.
- A current follower is no longer told "you last talked with the player N days ago"; they were with you the whole time.
- Facts the Followers module writes about a follower no longer stay in the prompt after Followers is uninstalled.
- Group talks: an action only some NPCs may use (intimacy, follower orders, crime actions) is no longer sent when the NPC who would do it may not use it; Mantella's log names the action and the NPC. Needs a Direct AI Connect with the `check_actions` hook; with an older one actions are sent as before.
- A Characters page entry (facts, flags such as never intimate) no longer carries over to an added NPC who only shares the name but has another race.

### Changed
- What NPCs learn about you in talks now stays with that save; a new game starts fresh. Your own edits and locks still apply to every save, and a line you type wins over older talk changes. The NPCs page shows the save you pick, marking lines from that save's talks. What talks wrote on the sheet before this version stays as it was.
- Missives job lines now read "Job board work <name> knows about", which fits everyone who knows of a job (the giver, a courier's recipient, a bounty target, the giver's household, followers), not only the one who posted it.
- The update check runs once a week by default instead of every 3 days. A number you saved yourself in the settings tab stays as it is.

## 1.2.5 (2026-11-24)

### Fixed
- In a talk with one NPC, people merely standing nearby are no longer treated as something the player said. Mantella's list of nearby people is now marked as background, and names in it are no longer saved as topics the player brought up, so an NPC no longer answers "how is your day?" with "I can't tell you much about Diego" or claims the player asked about someone earlier.
- Event lines (an item dropped or picked up, a relative's ties) no longer count as the player's words: a merchant no longer names his purse or offers wares nobody asked for after an item event, and a married NPC's ties no longer bring up the marriage note.
- "How long they have known the player" counts only real talks (no news or rumours) and the right day: a first talk today no longer reads as nothing, and a rumour heard weeks ago no longer makes a stranger an old acquaintance.
- A topic brought up in a talk that the loaded save never had (an earlier save loaded) no longer counts as asked before.
- Survival's "right now" state (hungry, freezing, wounded) no longer reaches a talk's greeting or memory block from an earlier talk; it is sent fresh from the first reply on.
- The memory block uses the day of the talk, not the last talk's day, so "last talked 5 days ago" and due dates are right at a talk's start.
- Missives job notices written when an NPC joins a talk now reach that talk.
- A note about an NPC for others is no longer added because that NPC merely stands nearby.

## 1.2.4 (2026-11-22)

### New
- Status page: an install made from the separate module downloads gets one line under "What needs attention" saying Living World is moving to a single All in One download (Nexus mod 198897). Until that page is public it says the download is not available yet and to keep using the modules; once it is public it says how to switch (run Setup Backend.cmd again, re-tick the Living World plugins, copy settings files you edited by hand). NPC overrides, memories and conversations carry over. The page is checked in the same request as the module updates, on the same schedule; a refused, missing or failed answer just keeps the "not available yet" line. All in One installs never show it.

### Changed
- Code cleanup: long functions split into smaller steps, logging in one shared helper, more offline tests. No change in game behaviour.
- The Nexus update check and the memory search model download now try again with a growing wait when the server answers with a rate limit (429) or a server error (5xx), and every request has a timeout.

### Fixed
- NPCs no longer remember a trade that did not happen. When World refused a hand-over, the talk's summary could keep the sale as a debt or a payment ("still owe me thirteen gold for that goat cheese"). The summary now reads which trade lines were refused and what really changed hands in the talk (World's trade results, not the words), a promise to pay for goods of a refused trade is not kept, and a memory that speaks of a payment or hand-over that did not happen carries what really happened after it.
- Someone who is no merchant now asks for the gold first and hands the goods over only once it is in their hand; the player saying it was paid moves no gold. While such a sale is talked about, what has changed hands so far goes with every reply, also on lines with no trade word. With the debug log on, Mantella's log shows the trade line sent.
- Files read by the server and the build tools are closed right after reading.

## 1.2.3 (2026-11-18)

### New
- A child near you but not in the talk (with OStim Expansion) adds one line: almost never agree to anything sexual where a child could see or hear it, unless something in the story truly hides it (another room, illusion magic). Nothing is blocked.
- Survival's needs of right now ("is starving", "is freezing", "is badly wounded") go with every reply, not only the prompt made at the talk's start: Survival writes them while the talk starts, so the NPC never noticed them. With the MCM's debug log on, Mantella's log names the facts that went into each prompt and request.
- On a line asking for something, an NPC who gives nothing for free (not close, not in your party) is told so before answering, so they no longer offer food or gold aloud that World's trade gate then turns down. With Survival, food a follower hands you to eat goes through Survival's ShareFood action.
- Status page: when Mantella cannot make lip sync files (FonixData.cdf or FaceFXWrapper.exe missing, and no Creation Kit LipGenerator), "What needs attention" says which file is missing and where it goes. Lip sync stays optional and nothing is downloaded or copied. Settings, Updates and notices: "Hide the lip sync notice" (off by default) leaves the line out.
- Memories that always matter: being intimate with you, you fighting against them, you saving them (or them saving you) in a fight, fighting at your side, a death they saw or heard from family, a promise (and one you broke), marrying, getting engaged or parting with you, joining or leaving you as a follower, gold you gave them (500 or more, or a quarter of what they carried), being caught stealing from them, learning that the hooded stranger was you, and how you first met are marked from what the game recorded, not left to the summary's judgement. They are kept longer, stay in the list of memories instead of being folded into the older summary (at most 8 per NPC; older ones of the same kind merge into one line with how many times and the days), and count towards an earlier update of the Now paragraph.
- Mod facts: what other mods record about an NPC and you (for example how far a Shadowman's NPCs story has gone) becomes a short background line for that NPC, read from the game when they join a talk. Fact files per plugin in StorageUtilData\MantellaLivingWorld\modfacts\ (user, shipped, generated); files for Gerdur and Sigrid come with the Hub, and tools\modfacts_generate.py drafts files for your other plugins from their own dialogue. Shown read-only on the NPCs page. Player page: Scan my dialogue mods writes those files for you (it finds your Mod Organizer 2 folder by itself where it can, or takes your Data folder), shows a table of what it found, and never touches your own or the shipped files.
- NPCs page: one page per NPC. Pick a save and an NPC (type to search) and see, in the order the model reads it: the prompt preview (the exact text last sent, or a rebuild, and which it is), Personality (bio, versions, voice, Optimize with AI, and the short bio beside the original), Background, Now, the facts history, Memories, Commands and Knows about. A one-line summary under the picker shows who they are, their partner, follower status, absolute commands and intimacy choice. A red line shows where Now, a custom line or a belief says something about that NPC that the game does not (married, home, follower, faction).
- Prompt order: each NPC's part of the prompt now comes as personality (their bio), background facts, how things are now, memories, absolute commands. One rule line tells the model that where they differ, the later part is the current truth.
- Now: one short paragraph per NPC, their situation as they believe it. It replaces How they have changed (an existing note becomes the first Now). It is rewritten after a talk, never during one: every few talks, and after a talk where something changed (a custom event, a game fact such as marriage, home, follower or faction, or an absolute command given, lifted or released). What is no longer true drops out. Edit, lock, reset or ask for a rewrite on the NPCs page; switch it off under Settings, Custom events and Now paragraphs.
- Facts history, per save: every background fact is dated with what caused it (first seen, the game, you, a custom event, a command). A fact that is replaced is kept on hold and comes back when its cause ends. Several partners at once are kept, and a relationship is stored once, so both NPCs agree. Marriage (M.A.R.A.S when installed, else the vanilla marriage; NFF's elope is its own line), home, follower, role and factions are read from the game at every talk; race and sex once. A value you type over them is what the NPC believes and never changes the game. Your own lines can be added, ended and hidden from the NPC; the game's are read-only.
- Background also has a religion line (temple and priest factions, else your own), a values line (what they care about and will not do; yours, or a short one written once from the bio) and feelings toward groups where the factions make them clear (a Stormcloak hates the Legion and the Thalmor, a guard sides with whoever holds their hold). Ordinary Nords and village folk dislike the Thalmor unless a membership says otherwise. With Relationships: an NPC's own spouse from the game shows up, with their family; when they marry you that spouse stays ("Alvor, whom Sigrid left to marry you").
- Flags the mod obeys (NPCs page, Background): Intimacy: always willing, Intimacy: never (nothing overrides it, not even an absolute command), Always close to the player, Trades without asking (for World's trading) and Ignores Absolute Commands. A child is never close or intimate, whatever is ticked.
- Intimacy setting (Settings page and the MCM's Overview page, kept in step): NPC decides (default) or Lovers only (as before). With NPC decides every adult is offered the scene and says yes or no as the person they are, from what they have to go on (how they stand with you, their partner, how long they have known you, an absolute command). A no shows on screen, is told back to them and is remembered. Always willing NPCs say yes in either setting; Intimacy: never NPCs are never offered it. The Yes/No box before a scene stays. Children never get anything, and nothing intimate is offered to anyone in a talk until the game has confirmed that everyone in it is an adult.
- Release an absolute command from the Living World hotkey's menu on that NPC (Release command) or from the NPCs page, with three choices: they remember it and know it was a spell (memories from that time are marked "while under your spell"), they forget the whole time (they notice a gap: "has no memory of day 3, and it frightens her"), or they keep believing. It takes effect from the next reply, also in a talk going on. Release ends what the command made true and brings back what it replaced. When a marriage was made under the command, Relationships can ask once whether to end it.
- Forgetting one thing is clean by default: they simply do not remember it. A command that wipes a whole period leaves a gap they notice; a command that says they never notice forgets cleanly. A forgotten memory also leaves the short summary of their older memories. Every forget and release is written to the Hub's own record of what really happened (never sent to the NPC), shown on the NPCs page.
- Delete: one memory can be removed for good from the NPCs page (you only; commands never delete). A backup file is kept and the record notes it.
- World news: one log per save of weddings, divorces, deaths, big fights, killings, spells that came to light and notable events you type. It reaches the people who were there at once, their family and household about a day later, the rest of the town as rumours after a few days, and the whole hold after about a week if it was big. Each NPC learns it when they next talk, as seen, told by someone, or a rumour. People who only share a name or a look (guards, bandits) are never mixed up. What happens between two people is never passed on, quiet wipes and releases are not gossip, and children never hear of weddings or anything intimate.
- With World: murders and attacks you commit, and deaths of named people, are news too, also while the fight is still going on. Witnesses know what they saw at their next talk, and a killing they saw a short while ago is on their mind already in the greeting. A killer in a hood is "a hooded stranger" to anyone who does not know you, a child who saw it is never named, and your followers do not spread it.
- Knows about (NPCs page): what each NPC knows, how they heard it and since when, who else knows an event, and buttons to make them forget it or tell them.
- Absolute Commands can name who forgets: "and everyone in Riverwood", "everyone who was there", "her brother". Absent NPCs forget too. Removing the command, or releasing it as a spell they know of, gives it all back.
- People who know someone well notice when that person is under your spell. Skilled mages can tell it is Illusion magic, and who cast it.
- What a hold has come to believe about you (killings, spells that came to light, several marriages) colours how its people talk to you. Only what reached them counts, never something they were made to forget.
- Memories say how the NPC knows them: what they saw is plain; what they were told ("Lucan told you: ..."), rumours and their own thoughts are marked as such.
- Mood: how an NPC feels at the end of a talk carries into the next one and fades back to their usual self over a few game days.
- Fights are remembered by how much they mattered: a dragon or a named foe longer than a wolf, and longer still when someone on their side died, when they or you nearly died, or when you saved them.
- Story arcs: memories of one ongoing story (a courtship, a feud, a journey, a time under a spell) are linked. When one comes back to mind, a one-line summary of the whole story comes with it. No extra request.
- Loading an earlier save sets aside the memories, world news and Now paragraphs made after it (not deleted); they come back if you load the newer save again. Once you play on from the earlier save, the set-aside ones count as another timeline and stay kept.
- A custom event can change how others see an NPC (an illusion over their clothes): other NPCs in the talk, or a talk about them, get that note.
- Short bios: each long bio (Mantella's or your own override) is rewritten once into one short shape for everyone (Personality, Looks, Voice, History, Knows, Sample lines, Rules), leaving out the race and sex the Background already states, and sent instead of the original from the next talk. The bio's roleplay rules ("should" and "do not" lines, "never assumed" lines, lines under Rules, Roleplay, Continuity or Starting point, gates such as "until she believes you are the Dragonborn", and the sentence a rule points back to) are copied into the Rules part word for word, and family and spouse ties ("the mother of Serana") are always kept with the name. Every result is checked without another request: no name or number may be lost, nothing new may be named, quoted lines must be in the bio (plurals, quote style and capitals aside), a reason the bio gives for a fact must stay, and it must be clearly shorter. It is asked again once, else the original is kept and the reason shown. When a later update changes the checks, stored short bios are checked again and written again only if they no longer pass; until a current one exists the original bio is sent. One request per NPC after a talk (at most three NPCs a talk), never during one. Your bios and override files are never changed by this. Settings: Short bios (on by default). Player page: Optimise all my overrides now (with a summary) and Write short bios into my override files (backs them up first). NPCs page: the original and the short version side by side, Use original for this NPC and Optimise again.
- Action notifications (MCM, Overview page, on by default): a short line on screen when a Living World action runs or is refused; the NPCs in the talk are told what happened too.
- With World: when you talk about buying, selling, gold or gifts, one short line says what each NPC here carries; a merchant gets a few wares of each kind across prices, how many more there are by kind, and that the list is not complete, so he offers to check instead of saying he has none. Debts from a deal are kept as promises ("Lucan owes you 50 gold for the sword").
- Status page: the last prompt by section (the bio sent and the original, Background, Now, world, memories, commands, rules and the whole system prompt).
- Rule lines: what someone wears is their own choice unless a gift or an event says you gave it, and you are never blamed for looking; NPCs speak of events as something they lived or know, never "the event says".
- Console (experimental, off by default, no key by default; MCM): during a Mantella conversation, type what should become real in the game ("give me 2000 gold"), the console commands are written for you, and a box lists every command; nothing runs unless you pick Run. Needs ConsoleUtilSSE NG and the next Mantella - Direct AI Connect.
- Mod facts: Use scanned mod facts (experimental, off by default) on the Settings page. Your own fact files and the ones that come with the Hub are always used; files written by Scan my dialogue mods only while it is on.
- Mod facts: Show the last scan result shows the finished scan's table, also after a restart.
- Speed testing (Settings page, off by default): stage times for how long a talk takes to start, written by the game (talk key, each module's work when an NPC joins, start request sent) and by Mantella's side (request received, prompt built, first model token, first sentence, voice audio, lip file, line handed to the game, tokens), joined by a talk number; and Prepare NPC data ahead, which fills an NPC's file when you aim at them so a talk start only refreshes what changes from moment to moment. Both switch without a restart.

### Changed
- Mantella's log (debug level) gets one trade check line per request: whether it was trade talk, whether the wares line was sent, and whether the Trade action was offered.
- The Living World tab's pages are now Status, NPCs, Player, Events, World Knowledge (with Knowledge installed) and Settings. Everything about one NPC is on the NPCs page; the old Characters and Memory pages are gone. Player has your description, Apply now, Reset ALL overrides and the short-bio buttons. Events has custom events, the commands in force in a save with their settings, and deleting every NPC's memories in a save. Other modules can add a page to the tab.
- Living World pages are calmer and easier to read: plain field titles, one button size, buttons that delete or reset things outlined in red and set apart at the end of their row, one style for status boxes and warnings, and tables that no longer squash or overflow.
- Fewer actions sent on every reply: World's trading is one Trade action, Followers' orders are two (FollowerOrder and PartyOrder), Survival's EatThis is part of ShareFood, and the descriptions are shorter. With OStim Expansion, change position and rate favourite positions are offered only while that NPC is in an OStim scene (with an older OStim Expansion, as before).
- The Living World hotkey's Allow intimacy is now called Always willing.
- Absolute Command overrides every limit except Intimacy: never and the child checks: while a command is in force for an NPC they count as close and intimate, so the actions it asks for (an OStim scene, for example) are offered and can start. On Mantella's side it ends as soon as the command is removed or wears off; in the game it lasts the Commands last setting, or one game day when that is 0.
- A command to forget one thing no longer hides a whole memory: each memory it fits is rewritten without that part (one short summary request per memory) and the original is hidden. Unhide, or removing the command, brings the original back. It covers every memory of that thing, and hides only memories that clearly fit (a looser fit only when one short request confirms it; names alone no longer count as a match).
- A custom event never changes marriage, home, follower status or faction membership; it is noted on the NPCs page as not matching the game instead.
- A preset of an NPC keeps their bio and Background together (older presets still load their bio). Export and import take each NPC's Background and flags along.
- Menu dialogue memories report only what the lines say, each exchange on its own and in order, with the scene that followed it; no act, reason or feeling is added that no line or scene states.
- A short talk is summarised in full when it holds a gift, a theft, a promise, an intimate moment, follows dialogue or a scene from before the talk, or when you ask about your relationship. Other short talks keep your last line and the NPC's last reply.
- Scan my dialogue mods skips lines with no words of the mod's own, settings and switches (SMP, voice, combat, speaking, timers, debug, MCM), follower framework factions and framework plugins (OStim, SexLab, follower frameworks), and never quotes an explicit line from any mod. Quotes end at a sentence end (at most 120 characters), never inside a word.

### Fixed
- Two NPCs from different plugins whose ids end in the same digits no longer share one NPC file: a child could read an adult's age, standing and facts from it. The file now keeps the NPC's full id and is cleared when someone else's is in it, and the server leaves out a file that names someone else.
- An NPC from a light (ESL) plugin is no longer treated as a child at the greeting: the server now reads their own NPC file instead of one with a wrong id.
- Console box: a command that fails the same way as the one before it is now reported as failed, not as done.
- A newly met NPC's age is saved before the other mods' facts are read, so the first greeting no longer waits on it.
- Releasing an absolute command (spell or forget) writes the Now paragraph correctly; before, its instructions and text were swapped.
- Scanned mod facts: turning "Use scanned mod facts" on or off, or a rescan, counts from the next talk instead of after a game restart.
- The quiet time after a loading screen or a scene no longer ends late when two quiet reasons end close together.
- The MCM finds Lover's Ledger also when it reports version 0.
- A Missives job line written while playing another character is no longer shown.
- A request to end a marriage names the character it was made for, so it is never asked of another character's save (needs the Relationships update).
- A child's memory never keeps adult words: in a group talk with a child, sentences with sexual wording are left out of the child's own memory (never the shared one), with no feeling, promise or story from that talk. A child in the talk no longer repeats or answers an adult line said in front of them.
- A name you tell an NPC ("My name is ...") stays in their memory of that talk, even while a hood hides your face; before, it became "the hooded stranger".
- A talk in which an OStim scene with that NPC ended is saved with the intimacy flag.
- Lines OStim Expansion queued during a scene (pace, close to climax, reactions) are dropped once the scene's end line is there, so the end of a scene no longer reaches the model with out-of-date directives.
- Menu dialogue: a summary reply cut off by its token limit still makes the menu memory when its text came back whole, so the same lines are no longer shown again in the next talk.
- An NPC who joins your party mid-talk gets the follower orders in that same talk (before, "go home" was agreed but nothing happened until the next talk).
- Console box: says "Living World Console" and that the commands run in your game.
- ShareConversation never passes on a talk that showed intimate dialogue menu lines, also when that NPC's memory of the menu lines was saved first. A gift in a group talk now gets its gift note in each witness's memory.
- The Characters page file, Now paragraphs, the save's talk timeline and the Console log are never saved over after a read that failed (a sync tool or an antivirus holding the file). Before, one failed read could empty the Characters page and the game's flag file (Intimacy: never, Ignores Absolute Commands), or a Now paragraph's text, lock and gaps.
- With World: a Jarl or a steward is now offered the crime actions (settle a bounty, take a crime report), not only guards. The NPC file says who may (authority); needs the World update.
- Scanned mod fact files and their on/off switch are replaced in one step, so a talk started during a scan never reads a half-written file.
- The world log reads a marriage, crime, fight, custom event or command file again when reading it failed midway, instead of skipping that version until the file changed.
- Mantella's ShareConversation action ("I'll tell Lydia about this") now works: the NPC told remembers the talk as something the sharer told them. Before, the share was dropped.
- With World: a merchant whose chest World could only read in part (more than 150 entries) no longer says a ware you ask for is not in his shop; his list is called a sample then. Needs the World update; with an older World the list is always called a sample.
- A talk start no longer waits for a summary of the earlier menu dialogue: the first reply comes at once, and the dialogue is remembered in the background (and not summarized a second time when the talk ends).
- Older memories that are shortened by the summary model no longer hold that NPC's memory file during the call, so a talk start never waits on it.
- An NPC whose old Mantella summary files could not be backed up (a long path or a read-only backup) now gets Living World memories; before, every talk logged their memory as locked and saved nothing.
- Meaning search no longer fails now and then when two lookups run at the same moment (that request fell back to keyword search).
- With World: buying from a merchant by talking is fixed. On trade talk the merchant now gets his whole ware list with shop prices when it fits (up to 100 wares), and a ware you name is told with its count and price, so a ware he has is sold with the Trade action instead of opening the barter menu. The day's trade recap at the start of a talk no longer reads as gold or goods handed over in this talk.
- Menu dialogue: an unreadable acknowledgement file is left as it is (with a warning in the log) instead of being replaced by one NPC's mark, which lost every other NPC's marks.
- Speed testing: the voice stage is timed for every voice service, Direct AI Connect's XTTS included, not only for services that keep Mantella's base method.
- A memory merged into a count ("and 2 earlier times") no longer leaves its old wording in the older memories, where it could come back twice or return after being forgotten.
- After a memory is forgotten, a very large archive is no longer sent whole to the summary model to rewrite the older memories; only the newest part is sent.
- Meaning search: a slow first download of the memory model is no longer started a second time after two minutes, which broke both downloads.
- A gift note or merge count on a group memory is kept after a reload.
- The background summary of earlier menu dialogue no longer holds that NPC's memory while the summary model answers, so news, forgetting and talk saves for that NPC never wait on it.
- The end of a talk waits at most 5 seconds, once, for an earlier dialogue summary still running, and takes the lines into the talk's own summary then; the late summary is dropped, so those lines are never remembered twice. A departing NPC no longer waits at all.
- ShareConversation: a child, or anyone the game has not confirmed as an adult, is never told about a talk, and an intimate talk is never passed on. Two shares in the same game hour are both kept.
- An NPC who has only met the hooded player no longer learns their name from a fight account, a fight memory, the background menu dialogue memory, the note other NPCs get about them, or a strong mage's sense of who cast a spell. A killing first logged by name is told as a hooded stranger's once World reports the hood.
- "How long they have known the player" no longer counts forgotten talks or talks from a later save.
- Promises from talks set aside by loading an older save no longer take open places or lapse the loaded save's own promises; a broken-promise memory belongs to the save that noticed it.
- Earlier menu dialogue in a group talk goes to the right NPC when one name ends with another ("Guard" and "Captain Guard").
- Recalling a memory again on the same day no longer makes every reply reread the whole memory archive.
- Importing a Living World export checks that every file lands inside its target folder.
- With Relationships or Followers removed, their old marriage and party values in an NPC's file are no longer trusted.
- An NPC file written for another character is not used for standing (close, intimate, married, follower) until the game rewrites it at the talk's join.
- A lover who visits a player house is no longer saved as living there; only a spouse is.
- The report box says the report can hold the character's name and typed wishes and Absolute Commands, so it can be checked before sharing.
- A memory could be saved as raw text with brackets and quotes when the summary reply was cut off; the complete part is now read, and a memory already saved that way is shown and used as plain text.
- With World: what an NPC said with you in the game's own dialogue (Mantella running or not) becomes her memory at her next talk, however many days later: one memory per day it happened, dated, before she says a word. Talk from a mod whose scripts start scenes is kept as an important memory and updates her Now paragraph. A store that fills up while Mantella runs is summarised in the background. A scene from OStim Expansion that ended before any talk becomes her memory at once.
- With World: an NPC who picked up an item during a talk still knows how much gold she carries.
- Custom events stay true: one reaches the NPC as something that already happened, no gift menu or trade action opens for it on the next reply, and a gift menu or offer that came to nothing no longer makes the NPC (or their memories) say it never happened. Gold, marriage, home and follower status are still only real when the game says so.
- Taking back a custom event (undo or the Events page) also takes the NPC's reply to it out of the talk and out of its memory. Undo right after a trim mid-talk also hides the memory the trim wrote. Undo at the start of a new talk no longer takes back the last talk's event.
- Recognition: an NPC knows whether they recognise you under a hood already in the greeting. Someone who knows you well (a follower, your spouse, someone under your spell, someone you have talked with several times) always recognises you, and a command given during a talk corrects the greeting. Talks with you in a hood, and news about you, no longer count as knowing you: memories, feelings and the Now paragraph of a hooded meeting say "a hooded stranger", never your name, until they learn who you are.
- First meeting: the greeting waits at most a second, only for the game's age check on a newly met NPC (if it never comes, nothing adult is offered); a value the game writes later counts as its safe one (not in a scene, not close). An NPC met before gets no wait at all.
- A follower's outfit change is one short line saying what they newly put on, instead of dozens of equip, unequip and drop lines, whatever the name's case; a weapon they draw keeps its own line.
- Your own world, crime and fight files were left out after loading a save as if they belonged to another character.
- The home line names the town ("Hod and Gerdur's House, in Riverwood"), never the hold as if it were a town.
- A prompt rule that is too long is no longer cut in the middle of a sentence: only whole rule lines are sent.
- Command and release lines can no longer be taken for a speaker's name (an NPC once said nothing at all).
- Timed absolute commands no longer wear off at once after loading an earlier save, or because of a command queued in another save. A command whose check was cut off (Mantella closed during it) is read again instead of staying "checking".
- Forget commands no longer hide more older memories after every talk; they only look at the talk just saved.
- Memory: a broken archive file is closed at once; a memory hidden while a talk was being saved no longer loses that talk; a hidden memory no longer comes back through repeated normal-menu dialogue, and its promises leave the prompt with it; a fight is remembered once, and saving it no longer cuts the oldest memories; the spell mark stays on a memory after it folds into the older memories; hidden memories keep their place in the list; memories never end on a cut-off event line; old-memory search stays fast with very large archives.
- The memory search model logs each loading step and is started again if a load never finishes.
- Status page: Tokens and cost and the Prompt preview show this session's replies when the page is opened or reloaded (Refresh after talking); each row holds the numbers of its own reply, and money shows to 4 decimals.
- The Living World pages no longer hang on "Loading..." for minutes: the Status page has no self-refreshing parts any more, and a value that cannot be read shows a short note instead of stopping the page.
- Fight accounts (with World) never tell a follower or your own summon that your magic was an attack on them.
- The Intimacy setting stays in step between the MCM and Mantella's Settings page both ways.
- Action arguments reach the game in the type each action declares: a number sent as text crashed the game (seen with Trade, count 0).
- An NPC whose purse changed during a talk is told the newest amount, not the one from the start of the talk.
- With OStim Expansion: an NPC the scene action is not offered to (Lovers only and not your lover, or Intimacy: never) is told so as a game fact, so they no longer agree to a scene that cannot start.
- The Absolute Command help in the MCM points to the NPCs page and the hotkey's menu for releasing a command.
- The Console no longer freezes Mantella while it writes the commands (with the next Mantella - Direct AI Connect).
- Status page: "Setup not run" now says what to do: run the setup with the Living World hotkey (nobody targeted), then save your game. Setup lives in the save, so loading a save made before it shows this again.
- An NPC asked to rate their appetite (Arousal) or favourite positions (OStim Expansion) no longer speaks the rating as their line ("I'll rate her appetite silently and hand over the gold."). The request is no longer an event in the scene: it goes with that one reply as a note for the action only, and the reply answers what you said. A new rule line: a reply never announces actions in place of dialogue.
- With World: a merchant no longer refuses a ware only because it was not among the few named to him: the list is a sample, he sells what you ask for with the Trade action, and the game refuses it if it is really not in stock. After his barter menu opened (it restocks his chest) or a sale, he is told his stock has changed and still tries the sale.
- With World: fight accounts no longer say you fought or killed when you never attacked (an aura or cloak of yours touched the enemy). Needs the new World.
- With World: an NPC whose purse changed during a talk is told so as a plain fact; the old wording was once spoken back as reasoning about her ("She just picked up 100 gold, so she can cover thirty").
- The log notes when a rating request is sent as an action note ("Living World: rating request for ... sent as an action note").
- Short bios: a rule sentence that starts by pointing back ("To such a person ...") now keeps the sentence it points to, and a line on how someone reacts in a situation ("If approached at the Thalmor Embassy: I'm surprised to see you") is kept with the situation. Stored short bios are written again.
- Short bios: a short bio may no longer add {player_name} where the bio says "the player", state as fact what the bio gives only as a rumour, or list a word from someone's spoken line as their insult. Stored short bios that fail these checks are written again.
- Menu dialogue Mantella already showed in a talk is no longer made into a second memory at the next talk.
- Menu dialogue and scene memories use the same day numbers as talk memories (a talk the same day no longer reads as yesterday).
- Scenes from before a talk are remembered in the NPC's own words with their game day and hour, not with a fixed "less than an hour ago".
- Mod fact lines are in the first talk with an NPC, not only from the second.
- A gift was counted twice (600 gold saved as 1200). A gift is always in the memory, and kept as long as other gifts, also after a short talk.
- An NPC who does not recognise you under a hood sees "the hooded stranger" in menu dialogue, its stored dialogue, scene memories and mod fact lines, never your name. An NPC who has been intimate with you recognises you, hood or not.
- Scenes from before a talk reach the memories again: they come with the talk's second message, and are then added to the memory of the dialogue that led to them, or saved as their own memory.
- The game's own dialogue keeps your words where the game did not record your topic but Mantella's own copy of the same dialogue has them.
- Memories and Now paragraphs are written in the NPC's own words ("I") and keep no "less than an hour ago": the day and hour are stored, how long ago is worked out when shown.
- Only the earliest memory of you is marked as how you met (the memory of the game's own dialogue or a scene counts).
- A short small talk keeps what you said, without the event lines in brackets.
- An NPC who does not recognise you under a hood never sees your name: "the hooded stranger" also in the hood line itself.
- A Now paragraph is no longer written from a memory of a loaded-away later save.
- A death counts as close only when the dead was family, household, someone they work with, or a fellow follower; a stranger dying nearby is ordinary news.
- A scene from before a talk is no longer lost when that talk ends early (for example when the voice server is down): OStim Expansion sends it again at the next talk until it is in a memory, and it is never stored twice.
- The greeting already knows the game's own dialogue from before the talk (its memory is made before the prompt).
- A scene sent again that is already in her memory is no longer shown to the NPC a second time.
- Scenes in a memory read as the NPC's own words: "Player climaxed twice and I climaxed once." instead of the game's list.
- Talk start does less: a module asking for an NPC's file to be updated rewrites only the fields that change, the mod facts are read once per join, and events are registered again only on older saves.
- Prepare NPC data ahead (speed testing) prepares only an NPC you keep aiming at for a moment, close by, and never while that NPC is joining a talk.
- A talk's number is no longer closed by a late "talk ended" from the talk before it.
- The Living World hotkeys follow the MCM after each loading screen and when the MCM closes, instead of a check every 10 seconds.

## 1.2.2 (2026-11-14)

### New
- The All in One download has its own update check: Status shows one line when a newer All in One is on Nexus.
- With World: fight accounts for each NPC who fought near you, in the newest message while World keeps them, and one memory entry for a fight worth remembering. Three new settings on the MCM's World page.
- Memory keeps every memory: older ones still fold into the short "earlier" note, but each stays whole in a per-NPC archive (`<NPC> - <ref id>.archive.sqlite` next to the memory file). The first load of an old memory file copies it to `upgrade_backup` first.
- Each memory is rated in the same summary request (importance, emotion, type, tags). Small talk fades within days, important memories over months, open promises never; when the budget is tight the strongest memories stay.
- Older memories come back when a talk is about them: by meaning with a small local search model (all-MiniLM-L6-v2, 23 MB, downloaded once with a checksum check, run on the CPU), by keywords without it.
- Hidden memories: a memory can be taken out of an NPC's mind without deleting it. The Memory page lists hidden ones greyed out with an Unhide button.
- Stock barks and normal-menu lines heard over and over no longer fill memory.
- Optional follower diary (off by default): one short diary memory per game day, one extra summary request a day.
- Four new memory settings: Bring back older memories, Download the memory search model, Leave out chatter, Follower diary.
- Custom events (Mantella's Add Custom Game Event hotkey, N by default) are listed per save and NPC on the Memory page, where each can be edited or taken back. In a talk that is still going on the change applies from the next reply and goes into its memory; a memory already written from it is hidden (Unhide brings it back) and rewritten without the event, or with the edit, in one short request per NPC.
- Silent custom events: start one with `silent:` and everyone present knows it happened and remembers it, but nobody answers it. A new setting makes every custom event silent; `react:` then makes one narrated. Type `undo` as a custom event to take back your last one in this talk.
- How NPCs have changed: a short note after each NPC's bio, written from their memories every few talks (sooner after something important), in one summary request. Their bio and your character overrides are never changed. The Memory page shows the note to edit, lock or reset; two new settings turn it off or set how often it is written.
- Absolute Command: a new hotkey (G by default, MCM Overview page) opens a text box during a Mantella conversation. What you type ("I cast a spell that makes you forget the robbery", "You will follow me and obey without question") binds every NPC in the talk above every rule, their personality, relationship and memories, and they answer it at once without you speaking. It stays with each NPC until you remove it on the Memory page, or for the hours it names. A command to forget something hides the memories that fit it (nothing is deleted); removing the command or its hours running out brings them back. The NPC does not know anything was done to them unless the command says so. Never works on children, and it does not unlock actions the action gates hide. Three new settings on the Memory page: how long commands last, whether one short summary request reads each command, and how many memories one command can hide.

### Changed
- With the next Mantella - Direct AI Connect update, on Anthropic (Native, cached): a third cache point after the Living World rules, so the action list and rules are read from the cache when you start talking to another NPC with the same actions within 5 minutes, instead of being written again. Older Direct AI Connect versions use the two cache points as before.

## 1.2.1 (2026-11-09)

### New
- Survival is on the module map and in "What each module does".

## 1.2.0 (2026-11-09)

### New
- Debug menu (MCM page, on by default): pick the last NPC you talked to, then set their relationship rank, M.A.R.A.S status and affection, and arousal, see what they can do right now, and reset everything you changed.
- New "intimate" check, used by the intimate actions: a lover, close in Relationships, an open arousal group, or the player's own Allow intimacy choice.
- Close and intimate actions are never offered while a child is in the conversation.
- The stock Inventory and Attack actions can be limited to followers.
- Settings page: one Living World tab with Status, Characters, Memory and Settings sub-tabs. Memory can be filtered (talked with, custom NPCs, followers) and the delete section is smaller.
- Module map: a module with an update on Nexus is drawn in its own blue colour, and the map refreshes by itself every few seconds, so the AI model box turns green as soon as a reply comes back.

### Fixed
- In a group talk, someone joining late dropped everyone who was already there, including a child, so close or intimate actions could be offered with a child present.
- A talk started a few seconds after another one lost all its speakers, so a friend could not be offered a hug.
- The debug menu's "What they can do now" unloaded the shared NPC file.
- The Status page said loading a save was enough for game data to show; it now says to talk to an NPC first.
- The Save player description button was too narrow for its text.
- "Asked before" tracking rewritten, plus smaller fixes found in play testing.

## 1.1.7 (2026-11-04)
- Fixes a crash at the end of setup in Skyrim VR.
- Now requires powerofthree's Papyrus Extender: install it first.
- Living World Main Status names required mods that are missing.

## 1.1.6 (2026-11-03)
- The setup summary no longer scans the whole save, a possible cause of a crash when setup finishes.
- MCM: new Overview page with the settings and module checks; Module status page removed; pages fill top to bottom; the opening screen says to pick a page.
- Update Arousal to 1.0.1 too so rated NPCs appear.

## 1.1.5 (2026-10-31)
- Living World Setup power: does what the hotkey does. Cast it at an NPC to set their temperament, or at nobody to run the setup. For controllers and hotkey clashes.
- MCM toggle: Setup power in magic menu (on by default).
- The setup reminder and the setup result ask you to save the game, since the setup and temperaments live in the save.
- Troubleshooting report shows the real version.

## 1.1.4 (2026-10-30)
- The example memories in the Memory tab use Player instead of a character name.

## 1.1.3 (2026-10-30)
- Update check runs every 3 days by default (set the days in the settings tab; 0 turns it off).
- Updates are listed under What needs attention in their own colour; the module map shows status only.
- New player presets that describe only your character: Traveller (default), Sellsword, Quiet stranger, Scholar. Fame, Dragonborn status and guild ranks come from World and Knowledge instead.

## 1.1.2 (2026-10-30)
- Update check: the Hub asks Nexus whether an installed Living World module has a newer version and shows it on Living World Main Status. Only the mods' Nexus IDs are sent.
- New module map: Skyrim, Mantella, Direct AI Connect and the AI model on the left, the Hub in the middle, one arm per module on the right. Hover a box for the reason behind its colour.
- The AI model box turns green once a reply comes back this session.

## 1.0.0 (2026-10-26)
- First release.
