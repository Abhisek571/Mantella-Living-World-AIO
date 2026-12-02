# Mantella Living World - Touch

Mantella NPCs know when you touch them. A module of [Mantella Living World - Integration Hub](https://github.com/Abhisek571/Mantella-Living-World-Hub).

| Feature | What it does |
|---|---|
| Awwww - Interactive Touch | When you stop touching someone, the NPC is told what you did (head pats, gentle or rough, kisses, pecks, French kisses, cheek pokes and pinches, nose boops, forehead flicks, chin holds, lying in your lap, falling asleep) and how they felt at the end (amused, smiling, blissful, annoyed, furious, had enough...) |
| I'm Glad You're Here | A hug (a pet for animals) is told the same way, worded by who they are to you (a stranger is hugged without asking, a spouse held close) |
| Answers at once | An NPC in your Mantella conversation answers the touch right away, without you speaking first (needs Mantella - Direct AI Connect); several touches in a row get one answer |
| Asleep | Pat someone asleep in bed who never wakes and they don't know about it; one who wakes up knows they woke up to it |
| History | A stranger's first touch, a first kiss, a touch that upset them three times in a row, or a habit is added to the line; a badly hurt NPC is told as hurt |
| Partners | Your spouse or lover who sees you kiss someone else brings it up at your next talk, once a game day per partner at most (global MLWT_PartnerSees; 0 turns it off; console or a Hub MCM switch) |
| Witnesses | Touch someone outside the conversation and the people in it who could see it (close enough, a clear view: the group talk earshot rule) hear about it as something they saw |
| Remembered | Touch someone with no conversation going on and they bring it up when they next talk to you (the last 3 touches, with how long ago) |
| Affection | With the Relationships module and M.A.R.A.S, warm reactions add affection and angry ones take it away (at most once per game hour) |
| Saying no | With Awwww 2.2.1 or later, NPCs refuse before you try, by who they are to you: strangers allow head pats, pokes, boops and ear scratches, friends also caresses, pinches, flicks and hugs, kisses and the lap are for a spouse or lover. Awwww shows the reason |
| Children | Only head pats, hugs and boops, always |
| Busy | Fighting, bleeding out, in a scene, working at a forge or tanning rack, eating, or a guard on duty: no touches |
| Privacy | Kisses, the lap, the thigh and feet up need nobody watching unless you are their spouse or lover; shy NPCs always want privacy, bold ones never |
| Too much | The same touch again and again annoys (said at once in your conversation) and then ends the touch, with two minutes of no touches |
| Stop | An NPC in your conversation can tell you to stop (the StopTouch action), and the touch ends |
| Trying again | Starting again soon after a no annoys at once and ends sooner; with Losing favour on it costs care |
| Likes and dislikes | A touch that keeps ending badly is refused ("Not the cheek again."), one that keeps ending warmly is borne longer; both fade |

The touch mod decides how the NPC reacts in the game; this module tells Mantella, so what they say matches what they did, and decides by fixed rules (never the model) what each NPC allows. Nothing is told to a conversation with a child in it. Answers to touches follow the Integration Hub's Chattiness.

Switches: the Integration Hub's Annoyances groups (Scene interruptions: refusals, busy, privacy, too much, trying again, dislikes; Losing favour: care lost by trying again; Talk limits: who saw it). They are kept in StorageUtilData/MantellaLivingWorld/touch_settings.json (1 on, 0 off). The child rule has no switch.

Requires: [Mantella Living World - Integration Hub](https://github.com/Abhisek571/Mantella-Living-World-Hub), [Mantella](https://www.nexusmods.com/skyrimspecialedition/mods/98631), SKSE and PapyrusUtil, and at least one of [Awwww - Interactive Touch](https://www.nexusmods.com/skyrimspecialedition/mods/199040) or [I'm Glad You're Here](https://www.nexusmods.com/skyrimspecialedition/mods/41856).
Optional: Mantella - Direct AI Connect (answers at once), Mantella Living World - Relationships with M.A.R.A.S (affection, a marriage in crisis), Awwww - Interactive Touch 2.2.1 or later (saying no, busy, privacy, too much, stop, likes and dislikes).

Build: the Hub's `tools/build.py --only touch`; `py -3 tools/make_records.py` writes the plugin as Spriggit YAML. `build/stubs/Awww.psc` is only for compiling (Awwww ships the real script). Tests: `py -3 test/check_touch.py` and `py -3 test/check_consent.py`.

License: GNU AGPL-3.0.
