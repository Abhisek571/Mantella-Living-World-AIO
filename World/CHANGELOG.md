# Changelog

Every change to Mantella Living World - World. The Nexus page lists only the main changes for each version.

## 1.4.1 (2026-12-04)

### Fixed
- A murder, an attack, a death or a cleared dungeon from after the save you loaded no longer becomes news.
- A follow contract for one day always ended as served in full, even when the follower never came along. Now you are asked what happened, and only the time served is owed.
- A debt or contract with a name several people nearby share, like Whiterun Guard, went to the first one found. Now it goes to the one you look at, or to the only one nearby; otherwise nothing is made.
- Paying part of a debt between two NPCs while collectors were on their way cost you the old full sum. They now ask for what is left, and gold paid over that comes back.
- Collectors who needed more than 3 days to find you forgot your answer: the debt you paid or took over stayed open.
- Gold you gave an NPC and then took back from their inventory no longer counts as theirs, once they are next looked at (in a talk, or on the daily look at their debt). Gold you store on them later stays yours.
- Paying back a loan of Septims on Credit on an interest day could tell the NPC it was repaid in full while the new interest was still owed.
- Trading by talk finds every item: with more than 150 kinds of things in a pack, the one meant could be missed or another one handed over.
- Taking back a typed debt removes only that debt. Before, with other debts between you and the same person, it could also lower a real loan or forget what they owed you. Gold already paid stays paid.
- Two NPCs from different mods whose ids end in the same digits no longer get each other's deeds, debts and goods.
- Loading a save from shortly before you typed a debt or contract no longer asks about it there.

## 1.4.0 (2026-12-03)

### New
- Debts you type are real. "Lydia owes Bellator 1,000 gold for the horse" in a custom event with deal: or in an Absolute Command asks you once whether it counts, and then the game keeps it. Between you and an NPC it is an ordinary loan (Septims on Credit keeps it when installed); between two NPCs World keeps it. Children never have debts. Needs the Integration Hub update.
- NPCs pay their debts to each other from gold that is theirs: what you gave, lent or paid them, and from the due day on what they carry. Gold you stored on a follower, or on somebody who once followed you, is never touched.
- Give gold to somebody who is owed some, and you are asked whether it goes towards that debt, and whether the debtor then owes you.
- An unpaid debt between NPCs brings a letter, and from 3 days late collectors, every 7 days. They only talk. With Septims on Credit 1.3.1 they come to you when the debtor travels with you, and you can pay, take over the debt, or stay out of it.
- You can name somebody you never talked with, by full name or first name ("Nazeem", "Maven"). A name several people share, like Whiterun Guard, is not used. Needs this version's MLWW_Listener.dll.
- Contracts: "Lydia travels with me for 7 days for 1,000 gold, paid at the end" or "I will kill the bear for 500 gold". Paid now or at the end. A follower who leaves early is owed only the days served, or owes you the rest back. For a job you are asked on the last day whether it was done.
- Both people know their debts and contracts, and what became of them, for 7 days after they end.
- Septims on Credit's Debt Notebook (1.3.1) also lists who owes you, open contracts and debts between NPCs.
- New switch debts_real in world_settings.json (missing = on; off: typed debts stay stories).

### Changed
- Nobody walks up to you for gold any more. A lender whose day has passed sends a letter with the courier: pay, ask for 7 more days, or leave it. Once for each due day, at most three times. The switch loan_collect now means the letters.
- Gold borrowed in a talk follows the interest days set in Septims on Credit's menu (1.2 or later).

### Fixed
- A debt with somebody you also had a loan with in Septims on Credit was counted twice.
- Gold you lend to somebody you owe, or the other way round, is set off against the older debt, which keeps its day.

## 1.3.0

### Fixed
- A crash at the start of a talk or a trade: the script function that looked for a merchant's chest could crash the game. The plugin looks it up now. Update the DLL and the scripts together.
- Party banter on walking into a city or an inn never happened: the trigger ran while the loading screen was still up and was always dropped. It now waits for the new place to show, then speaks after the quiet that follows a loading screen.

### New
- With the mod Septims on Credit installed, you can borrow from merchants, dodgy lenders and stewards by talking: haggle over the interest, ask for more time and pay back, all in the talk. The courier collects.
- An NPC you owe can give you more time to repay when you ask for it.
- New switches for the Integration Hub's Annoyances page, in world_settings.json (1 = on, 0 = off; a missing key is on): crime_report (off: a guard adds no bounty on a witness's word), personal_lines (off: NPCs no longer bring up catching you stealing, you wearing something stolen from them, you waking them or striking them; gifts and trade are still remembered) and meeting_changes (off: no "since we last met" news and no local-face line).
- A fight that only you and your party fought stays with those who were in it, also with "Include bystanders" off (its default): each fight's record now says whether onlookers were recorded, so the Integration Hub knows nobody else was listed. Needs this version's MLWW_Listener.dll.
- Banter and NPCs who come over to talk follow the Hub's new Chattiness setting, and a walk-up or banter that could not start no longer uses up its turn.
- Who travels with you: an NPC you meet again on a later day hears who was at your side last time and is not now (or has died since), and who is new. Party members are not told this about their own party.
- Local face: townsfolk in their own town hear once whether you are a new face there, have been around on a few days, are a familiar face of some weeks, or own a house there (the five city houses). Days are counted from this version on, so someone who met you before is never told you are new.
- What the NPC is doing: at the start of a talk the NPC is told what an onlooker sees: asleep, or the chair, forge or other furniture they were using, and whether they are at home, in their own shop or in their own inn. Inside their home between 10 at night and 6 in the morning they are also told you are there at that hour; never in an inn or shop, and never for your household, party, a lover or a close friend. Not in party banter.
- Bribes and reports remembered: a guard who took your bribe, or whom you talked into letting a bounty go, remembers it for 30 days, and a witness remembers reporting you. A repeat bribe costs the same as the first.
- Gifts in use: an NPC you gave a weapon, armour or jewellery to is told once when they wear it and once when they no longer have it, and when you wear something you got from them by talk.
- A gift that suits their trade (ingots or weapons to a smith, ingredients or potions to an apothecary, food to an innkeeper, soul gems, tomes, staves or scrolls to a court wizard or spell merchant, gems or jewellery to a jeweller, clothes or hides to a tailor) counts double, and the gift menu result says so.
- Loans: the Trade action takes loan_days with give_gold or ask_gold. Borrowing asks you Yes/No first and works with strangers too; lending to an NPC works the same way round. The debt is kept as an exact fact, later gold the other way pays it off first, and a lender whose repayment day has passed walks up to ask for it (once a game day, at most three times; the usual wait between approaches applies).
- Powers seen in town: shouting, raising the dead or turning into a werewolf or vampire lord inside a city, town or settlement is seen by the people close by (not your party), and they remember it for a day and a half.
- How undressed you are: an NPC who sees you is told once per change whether you walk around in your smallclothes, topless, naked below the waist or naked (exact with Advanced Nudity Detection; without it only "no body clothing"), and when you are dressed again. Not while you sneak unseen. Switch: undress_line in MantellaLivingWorld/world_settings.json (a Hub MCM switch is planned).
- Party banter: party members speak when you arrive in one of the big cities (once per city a week) and when one of them comes back to their own town (once per member a week), at most twice a game day. Needs two party members, as all banter does.
- Dark Brotherhood Reformation: sparing a target in its alternate contracts (Nilsine, the Gourmet and Anton, Narfi, Ennodius, Beitild, Hern and Hert, Lurbuk, Deekus, Ma'randru-jo, Anoriath, Agnis, Maluril, Helvard, Safia) is told to the people involved. The Brotherhood is never told.
- Cleared dungeons are written for the Hub's world news (the place, its hold, and your name only where you are famous). Needs an Integration Hub update to show up in the news.
- New switches in MantellaLivingWorld/world_settings.json (1 = on, 0 = off; a missing key is on), ready for the Hub's MCM: loan_collect (off: an overdue lender no longer walks up to ask for the gold; the debt is still known) and onlooker_remarks (off: no "you are in my home at this hour" line and no "saw you shout in town" line).

### Changed
- The "you are inside my home at this hour" line is told once a night per NPC, not at every talk that night.

## 1.2.2 (2026-11-24)

### Changed
- Code cleanup: long functions split into smaller steps, shared helpers for the offline checks, more offline tests. No change in game behaviour.
- The plugin DLL built from this source has not been tested in game yet.

## 1.2.1 (2026-11-18)

### New
- Ordinary dialogue with an NPC (the topics you pick in the game's dialogue menu and their answers, from any mod) is kept from the moment the game loads, also before Mantella's first conversation, so that NPC's next talk knows it. Nothing expires: the lines wait (with the day, the place and the mod they come from) until that NPC's next talk turns them into memories, however much later. Up to 60 exchanges per NPC and 200 NPCs; when an NPC's store is full, a base game line goes first. Needs the Integration Hub.
- Fights: every NPC who fought near you is told what really happened from their side (who fought, who died, how hurt each was, how much each did, close calls, rescues, magic and kills), during the fight and for 6 game hours after. A fight worth remembering is added to their memory. Drain or slow magic counts as yours only when you really cast a spell with that effect a few seconds before; an aura, ability, enchantment or perk you carry never does. Settings on the Hub MCM's World page: on/off, include bystanders, hours to keep.
- Trading by talk: NPCs haggle in words, and the game acts only when something really changes hands. One action, Trade, with the kind inside: give_gold, ask_gold, give_item, ask_item, offer_trade and take_gift (opens the game's gift menu). Anything you hand over asks you Yes/No first (not for an NPC flagged Trades without asking on the Hub's NPCs page). Followers, friends, lovers and anyone under an absolute command give and take freely; a stranger hands over gold or goods only as payment for what you gave them in the same talk. Only what the NPC really carries can be given, never quest items. Every trade checks that the gold or goods really arrived before anything leaves the other side; if the goods do not arrive, your gold comes back.
- Buying from merchants by talk: asking for one named item at a price ("sell me a torch for 5 gold") uses offer_trade, so you can haggle; "show me your wares" still opens the barter menu. A merchant is anyone in a shop faction with a merchant chest, wherever they stand: they sell from that chest, your gold goes into it, and the price is held to half to one and a half times the shop price. Anyone else is refused with a line. The barter menu keeps the game's own place and hours.
- Custom answer in the trade confirm box: type how much gold to hand over ("2000", "2,000" or "2000 gold"), another count of the item asked for, gold instead of the item ("50 gold"), or the price you pay a merchant (never under half the shop price). What really moves is what the NPC is told, so offering more than asked is a real surprise. You can never give more than you carry. Needs UIExtensions (a Mantella requirement); without it the box stays Yes / Not now.
- When you talk about buying, selling, gold or gifts, the NPCs here are told what they carry (gold and a few notable things). A merchant is told a few wares of each kind across prices (spell tomes and potions, not only soul gems and rings), how many more there are of each kind, and that the list is not complete, so he offers to check instead of saying he has none.
- Every action result goes back into the talk as an in-game event ("(Nothing happened: you have only 30 gold.)"), so the NPC knows whether it worked, and shows a short line on screen (switch: Action notifications, Hub MCM). A barter menu closed during a talk with that merchant is told to the talk.
- Killing or attacking a Thalmor: the people close by remember seeing it for 3 days, and a guard's crime report names the victim as Thalmor. Outside the big walled cities, and with no Thalmor or Legion soldier in the talk, they are told folk here do not much care. Bounties are not changed.
- Murders and attacks by you on ordinary people (not your party), and deaths of named people you did not kill, are kept for the Hub's world news: what happened, the day, the place with its town and hold, the victim and who was close by. One attack per person per day; a murder that day replaces it. Children are never listed as victims, and a child nearby is listed without a name.

### Changed
- With Mantella's Advanced Actions switched off, the trade kinds can no longer be triggered by keyword: Trade needs the kind, amount or item as a parameter. Only the gift menu still opens without them.
- The rule that gold and goods change hands only in the barter menu now names the trade actions too, and says that an offer that came to nothing never undoes something that already happened.
- SettleCrime and ReportWitnessedCrime show refusals on screen too, and follow the Action notifications switch.
- Quest scan: the full scan of quests no longer runs at every talk start. It runs after a save is loaded (a few seconds later; the saved values are written at once), after sleeping or waiting, and once a game day. Quest changes are picked up by the plugin and read in batches, at most once a minute. A scan that becomes due during a talk or a fight waits until it ends, and a request made while a scan runs is no longer dropped. Talk starts are faster.
- Trade action: a merchant sells a ware you ask for by name with offer_trade, at the shop price unless you agreed another, instead of opening the barter menu. The trade rule says a merchant also sells the shop's wares, not only what he carries.

### Fixed
- Saves made after the quest scan ran could not be loaded (the game crashed while reading the save): two script strings of over 5 KB (the quest progress JSON) were kept in the save. The quest progress and the outcome events now live in PapyrusUtil's storage. Saves already made with them stay unloadable; make a new save after updating.
- A wig or hair piece in the hair slot no longer counts as a hood: only a piece made to be worn over the head (helmet or hood keywords) hides your face.
- Trade and bounty boxes name the action: "Gold to <name>", "Item to <name>", "Purchase from <name>", "Bounty waived by", "Bribe to", "Bounty payment to", with amounts and prices.
- A save made while a crime row was being written no longer makes every later crime row wait 4 seconds. Kept dialogue menu lines of another character are never filed under this one after a damaged menu dialogue file, and each kept fight keeps the player it was fought by.
- The Thane or fame waiver and persuading a guard ask before they hand over stolen goods; saying no to the waiver goes on with the bribe or payment asked for.
- Items handed to an NPC by talk are credited at what a merchant would pay, a stranger's goods cost the barter menu price, and an item handed over as payment no longer counts as a gift.
- Before the first world scan of a save, no hood line and no "since we last met" snapshot are made from empty values, and a talk no longer waits for that scan.
- Only the player's spouse, adopted children and steward are described as living together as family; dating partners, lovers and the engaged are not.
- make_records.py writes the guard, steward and Jarl gate and notes of the crime actions, so running it no longer brings back the guard-only gate.
- The plugin never rewrites a file in place when a reader holds it open; it retries the safe replace later instead, without holding up its other timed work.
- A wrong-typed field in battles.json or menu_dialogue.json no longer crashes the game.
- Fight accounts are not rewritten at the main menu or on loading screens, and the player name in battles.json is never "someone".
- Settle a bounty and take a crime report are offered to Jarls and stewards too, as the actions always said. Needs the Integration Hub update.
- Trade refuses a negative amount, count or price, or one larger than can be traded at once, with a line in the talk. Before, a negative count became one item and a huge count became everything the NPC carried.
- The crime list waits for the other writer in steps the game keeps reliably, so two crimes logged at once both stay in the list.
- Kept dialogue menu lines are written once a couple of seconds after an exchange (and when you save or load), not once per line, so long conversations no longer cause small stutters.
- Loading an earlier save no longer deletes the kept dialogue menu lines of a later one: right after the load they are set aside, never shown in the earlier save's talks, and they come back as soon as you load a save from that time again.
- Hitting someone in a bar brawl is no longer remembered as an assault.
- An NPC who wanted to tell you about a quest (for example from Missives) no longer walks up once that quest has moved on or ended.
- The topic you picked in the dialogue menu is only read while the menu still lists it, which avoids a rare crash when the menu changes between choosing and the reply.
- When more than 8 other characters have kept dialogue lines, the one you played longest ago goes first, not the first by name.
- A combat flag that sticks with no enemy around no longer starts a new fight account every few seconds or rewrites the fight file over and over; a new hit or a hostile enemy starts the next fight.
- After loading a save, the quest scan always waits a few seconds instead of sometimes running at once during the load.
- NPCs who want to come over and tell you something are checked only when there is someone with something to tell.
- Fight accounts no longer carry over to another character loaded without restarting the game.
- Merchants: World now says whether it read the whole chest (it stops after 150 entries), so the Hub never calls a cut-off list the whole stock.
- After loading a save made while world.json was being refreshed, only one refresh runs (two could run at once).
- Whether a hood or helmet covers your face is now known before a talk starts, so the NPC's greeting already fits whether they recognise you.
- Fights: damage and kills count as yours only when you really attacked: a weapon or fist blow, or a spell you cast. An aura or cloak you carry no longer puts you down for damage and the kill in fights you never joined; such a kill is recorded with no killer.
- Ordinary dialogue: your topic is kept with a mod's own lines also when the game no longer holds your choice (most of a dialogue mod's lines had none).
- The hood line never names you to someone who does not recognise you: "the hooded stranger".
- Ordinary dialogue kept for one character never reaches another: each character keeps their own lines (other characters' are kept apart), and lines no talk used within 60 game days are dropped.
- Saving the kept ordinary dialogue no longer happens on the game's main thread, and the game's own files are not replaced while being read.
- A trap or stray arrow hitting you no longer starts a "the fight just ended" banter; banter looks for the party only when it will speak.
- An NPC who walked up to start a talk keeps their reason when that talk's end was missed and someone else spoke first.
- Two generic NPCs of one kind no longer share what they carry.
- A merchant joining a talk reads the shop chest once.
- world.json is never left marked as loading for the whole session.
- The separate trade actions of an earlier version are no longer listened for.

## 1.2.0 (2026-11-09)

### New
- Bribes and persuasion: settle a bounty with a guard by paying them off or talking them round (persuading needs Speech at least the bounty).
- Recognition: NPCs who have seen your face remember it, and your fame in the hold and Thane titles count.
- Meetings, NPCs taking the first word, and banter between party members improved.

### Fixed
- Theft and pickpocket reports removed; murder reports kept.
- A later murder elsewhere hid an earlier murder from that hold's guards; each hold now keeps its own.
- Gold counts are net per container, trades count both ways, counts never go below zero, and followers are left out.
- The event log is cleared when you load a save, and the event list is capped.

## 1.1.3 (2026-11-04)
- Opening a merchant's shop no longer crashes when the game's default Gold entry is empty.

## 1.1.2 (2026-11-04)
- The SKSE plugin is now also built for Skyrim VR; the older build stopped the game launching there.
- Party banter no longer uses the scan that crashes in VR.
- Now requires powerofthree's Papyrus Extender and Integration Hub 1.1.7. Skyrim VR also needs the VR Address Library.

## 1.1.1 (2026-11-01)
- Fixes "MLWW_Listener.dll: disabled, fatal error occurred while loading plugin": the plugin no longer needs the Visual C++ runtime installed, and a log file that can't be opened (for example a Documents path with non-English letters) no longer stops it loading.

## 1.1.0 (2026-10-30)
- New: what you did to each NPC, told to them when they join a talk: caught stealing from them or picking their pocket, wearing something stolen from them, waking them up, striking them, your gifts (gold included), trade with them today, and a merchant short of coin after buying from you.
- Deaths are recorded so Relationships can grieve.

## 1.0.0 (2026-10-30)
- First release. Requires Mantella Living World - Integration Hub.
