# Mantella Living World - Missives

Mantella NPCs who posted a job on a [Missives](https://www.nexusmods.com/skyrimspecialedition/mods/17576) board know about it. A module of [Mantella Living World - Integration Hub](https://github.com/Abhisek571/Mantella-Living-World-AIO).

| Feature | What it does |
|---|---|
| Posters know their jobs | Ask the smith about work: he needs ore and the notice is on the board. Once you have taken the notice, he knows that too. An NPC mentions at most 2 jobs; finished jobs are dropped |
| Job wording | Courier, retrieve, thief and gather jobs each get their own wording. Bounties name the target and the dungeon |
| Hold bounties | The Steward or Jarl who posted a kill or fugitive bounty knows it |
| Pay and notice age | The giver names the pay (a courier is paid on pickup and again on delivery) and how long the notice has been up |
| Goods you carry | Once you took the job, the giver sees how many of the wanted goods you carry (3 of the 5 iron ore), or that you have the very item they want back |
| Who else knows | A courier job's addressee expects the package and sees when you carry it; a unique NPC with a bounty on them knows it; the giver's household (same home, friends or closer) knows the giver's jobs |
| Followers | Your followers know the jobs you took and have not finished (up to 3) |
| How it ended | For a week after a job you took ends, the giver knows whether you did it, never delivered it or gave it up; the Steward and Jarl know how many jobs you did for their hold |
| Job place on your map | A giver whose posted job names a dungeon or den can mark it on your map when you ask (action MarkJobPlace, once per job, no fast travel; Mantella's Advanced Actions on). Not offered once the job is taken: Missives marks it then |
| Expansions | With MissivesExpansion, its gather, find and similar jobs are covered too |
| Quest list | 284 job quests across the 9 Missives holds (264 from Missives, 20 from MissivesExpansion) |
| Walk-up offers | With the World module, a job giver within 3000 units of you who has a posted job can walk over to offer it, once per job; the offer is dropped once the job is taken, done or replaced |
| Knowledge | With the Knowledge module, a job that mentions an ore also gives that NPC up to two mines to talk about |
| Hub tab | The Hub's Living World tab shows a Missives row and lets you turn the rule off |

Without Missives the module does nothing. Old saves work: the module hooks Mantella's events again on every load. The poster only points you to the board; the NPC cannot hand out the job. Not tested with Land.esp, which overrides many of the Missives quests.

Requires: [Mantella Living World - Integration Hub](https://github.com/Abhisek571/Mantella-Living-World-AIO), [Mantella](https://www.nexusmods.com/skyrimspecialedition/mods/98631) 0.14, Mantella - Direct AI Connect with the Living World patch (the Hub's extension host; without it the job text never reaches the NPC), [Missives](https://www.nexusmods.com/skyrimspecialedition/mods/17576), SKSE and PapyrusUtil.
Optional: MissivesExpansion (the expansion jobs), Mantella Living World - World (walk-up offers), Mantella Living World - Knowledge (mines).

Build: the Hub's `tools/build.py --only missives`; `py -3 tools/make_records.py` writes the plugin as Spriggit YAML.

Switches: `Data/SKSE/Plugins/StorageUtilData/MantellaLivingWorld/missives_settings.json` with `{"int": {"carry_count": 0, "follower_jobs": 0}}` turns off the goods count and the followers' job list (missing = on).

`py -3 tools/make_job_data.py --markers ../Knowledge/SKSE/Plugins/StorageUtilData/MantellaLivingWorld/markers.json <Missives yaml> <MissivesExpansion yaml>` rebuilds the pay and goods-count globals in `missives_jobs.json` and the map markers in `missives_places.json` from Spriggit serializations of the two plugins. Tests: `python tests/test_missives.py`.

License: GNU AGPL-3.0.
