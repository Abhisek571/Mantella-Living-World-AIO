"""Knowledge levels per NPC (the Integration Hub's awareness module) as a filter on what Knowledge sends.

A fact can carry tags: an area (village, hold, skyrim, tamriel), a topic (politics, magic, daedra, ancient,
underworld, wilds) and a depth from 1 to 5. It is sent to an NPC only when their level for its area is at least its
depth AND their level for its topic is at least its depth (a tag the fact does not have is not checked). A fact
without a depth, or without both area and topic, is sent as before, so packs written before tags keep working.

Where tags live:
  common_knowledge.txt   a line starts with "[area topic depth] " ("[skyrim politics 2] "); either word may be left out
  knowledge packs        an entry's "area", "topic" and "depth" fields
  lore.sqlite            worked out from each article's own fields (place hold and town, topic, creature name):
                         lore_tags(); the fact's own depth is the depth, checked as lore_level() says
Secrets never go by level: they go by name, as before.

The levels come from the Hub (living_world.awareness); without the Hub, or with the Hub's "knowledge_levels" setting
off, nothing is filtered. Nothing here raises."""
import logging
import re
import sys

from . import knowledge as K

AREAS = ('village', 'hold', 'skyrim', 'tamriel')
TOPICS = ('politics', 'magic', 'daedra', 'ancient', 'underworld', 'wilds')
MIN_DEPTH, MAX_DEPTH = 1, 5
SETTING = 'knowledge_levels'

_log = logging.getLogger('Mantella')
_LINE_TAG = re.compile(r'^\[([a-z ]*?)\s*([1-5])\]\s?')


# --- tags ---------------------------------------------------------------------------------------------------------------

def tags(area=None, topic=None, depth=None) -> dict | None:
    """{'area', 'topic', 'depth'} with unknown words dropped; None when nothing usable is left (no depth, or neither an
    area nor a topic)."""
    area = area.strip().lower() if isinstance(area, str) else ''
    topic = topic.strip().lower() if isinstance(topic, str) else ''
    if isinstance(depth, bool) or not isinstance(depth, int) or not MIN_DEPTH <= depth <= MAX_DEPTH:
        return None
    found = {'area': area if area in AREAS else None, 'topic': topic if topic in TOPICS else None, 'depth': depth}
    return found if found['area'] or found['topic'] else None


def entry_tags(raw) -> dict | None:
    """The tags of a knowledge pack entry (its "area", "topic", "depth" fields)."""
    raw = raw if isinstance(raw, dict) else {}
    return tags(raw.get('area'), raw.get('topic'), raw.get('depth'))


def split_line(line: str) -> tuple[dict | None, str]:
    """A common knowledge line as (tags, the line without its tag). "[skyrim politics 2] text" -> tags, "text"."""
    found = _LINE_TAG.match(line or '')
    if not found:
        return None, line
    words = found.group(1).split()
    area = next((w for w in words if w in AREAS), None)
    topic = next((w for w in words if w in TOPICS), None)
    return tags(area, topic, int(found.group(2))), line[found.end():]


def line_tag(found: dict | None) -> str:
    """The "[area topic depth] " prefix for tags ('' without tags)."""
    if not found:
        return ''
    words = [w for w in (found.get('area'), found.get('topic')) if w]
    return f"[{' '.join(words)} {found['depth']}] "


# --- the filter ---------------------------------------------------------------------------------------------------------

def level(levels: dict | None, area=None, topic=None) -> int | None:
    """The lower of the NPC's levels for the area and the topic given; None without levels or without either."""
    if not isinstance(levels, dict):
        return None
    found = [(levels.get('areas') or {}).get(area), (levels.get('topics') or {}).get(topic)]
    numbers = [n for n in found if isinstance(n, int) and not isinstance(n, bool)]
    return min(numbers) if numbers else None


def fits(found_tags: dict | None, levels: dict | None) -> bool:
    """True when an NPC with these levels gets a fact with these tags. No tags or no levels: True (as before)."""
    if not found_tags or not isinstance(levels, dict):
        return True
    have = level(levels, found_tags.get('area'), found_tags.get('topic'))
    return have is None or have >= found_tags['depth']


def fits_anyone(found_tags: dict | None, all_levels) -> bool:
    """For a prompt several NPCs share: True when at least one of them gets the fact (or nobody has levels)."""
    known = [lv for lv in all_levels or [] if isinstance(lv, dict)]
    return not known or any(fits(found_tags, lv) for lv in known)


# --- lore articles ------------------------------------------------------------------------------------------------------

# Knowledge's lore topics -> the Hub's topics
LORE_TOPICS = {'politics': 'politics', 'civil_war': 'politics', 'war': 'politics', 'great_war': 'politics',
               'thalmor': 'politics', 'court': 'politics', 'magic': 'magic', 'alchemy': 'magic',
               'necromancy': 'magic', 'daedra': 'daedra', 'vampires': 'daedra', 'religion': 'daedra',
               'dragons': 'ancient', 'dragons_return': 'ancient', 'dragonborn': 'ancient', 'thuum': 'ancient',
               'history': 'ancient', 'lore': 'ancient', 'ruins': 'ancient', 'dwemer': 'ancient',
               'elder_scrolls': 'ancient', 'local_crime': 'underworld', 'black_market': 'underworld',
               'bandits': 'underworld', 'wilderness': 'wilds', 'animals': 'wilds', 'monsters': 'wilds'}
# creature names by the words in them, first match wins; anything else is a beast of the wilds
CREATURE_TOPICS = (
    (re.compile(r'\b(dragon|dov|alduin|draugr|dragon priest|paarthurnax|odahviing|miraak)', re.I), 'ancient'),
    (re.compile(r'\b(daedr|dremora|atronach|seeker|lurker|hircine|barbas|spider daedra|storm|scamp|xivilai|'
                r'mehrunes|molag|boethiah|namira|vampire|gargoyle|death hound)', re.I), 'daedra'),
    (re.compile(r'\b(dwarven|dwemer|centurion|sphere|falmer|chaurus)', re.I), 'ancient'),
    (re.compile(r'\b(mage|wizard|conjurer|necromancer|warlock|witch|hagraven)', re.I), 'magic'),
    (re.compile(r'\b(bandit|thief|thug|assassin|marauder|outlaw|highwayman)', re.I), 'underworld'),
)


def _creature_topic(title: str) -> str:
    return next((topic for pattern, topic in CREATURE_TOPICS if pattern.search(title or '')), 'wilds')


def _place_area(article: dict, profile: dict) -> str:
    """Whose news a place is: their own town, their hold, Skyrim, or the rest of Tamriel."""
    home = (profile.get('home') or '').lower()
    names = {(article.get('title') or '').lower(), (article.get('town') or '').lower()} - {''}
    hold = K.norm_hold(article.get('hold'))
    if home and home in names:
        return 'village'
    if hold and hold == K.norm_hold(profile.get('hold')):
        return 'hold'
    province = K.resolve_place(article.get('title') or '').get('province')
    return 'tamriel' if province and province != 'Skyrim' and not hold else 'skyrim'


# lore article kind -> (area, topic) for this listener
_ARTICLE_TAGS = {
    'place': lambda art, profile: (_place_area(art, profile), None),
    'topic': lambda art, profile: (None, LORE_TOPICS.get((art.get('topic') or '').lower())),
    'creature': lambda art, profile: (None, _creature_topic(art.get('title'))),
}


def lore_tags(article: dict, profile: dict) -> tuple:
    """(area, topic) of a lore article for this listener; (None, None) for people (they get one who-and-where line)."""
    try:
        make = _ARTICLE_TAGS.get((article or {}).get('kind'))
        return make(article, profile if isinstance(profile, dict) else {}) if make else (None, None)
    except Exception:  # noqa: BLE001
        return None, None


def lore_level(base_level: int, article: dict, profile: dict, levels: dict | None) -> int:
    """The level a lore fact's depth is checked against.
    Topics and creatures: the NPC's topic level (dragons go by 'ancient': a farmer hears little, a court wizard or an
    ancient being the user rated 5 hears the deep facts).
    Places: their Knowledge level for the place (home, hold, ties, travel), capped by their area level; the user's own
    area level replaces it, but never opens a place's inside facts without a first-hand tie."""
    have = level(levels, *lore_tags(article, profile))
    if have is None:
        return base_level
    if (article or {}).get('kind') != 'place':
        return have
    if levels.get('source') == 'user':
        return min(have, max(base_level, K.MAX_WITHOUT_INSIDE))
    return min(base_level, have)


# --- levels from the Hub ------------------------------------------------------------------------------------------------

def hub_awareness():
    """The Integration Hub's awareness module when the Hub is loaded (Mantella loads living_world before
    lw_knowledge); None otherwise."""
    parent = __name__.rsplit('.', 2)[0] if __name__.count('.') >= 2 else ''
    module = sys.modules.get((parent + '.' if parent else '') + 'living_world.awareness')
    return module if callable(getattr(module, 'levels_for', None)) else None


def enabled(settings: dict) -> bool:
    return isinstance(settings, dict) and settings.get(SETTING) is not False


def _hub_levels(hub, npc_key: str, profile, npc):
    """hub.levels_for with the game's npc file when there is one; a Hub from before it took the npc file gets the
    profile alone."""
    if not npc:
        return hub.levels_for(npc_key, profile)
    try:
        return hub.levels_for(npc_key, profile, npc=npc)
    except TypeError:
        return hub.levels_for(npc_key, profile)


def for_npc(name, race, profile=None, groups=None, settings=None, npc=None) -> dict | None:
    """This NPC's levels from the Hub (saved, else from their profile, the game's groups and their npc file (npc:
    class, guard, work, so a modded NPC without a profile still gets a fitting template), else the default), or None
    when there is no Hub or the setting is off. Never raises."""
    try:
        hub = hub_awareness()
        if hub is None or not enabled(settings if settings is not None else {}) or not str(name or '').strip():
            return None
        profile = dict(profile) if isinstance(profile, dict) else {}
        if groups:
            profile['groups'] = list(groups)
        npc_key = hub.key(name, race or profile.get('race') or '')
        return _hub_levels(hub, npc_key, profile or None, npc if isinstance(npc, dict) else None)
    except Exception as e:  # noqa: BLE001 - levels are optional, never break a reply
        _log.warning(f"Knowledge: knowledge levels left out ({e})")
        return None
