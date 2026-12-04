# Changelog

Every change to Mantella Living World - Survival. The Nexus page lists only the main changes for each version.

## 1.1.1 (2026-12-04)

### Fixed
- A follower who stays in bed after you get up keeps the whole night: an hour later they said they had slept one hour.
- Outdoors, the owner of your bed and those who sleep beside you are found across a cell border too.

## 1.1.0

### New
- New switches for the Integration Hub's Annoyances page, in survival_settings.json (1 = on, 0 = off): condition_lines (off: nobody is told you are hungry, cold, tired, wounded, drunk or ill), follower_needs (off: followers stop complaining about food, the food you carry and sleep), bed_owner (off: a bed's owner does not hold it against you that you slept there) and vampire_seen (off: witnesses of a feeding or a change, the party after a werewolf change and onlookers of late vampire signs are not told; close companions still know).
- Follower warnings and the waking-up line follow the Hub's new Chattiness setting: a critical warning still gets through right away, the waking-up line waits its turn like other talks.
- A night cut short now says so: followers know you got only two hours before something woke you, and "cut short by an attack" when you wake to a fight.
- Night watch: after a night in the open without a real bed, a follower who stayed on their feet knows they kept watch while you slept. Setting night_watch.
- The morning after: after a heavy night of drinking your followers know where you drank and how much, and those who drank with you that you drank together. Only for the morning.
- Slept in my bed: the owner of a bed you slept in, when nearby, knows: a lover that you stayed the night, anyone else that you took their bed without asking. The innkeeper knows of your first few nights at the inn (setting innkeeper_nights) and of any night you drank heavily there.
- New action OfferFood: when you look hungry, an NPC outside your party (an innkeeper, a passing traveller) can hand you food from their own pack, and you eat it at once, with no Yes/No box. Only offered while your hunger shows; setting offer_food (0 = NPCs never feed you).
- With Sleep in Bed SKSE: a spouse or follower asleep in a bed near yours remembers sleeping beside you (a spouse at home too); one still lying in your bed when you wake may say a line, once a night (setting woke_together); and while you lie in bed or just got up, NPCs see that is why you are not in armour. Without Sleep in Bed none of this happens.

### Changed
- The critical warning and the line on waking start their talk the same way (one shared helper). No change in game behaviour.

## 1.0.2 (2026-11-24)

### Fixed
- A follower who sleeps in a bed on their own (at an inn, at home) now counts as rested, not only when they sleep beside the player. Followers no longer complain that they have not slept in weeks after a night in bed.
- Days a follower spent away from the party no longer count as days without sleep; existing saves start fresh.

### Changed
- Code cleanup of the offline tools: shared file readers, fewer repeated reads. No change in game behaviour.

## 1.0.1 (2026-11-18)

### Changed
- EatThis is now a choice of ShareFood (player_eats): the same check and the same eating, one action less sent to the model on every reply. The old EatThis action still works for one version, so a talk running across the update is not broken.
- Shorter action descriptions.
- Two NPCs of one kind joining together no longer wipe each other's facts; facts are written after the action's reply is on its way; the facts no longer ask the Integration Hub to rewrite the whole file; while Survival Mode is off the 30 second check slows to every 5 minutes, so switching Survival Mode on brings the warnings back without a reload.

### Fixed
- The critical warning (for example starving) no longer goes into a talk between two other NPCs; it waits for a talk you are in, or starts one, instead of being spent where you never hear it.
- ShareFood without advanced actions no longer tells the NPC to use it when you give them food (that direction only works with advanced actions).
- Followers no longer say they have not eaten (or a vampire follower fed) in days while Survival Mode is off.
- Facts are gathered faster when an NPC joins a talk.

## 1.0.0 (2026-11-09)

First release.

### New
- With Survival Mode Improved, NPCs notice how you are getting by: hunger, cold and tiredness, what you ate and where you slept.
- Actions: eat this, share food, warm you.
- NPCs notice vampirism, and a cure.

### Fixed (before release)
- Disease names with more than one word were cut up, so the disease ignore list never matched.
- Generic NPCs of the same kind shared their wounded, drunk and diseased facts.
- Days since something happened could come out wrong early in a new game.
