# Mantella Living World - Quests

NPCs can use the game's own quest lines in a Mantella talk, so talking can take, continue and finish quests. They also know what your journal says about them. A module of [Mantella Living World - Integration Hub](https://github.com/Abhisek571/Mantella-Living-World-AIO).

| Feature | What it does |
|---|---|
| Quest lines (UseDialogueLine) | Each NPC gets a list of up to 8 dialogue lines you could pick with them right now in the normal dialogue menu. When the talk really reaches one, the NPC can use it and the game carries it out: an item handed over, a job taken or finished, a quest moved on |
| Yes/No box | Before a line of a journal quest is used, the game asks you. Say No and the NPC stops offering it for a day; bring it up yourself and it still works |
| Speech checks | Persuade, Intimidate and Bribe lines are marked. The game picks the answer by your real Speech skill, and a bribe takes the gold from you |
| What changed hands | After a line, the NPC is told which items and gold you received or gave |
| Quest greeting | The greeting the game would open with at your current quest stage ("Any luck finding my sword?") is offered once per stage |
| Journal facts | An NPC that a shown objective leads to knows what it is about. Quest companions know the current step of their quest, and followers know the shown objective of the quests you track |
| Quest roles | NPCs who took part in a story quest you completed remember it for 30 days, with the part they played |
| Guild secrets | Thieves Guild and Dark Brotherhood lines wait while a guard or other outsider could overhear. Your followers count as trusted |

An NPC uses at most one line per reply. Children never get lines, and neither do the dead. Lines from other mods' quests work too; lines from Mantella and Living World themselves are never offered.

Switches: the Quests page of the Integration Hub's MCM. From the console, `set <name> to 0` or `1`:

| Name | Default | What it switches |
|---|---|---|
| MLWQ_On | on | The whole module |
| MLWQ_AskQuestLines | on | The Yes/No box before a journal quest's line |
| MLWQ_AllowService | off | Trade, room, training and goodbye lines too |
| MLWQ_JournalFacts | on | Journal facts and quest roles |
| MLWQ_FollowerObjective | on | Followers know the objective of the quests you track |
| MLWQ_PrivateGuild | on | Guild secrets wait for a private moment |
| MLWQ_GreetingFollowUp | on | The quest greeting |

Requires: [Mantella Living World - Integration Hub](https://github.com/Abhisek571/Mantella-Living-World-AIO) and what it needs, [Mantella](https://www.nexusmods.com/skyrimspecialedition/mods/98631) 0.14 with Advanced Actions on, SKSE, [Address Library for SKSE Plugins](https://www.nexusmods.com/skyrimspecialedition/mods/32444), [PapyrusUtil](https://www.nexusmods.com/skyrimspecialedition/mods/13048) and [SkyMessage](https://www.nexusmods.com/skyrimspecialedition/mods/83578) (the Yes/No box).

Build: `plugin/build.ps1` builds `MLWQ_Lines.dll` (Visual Studio 2022 Build Tools with CMake and vcpkg), then the Hub's `tools/build.py --only quests` builds the rest. `py -3 tools/make_records.py` writes the plugin as Spriggit YAML. Tests: `py -3.11 tests/test_quests.py` and `py -3.11 tests/test_plugin_writer.py`.

License: GNU AGPL-3.0; the SKSE plugin in `plugin` is GNU GPL-3.0.
