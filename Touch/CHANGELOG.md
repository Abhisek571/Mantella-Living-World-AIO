# Changelog

Every change to Mantella Living World - Touch. The Nexus page lists only the main changes for each version.

## 1.0.1 (2026-12-04)

### Fixed
- Awwww - Interactive Touch: a session with only a hug, sitting together, feet up, a thigh touch, a cheek caress or ear scratches is told and remembered like any other. Before, it was forgotten.
- Without Awwww 2.2.1 or later the rules on who may touch whom do nothing at all; before, every look at an NPC filled the Papyrus log with errors.
- Someone eating is no longer listed as busy: that refusal never worked, and the game cannot tell eating from an evening at the inn.
- A dog, horse or chicken in sight no longer makes a shy NPC refuse a kiss: only people count as watching.
- What an NPC likes or dislikes about touches is now the same save's: another character's touches are no longer theirs.
- Someone just across an outdoor cell border now counts as watching.
- Two NPCs from different mods whose ids end in the same digits no longer get each other's touch preferences.

## 1.0.0

### New
- Liked and disliked touches go on the NPC's character sheet (Integration Hub, Preferences), for example "Likes head pats and nose boops; dislikes cheek pinches." (at most 4 of each). Rebuilt at the end of every touch session, so a touch that fades back drops off. Never for a child.
- Awwww - Interactive Touch: when a touch session ends, the NPC is told what the player did (strokes, kisses, pecks, French kisses, cheek pokes and pinches, nose boops, forehead flicks, chin holds, lying in the lap, falling asleep) and how they felt at the end.
- I'm Glad You're Here: hugs (pets for animals) are told the same way.
- An NPC in the player's conversation answers the touch at once; others in the conversation hear it as something they saw.
- Touches with no conversation going on are kept (the last 3) and told at the NPC's next conversation with the player, with how long ago.
- Warm reactions add care for the Relationships module, angry ones take it away. A stranger warming up counts for half.
- How the session ended and who the NPC is to you: an NPC who had enough says they pulled away, and a stranger is told they barely know you.
- Hugs are worded by who the NPC is: a stranger is hugged without asking (and it adds no care), a spouse or lover is held close.
- A burst of touches gets one answer: the NPC waits until you stop (or a few seconds after the last session) and answers about all of it.
- The NPC is named once in the touch line; the rest of the line says her, him or them.
- Pat someone asleep in bed who never wakes and they don't know it happened; only people in your conversation hear it as something they saw. One who wakes up is told they woke up to it (and that it was the middle of the night, when it was).
- Touch history: a stranger's first touch, a first kiss, a touch that upset them three times in a row, or a habit (from the 10th time) is added to the line. Pets of animals count too.
- A badly hurt NPC (under 30% health) is told as hurt in the touch line.
- Your spouse or lover who sees you kiss someone else (or let them lie in your lap) brings it up at your next talk, at most once a game day per partner, however many kisses they saw. Switch: the global MLWT_PartnerSees (1 on, 0 off), ready for an Integration Hub MCM switch; the console command set MLWT_PartnerSees to 0 works too.
- NPCs say no before you try (Awwww 2.2.1 or later): when you look at someone close by, or a touch starts, the game decides what they allow. A stranger allows head pats, cheek pokes, boops and ear scratches; a friend also caresses, pinches, flicks and hugs; kisses, chin touches, the lap, sitting together, feet up and the thigh are for a spouse or lover. A spouse or fiance in a marriage crisis (Relationships with M.A.R.A.S) only allows what a friend does. Awwww shows the reason when you try.
- Children only ever allow head pats, hugs and boops; everything else is refused before it starts.
- Busy NPCs refuse every touch: fighting, bleeding out, in a scene, working at a forge, anvil, tanning rack, chopping block or mine, or a guard on duty. A touch that starts anyway ends at once.
- People watching: kisses, the lap, the thigh and feet up need privacy unless the NPC is your spouse or lover. Every NPC is shy, ordinary or bold: a shy one wants privacy even with you, a bold one never minds.
- Too much of one touch: around the 5th poke a friend gets annoyed (an NPC in your conversation says so at once), around the 10th they end it and refuse every touch for two minutes. Strangers bear half as much, a spouse or lover twice as much.
- StopTouch: an NPC in your conversation can tell you to stop, and the touch really ends (two minutes of no touches after). Offered only while you are touching that NPC.
- Trying again soon after a no (an ended touch, "stop", pulling away) annoys at once and ends sooner, and the line says you tried again. With Losing favour on, it also costs care.
- Learned likes and dislikes: a touch that keeps ending badly becomes one the NPC dislikes and refuses ("Not the cheek again."); one that keeps ending warmly is borne longer. Both fade after a while.
- Only people who could see it are told: a touch of someone outside your conversation is told only to those in it who were close enough with a clear view (the same rule as group talk earshot), and the others are named as not having seen it.
- Answers to touches follow the Integration Hub's Chattiness: one answer per burst of touches, at most one every 20 seconds on Normal.
- Switches: the Integration Hub's Annoyances groups. Scene interruptions turns off the refusals, busy, privacy, escalation, retries and dislikes; Losing favour the care lost by a retry; Talk limits the rule on who saw it. The child rule has no switch. The switches are in StorageUtilData/MantellaLivingWorld/touch_settings.json (1 on, 0 off).
