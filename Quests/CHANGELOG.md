# Changelog

Every change to Mantella Living World - Quests. The Nexus page lists only the main changes for each version.

## 1.0.1 (2026-12-04)

### Fixed
- With the module turned off, NPCs you talked to in the last hour no longer keep their quest facts and greetings.
- A quest greeting ("Any luck finding my sword?") is told once per character, not once for all of them, and it can come again after loading a save from before it was told. Greetings already told count for the character you play next.
- Quest lines and roles are no longer lost when Mantella reads the file at the moment the game replaces it.

## 1.0.0

### New
- Persuade, Intimidate and Bribe lines are marked as Speech checks. The game already picks the answer by your real Speech skill, and a bribe takes the gold from you (the NPC sees how much gold you hold).
- Say No to a line in the Yes/No box and the NPC stops offering it for a day. Bring it up yourself and it still works.
- An NPC that one of your shown journal objectives leads to ("Return to Farengar") knows what it is about when you walk up.
- Quest companions (Serana, Delphine, escorts) know the current step of the quest they travel with you on.
- Followers know the shown objective of the quests you track, as quiet background knowledge, not a reminder.
- After a line is used, the NPC is told what really changed hands (the items and gold you received or handed over), so they name the real reward.
- Thieves Guild and Dark Brotherhood lines wait for a private moment while a guard or other outsider could overhear. Your own followers count as trusted.
- The greeting the game would have an NPC open with at your current quest stage ("Any luck finding my sword?") is offered once per stage, not at every talk.
- NPCs who took part in a story quest you completed (any mod's, not radiant jobs) remember it for 30 days, with the part they played.
- New switches on the Integration Hub MCM's Quests page: Journal facts (journal facts and quest roles, MLWQ_JournalFacts), Keep guild secrets near outsiders (MLWQ_PrivateGuild) and Quest greeting follow-up (MLWQ_GreetingFollowUp). All on by default.
- New switch MLWQ_FollowerObjective (on by default): off, followers no longer know the objective of the quests you track, while NPCs a journal objective leads to, quest companions and quest roles stay. Set it from the console (set MLWQ_FollowerObjective to 0) until the Hub MCM has it.

### Fixed
- NPCs were offered other characters' lines (a follower's greeting, another follower's story, a Jarl's welcome) because a quest's own Dialogue Conditions, which limit its lines to its speaker, were not checked. They are now.
- In a group talk, everyone in the talk gets a fresh line list after a line is used, not only the last NPC who used one. A second line used within a few seconds no longer wipes the first NPC's refresh.
- The line list goes into the talk once and again only when it changes, instead of being sent again with every reply. Cheaper and faster replies.
