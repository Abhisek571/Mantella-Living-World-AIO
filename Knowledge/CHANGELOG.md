# Changelog

Every change to Mantella Living World - Knowledge. The Nexus page lists only the main changes for each version.

## 1.2.2 (2026-12-04)

### Fixed
- Followers remember the places they have been with you. The list was never filled, so they could say they had never been inside a place you explored together.
- A world knowledge fact whose conditions have a typo no longer becomes known to everyone when you save something else in its pack. The conditions stay as they were written until you fix them.
- World knowledge packs written with JSON conditions keep their meaning when saved from the page: "not" with a range of quest stages, and a quest stage together with done or not done.
- Which packs and facts are on, and the budget: a damaged choices file is copied aside before a change is saved, and one in use by another program is left alone and the page says so. Before, one click could lose all your choices.
- The On tick with Save fact counts again for a fact you had switched with Turn fact on/off.
- Names heard right are no longer corrected when they are the plural or singular of a known name (Argonians, Greybeard), the word Mortal, or an NPC the lore database does not list (Elsif, Rongeir, Fringar).
- An NPC in a talk longer than five minutes keeps what they know through their factions, travels, skills and spells when someone else joins.

## 1.2.1 (2026-12-04)

### Fixed
- Names of followers and other modded NPCs are no longer taken for a misheard lore name (Auri became Thonar, Kaidan became Gadnor, Vilja became Valga), which made NPCs bring up people nobody had mentioned. Only well-known Skyrim names are guessed now, and only when the spelling is close too. A name the talk already holds (the people in it, the NPC's bio, their replies, who is nearby) is never changed. Misspelled names of lesser-known people are no longer corrected.

## 1.2.0

### New
- Misheard names are fixed before the lore lookup: when the speech recognizer writes a near miss ("Marketh", "Twema", "on Dolma"), it is matched by sound to the lore name (Markarth, Dwemer, Ondolemar), the lore for it is found, and the NPC is told what you most likely said (about 15 tokens, only when a name was fixed). Known names and ordinary words are never changed, and an everyday first name (Marcus, Serena) is only changed into a well-known Skyrim name, never into an obscure one that sounds the same. Works with any speech recognizer, and for typos.
- Speaking to NPCs: the speech recognizer is told the Skyrim names you are likely to say (the holds and towns, groups, peoples, gods, well-known people, and what the talk was just about), so "Dwemer" or "Markarth" is no longer heard as a near miss and the lore for it is found. Only the recognizer gets this list, not the AI, so it costs no tokens. Needs Mantella - Direct AI Connect with the mic_prompt hook.
- Knowledge levels: each NPC only hears what fits how much they know about their village, their hold, Skyrim and Tamriel, and about politics, magic, the Daedra, ancient lore, the underworld and the wilds. A farmer no longer gets the deep lore about Alduin, a child no longer gets the list of the nine holds, while a court wizard, an ancient vampire or an NPC you rated 5 in ancient lore gets more of it. Levels come from the NPC's knowledge profile (job, standing, schooling, travel, guild) unless you set them on the NPCs page. Common knowledge lines and knowledge pack entries can carry an area, a topic and a depth; entries without them reach everyone as before, and secrets still go only to those in on them. Needs the Integration Hub; it can be turned off with its knowledge_levels setting.
- NPCs without a shipped knowledge profile (most modded NPCs and followers) get one from the game: their home town, hold, vanilla job, guild or side, and race. They now know their own town and hold well, neighbouring holds a little, and far places only by name, instead of getting no knowledge rules at all. A follower without a home in Skyrim (for example from a new-lands mod) gets no made-up home line. These NPCs never get the knowledge lines or secrets of a vanilla NPC who shares their name. Needs the Integration Hub's NPC files (any recent Hub); with an older Hub nothing changes.
- Places been with you: when you change location, followers and other teammates near you remember the place (up to 200 places each, saved with your game). They no longer say they have never been inside a place they cleared with you, and they know it first hand.
- Who rules the hold now: when the civil war gives a hold to the other side's Jarl, everyone knows who rules it now and whom they replaced, and how many days ago it changed hands (when the change happened after this update). Nothing is added while every hold keeps its starting Jarl. After the war, people expect Elisif to be named High Queen, or Ulfric High King.
- Skills and spells: each NPC in a talk knows their own best skills (up to three) and the spells they can really cast (up to four, the strongest first). A warrior no longer offers to heal you with a spell he does not have. An NPC whose best skills include a school of magic is never told they know no spells.
- New knowledge pack "Hold news" (on the World Knowledge page, on by default): what is wrong in a town right now, for everyone there, until its quest is over: the nightmares in Dawnstar, the market murder in Markarth, the Butcher in Windhelm and the house fire in Morthal.
- Knowledge that names dead people stays true: when someone an NPC's knowledge talks about has died, those lines are left out (Hulda no longer says Saadia will fetch the mead after Saadia was killed). Lines about the death itself stay.
- New knowledge pack "Your homes" (on by default): townsfolk know when you have bought the house in their town (Breezehome, Proudspire Manor, Honeyside, Vlindrel Hall, Hjerim). Knowledge packs can use a new condition "owned: Plugin.esm|0xCellID" (the player owns that house) and write {player} for the player's name.
- NPCs understand questions about the place you are in: "who runs this town?", "who's the Jarl here?", "where's the inn?", "tell me about the temple", "what is this place?" now get the right lore, and "who rules there?" works for a place just mentioned.
- Follow-up questions: "tell me more", "what else?", "who are they?" or "where is that?" continue with what you were just talking about, including names the NPC mentioned in their last reply, without repeating what they already said.
- Each NPC knows their own town: who rules it, the inn and its keeper, the temple, the smith, the steward and one place nearby that folk avoid. Children and others who know their village less well get fewer of these. After the civil war they name the new Jarl, never the old one.
- NPCs are honest about what they half know: facts they only heard start with "Has heard" or "Rumour says", and when they know nothing about a name you mention beyond the name itself, they are told so instead of making something up.
- World Knowledge page: hover over a button to see what it does, what it saves or changes, and whether it asks first.

### Fixed
- Children are told they are children by their game record, not by words in their story: Dagny, Skuli, Gralnach, Aeta and young Sond no longer think they have a grown-up job, and Hroki in Markarth is no longer treated as a child.
- Sond and Asta, the Kynareth pilgrims in Eldergleam Sanctuary, are no longer called bandits and know the sanctuary from inside.
- Lord Harkon knows his own plan for the Tyranny of the Sun.
- Knowledge for a city (for example "location: Whiterun") now also reaches NPCs inside its inns, palaces, shops, temples and houses, such as the Bannered Mare, Dragonsreach or Understone Keep.
- "It's late" no longer counts as talk about a death, so lines naming someone who has died are left out as they should be.
- Lore lines no longer include wiki lists of residents or shops ("Alding - A Pirate of the Blood Horkers"), never send the same fact twice in one reply, and a question naming two places now gets something about both instead of only the first.

## 1.1.2 (2026-11-24)

### Fixed
- Lore lookups read only what the player said: names in Mantella's list of nearby people are no longer looked up as if the player had asked about them, so an NPC no longer volunteers "I know nothing about Pedro".

### Changed
- Code cleanup: long functions split into smaller steps, condition checks in a lookup table, files closed after reading, more tests. No change in game behaviour.

## 1.1.1 (2026-11-18)

### New
- World knowledge: facts bigger than one NPC that only some NPCs know, in knowledge packs (JSON files that mods can ship). Conditions: location, hold, faction, named group, quest stage, global, joined with and/or/not. Mode "always" or "relevant" (only when the talk touches it).
- World Knowledge page: turn packs and single facts on and off, write your own packs, edit named groups, import and export packs, set the budget. With the Integration Hub 1.2.3 or newer it is a page inside the Living World tab; with an older Hub it is a tab of its own.
- The plugin reads factions by form id, quest stages and globals for world knowledge when an NPC joins a talk.

### Changed
- Shorter description for MarkOnMap.
- knowledge_checked.json keeps only the faction lists of NPCs in the current talk instead of every NPC ever met.

### Fixed
- A world knowledge fact under a "not" condition is no longer given to everyone before the game has checked them.
- An NPC who shares a name with another NPC but has a different base record no longer gets that NPC's knowledge or secret.
- A secret is marked as never said in front of others whenever the talk has more than one speaker, also at a group talk's first request.
- Lore lines that repeat an NPC's own knowledge are no longer sent on the first reply of a talk.
- MarkOnMap: an NPC only marks places in their own hold or a neighbouring one (where they live or where they are), plus the cities and towns everyone knows; Solstheim places only from Solstheim. Before, anyone could mark any place in Skyrim.
- The game's own files (conversation and NPC files) are read without regard to the case of their keys, as the Integration Hub does. A key the game wrote as "Name" or "Player" instead of "name" or "player" no longer leaves an NPC without their knowledge profile.
- A mod NPC who shares a name with a vanilla NPC (a second "Astrid") no longer gets the vanilla NPC's profile, knowledge or secret.
- NPCs from light plugins and NPCs whose base id starts with zeros now get their knowledge profile.
- In a group talk each NPC gets their own lore lines; the second speaker no longer gets only what the first one left over.
- At the start of a talk, the NPCs Mantella is answering for are used, not the speakers of the last talk.
- Names said with 's ("Ulfric's") now bring up lore about that name.
- Names with an apostrophe or hyphen (Ri'saad, Brand-Shei, Gray-Mane, J'zargo) now bring up lore, also when written without it ("Risaad", "Gray Mane").
- Lore now loads when the mod folder path contains a #.
- Everyday words such as "goat", "first", "master" or "soldier" no longer bring up lore about a wiki page of that name.
- An NPC from a light plugin whose id ends like a vanilla NPC's no longer gets that NPC's profile, knowledge or secret.

## 1.1.0 (2026-11-09)

### New
- Secrets: NPCs can know things that are not common knowledge, and knowledge tied to quests counts too.
- Observation data for every NPC, which World uses to tell whether an NPC would recognise you.
- Mark on map: hidden places (Sky Haven Temple, the Sanctuaries, Castle Volkihar, Nightingale Hall and others) are only marked once their quest has started, and each NPC marks one place a day.

### Fixed
- Lore topics, hidden entries and who-knows-whom fixes.

## 1.0.0 (2026-10-30)
- First release. Requires Mantella Living World - Integration Hub.
