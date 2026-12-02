# Mantella Living World - Arousal

Tells Mantella how aroused NPCs are, so they act on it in their own way. A module of [Mantella Living World - Integration Hub](https://github.com/Abhisek571/Mantella-Living-World-AIO).

| Feature | What it does |
|---|---|
| Arousal | Each NPC's level from OSL Aroused is sent in bands as it changes, for the NPCs in the conversation. Your own level is sent to NPCs close to you. Aroused lines can also show how many times she has climaxed |
| Temperament | Reserved, bold or forward, from the Hub's setting or worked out from lust and closeness. Bold lets it show and, at peak, asks you directly but accepts no. Forward says it openly and, at peak, begs. With the Hub's "Never force-start a scene" off, she insists instead |
| Appetite | Mantella rates each NPC's appetite once, from her bio. Climaxes are counted against it: satisfied sets her OSL arousal to 0, far past it she is overwhelmed and asks to rest. NPCs that are not rated yet never become satisfied or overwhelmed |
| Climax counting | Real OStim scenes count for any NPC, in a conversation or not. The count drains over game time. Story climaxes can be added by the AddClimaxes action |
| Closeness | Strangers keep it private; friends, lovers, followers and open groups (Dibella's priestesses by default; courtesans, succubus races or any other group can be added in the settings file) can show interest. On-duty guards, a spouse nearby and other people around (anyone awake within about 15 m, your own party aside) keep NPCs reserved; NPCs OSL Aroused marks as exhibitionists are not hushed by a crowd. Engaged, married or lover (M.A.R.A.S) counts as close. Closeness is earned: friend or above, a follower, Relationships; temperament only sets how a close NPC behaves. While a child is in the conversation no arousal line is sent and everyone is reserved |
| Why | When a close NPC's level rises, the line says what set it off (a scene she watched, someone or you undressed, being in a scene, her own revealing clothes). A close NPC in a fight or just out of one, under half health or ill is reluctant: the reason is told instead of the level and raises are halved until it passes |
| Touch | With Awwww - Interactive Touch, kisses that end in a warm mood raise a close NPC's arousal (+5 to +15, at most once a game hour); an angry end cools it by 10 |
| Couples and onlookers | Two NPCs in the talk who are married or lovers and both aroused keep glancing at each other. A stranger in a talk who sees you undressed keeps it in the talk's memory, once |
| Actions | BecomeAroused (+10 arousal), CoolDown (-10 arousal), RateAppetite and AddClimaxes. CoolDown and RateAppetite are offered to NPCs close to you; BecomeAroused and AddClimaxes follow the Hub's Intimacy setting (NPC decides: every adult; Lovers only: a lover or an open group off duty; Always willing on the Hub's hotkey or NPCs page and an absolute command open them, Intimacy: never shuts them) while the Hub's "Offer only fitting actions" is on (the default); with it off, to everyone, though BecomeAroused and AddClimaxes still do nothing for anyone else |

Requires:
- [Mantella Living World - Integration Hub](https://github.com/Abhisek571/Mantella-Living-World-AIO), with its setup run once (default temperament)
- [Mantella](https://www.nexusmods.com/skyrimspecialedition/mods/98631) 0.14, with Advanced Actions turned on (Mantella's Actions settings) and an LLM that supports tool calling. Without it RateAppetite and AddClimaxes do not work, so nobody gets rated or satisfied
- [OSL Aroused](https://www.nexusmods.com/skyrimspecialedition/mods/65454)
- [powerofthree's Papyrus Extender](https://www.nexusmods.com/skyrimspecialedition/mods/22854)
- SKSE64 and PapyrusUtil SE
- Optional: OStim or OStim NG (counts real scene climaxes), M.A.R.A.S by TangyTweaks (engaged, married or lover counts as close), Awwww - Interactive Touch (kisses move arousal)

Settings: `SKSE/Plugins/StorageUtilData/MantellaOSLA/settings.json`. Lists: `forward` and `reserved` (NPC names), `open_races`, `open_factions`, `open_keywords` (forms written as `0xFORMID|plugin.esp`) and `duty_factions`. Numbers: `public_radius` (how close a bystander makes it public, 0 = off), `combat_hours` (how long after a fight an NPC is not in the mood), `mood_raise_share` (how much of a raise a reluctant NPC still takes, 0.5 = half), `lusty_appetite`, `overwhelm_ratio`, `recovery_days`, `peak_minutes`, `peak_raise`. Switches (1 on, 0 off, all on by default): `exhibitionists_in_public`, `touch_arousal`, `mood_blockers`, `couple_glances`, `seen_undressed`; `disease_ignore` lists diseases nobody would notice. Set one NPC's appetite yourself with `"appetite_<Name>": n` under `int` (name as shown in game); it replaces the rating.

Build: the Hub's `tools/build.py --only arousal`. In-game tests: `bash test/run-tests.sh` (DevBench).

License: GNU AGPL-3.0.
