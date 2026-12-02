"""Player claims checked against the game: when the player's newest line claims a title the game says they do not
have (Thane of a hold, the Dragonborn, a guild or a guild's head), one short fact goes with that reply, so an NPC who
would know may doubt it. A true claim, or one the game has no record for, adds nothing. Facts from World's world.json:
thane (hold names), guilds ({guild: rank}) and mq_stage (2 or more: the Dragonborn is known)."""
import re

DRAGONBORN_STAGE = 2  # mq104_dragonborn sets mq_stage 2

# what a player may call a hold -> the hold name World writes in "thane"
HOLDS = {'whiterun': 'Whiterun', 'haafingar': 'Haafingar', 'solitude': 'Haafingar', 'eastmarch': 'Eastmarch',
         'windhelm': 'Eastmarch', 'rift': 'Rift', 'riften': 'Rift', 'reach': 'Reach', 'markarth': 'Reach', 'pale': 'Pale',
         'dawnstar': 'Pale', 'falkreath': 'Falkreath', 'hjaalmarch': 'Hjaalmarch', 'morthal': 'Hjaalmarch',
         'winterhold': 'Winterhold'}
# what a player may call a guild -> the guild name World writes in "guilds"
GUILDS = {'companions': 'Companions', 'college': 'College of Winterhold', 'college of winterhold': 'College of Winterhold',
          'thieves guild': 'Thieves Guild', 'guild': 'Thieves Guild', 'dark brotherhood': 'Dark Brotherhood',
          'brotherhood': 'Dark Brotherhood'}
# a guild head's title -> (guild, rank as World writes it)
HEADS = {'harbinger': ('Companions', 'Harbinger'), 'arch-mage': ('College of Winterhold', 'Arch-Mage'),
         'archmage': ('College of Winterhold', 'Arch-Mage'), 'nightingale': ('Thieves Guild', 'Nightingale'),
         'listener': ('Dark Brotherhood', 'Listener')}

_I_AM = r"\b(?:i am|i'm|im)\s+(?:the\s+|a\s+|an\s+)?"
THANE = re.compile(_I_AM + r"thane\s+of\s+(?:the\s+)?(?P<hold>[a-z]+)", re.I)
DRAGONBORN = re.compile(_I_AM + r"(?:dragonborn|dovahkiin)\b", re.I)
MEMBER = re.compile(r"\b(?:i am|i'm|im)\s+(?:a\s+)?(?:member\s+of|one\s+of|in)\s+the\s+(?P<guild>companions|college(?:\s+of\s+winterhold)?|"
                    r"thieves\s+guild|guild|dark\s+brotherhood|brotherhood)\b", re.I)
HEAD = re.compile(_I_AM + r"(?P<title>harbinger|arch-?mage|nightingale|listener)\b", re.I)
_NOT = re.compile(r"\bnot\b|n't\b|\bnever\b", re.I)


def _said(text: str, pattern) -> list:
    """Matches of a claim in the player's words, leaving out ones said with a not ("I am not the Dragonborn")."""
    return [m for m in pattern.finditer(text or '') if not _NOT.search(m.group(0))]


def false_claims(text: str, world: dict | None) -> list[str]:
    """What the player claimed in text that the game says is not so, as short facts; [] without World's facts."""
    if not isinstance(world, dict) or not text:
        return []
    out = []
    thane = world.get('thane')
    if isinstance(thane, list):
        for m in _said(text, THANE):
            hold = HOLDS.get(m.group('hold').lower())
            if hold and hold not in thane:
                out.append(f"the player is not Thane of {'the ' + hold if hold in ('Reach', 'Pale', 'Rift') else hold}")
    stage = world.get('mq_stage')
    if isinstance(stage, int) and not isinstance(stage, bool) and stage < DRAGONBORN_STAGE and _said(text, DRAGONBORN):
        out.append('nobody knows the player as the Dragonborn')
    guilds = world.get('guilds')
    if isinstance(guilds, dict):
        for m in _said(text, MEMBER):
            guild = GUILDS.get(' '.join(m.group('guild').lower().split()))
            if guild and guild not in guilds:
                out.append(f"the player is not one of the {guild}")
        for m in _said(text, HEAD):
            guild, rank = HEADS[m.group('title').lower()]
            if guilds.get(guild) != rank:
                out.append(f"the player is not the {rank} of the {guild}")
    return list(dict.fromkeys(out))


def note(text: str, world: dict | None) -> str:
    """The line for this reply when the player's newest words claim something false; '' otherwise."""
    facts = false_claims(text, world)
    if not facts:
        return ''
    return f"(Not so in the game: {'; '.join(facts)}. Someone here who would know may doubt the claim.)"
