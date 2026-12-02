"""Lore lookup: names in the latest lines -> a few short facts this NPC would know.

lookup(text, npc_profile, budget) returns at most `budget` tokens of fact lines.
Nothing is returned (and the database is not queried) unless the text names a known name, points at the place the
talk is in ("this town", "the Jarl", "the inn"), or goes on about a name of the talk so far ("tell me more"). Facts are
filtered per NPC, however the article was found: depth <= the NPC's level for that place/person/topic, inside facts
only at level 5, secrets only through knows_secret, recent (4E) facts never for ancient NPCs. With the NPC's knowledge
levels (levels.py) a fact's depth is checked against levels.lore_level instead. A fact the NPC only half knows starts
with "Has heard: " or "Rumour says: "; a name they know nothing more of gets one "only heard the name" line.

Uses only sqlite3 features available in SQLite 3.38 (FTS5, no JSON functions).
"""
import os
import pathlib
import re
import sqlite3
import threading

from . import knowledge as K
from . import levels as LV

MAX_ARTICLES = 3
_WORD_RE = re.compile(r"[a-z0-9'\-]+")
_STOP = {"the", "a", "an", "of", "and", "or", "to", "in", "on", "at", "is", "are", "was",
         "it", "you", "i", "me", "my", "we", "do", "did", "what", "who", "where", "how",
         "about", "know", "tell", "there", "that", "this", "with", "for", "have", "has"}


def _marks(count):
    """The '?,?,?' placeholders for an IN list of count values (the values always go in as parameters)."""
    return ",".join("?" * count)


def default_db_path():
    return os.path.join(K.data_dir(), "lore.sqlite")


class LoreDB:
    def __init__(self, path):
        self.path = path
        self.queries = 0
        uri = pathlib.Path(os.path.abspath(path)).as_uri() + "?mode=ro"  # as_uri escapes '#', '?', '%' and spaces
        self.con = sqlite3.connect(uri, uri=True, check_same_thread=False)
        self.lock = threading.Lock()
        try:
            self.names = dict(self.con.execute("SELECT name, article FROM names"))
            self.articles = {}
            for row in self.con.execute(
                    "SELECT id, title, kind, place_kind, hold, town, topic FROM articles"):
                self.articles[row[0]] = {"title": row[1], "kind": row[2], "place_kind": row[3],
                                         "hold": row[4], "town": row[5], "topic": row[6]}
        except Exception:
            self.con.close()  # not a lore database, or a broken one: never leave the file open
            raise
        self.max_words = max((n.count(" ") + 1 for n in self.names), default=1)

    def find_articles(self, text):
        """Article ids named in text, in order of first mention, longest match first. A possessive ("Ulfric's")
        also matches the name without its 's."""
        words = _WORD_RE.findall((text or "").lower().replace("\u2019", "'"))
        found, i = [], 0
        while i < len(words):
            hit = None
            for n in range(min(self.max_words, len(words) - i), 0, -1):
                key = " ".join(words[i:i + n])
                aid = self.names.get(key)
                if aid is None and key.endswith("'s"):
                    aid = self.names.get(key[:-2])
                if aid is not None:
                    hit = (aid, n)
                    break
            if hit:
                if hit[0] not in found:
                    found.append(hit[0])
                i += hit[1]
            else:
                i += 1
        return found

    def facts(self, article_ids, query_words):
        """Rows (id, article, depth, inside, secret, era, tokens, text, rank)."""
        self.queries += 1
        with self.lock:
            rows = self.con.execute(
                "SELECT id, article, depth, inside, secret, era, tokens, text, seq FROM facts "
                f"WHERE article IN ({_marks(len(article_ids))}) ORDER BY article, depth, seq",
                list(article_ids)).fetchall()
            ranks = {}
            if query_words and rows:
                q = " OR ".join('"%s"' % w.replace('"', "") for w in query_words[:12])
                try:
                    ids = [r[0] for r in rows]
                    for rid, score in self.con.execute(
                            "SELECT rowid, bm25(facts_fts) FROM facts_fts WHERE facts_fts "
                            f"MATCH ? AND rowid IN ({_marks(len(ids))})", [q] + ids):
                        ranks[rid] = score
                except sqlite3.Error:
                    ranks = {}
        return [r[:8] + (ranks.get(r[0], 0.0),) for r in rows]


_DB = None
_DB_LOCK = threading.Lock()


def get_db(path=None):
    global _DB
    path = path or default_db_path()
    with _DB_LOCK:
        if _DB is None or _DB.path != path:
            if _DB is not None:
                _DB.con.close()
                _DB = None  # a failed open below must not leave the closed one cached
            _DB = LoreDB(path) if os.path.exists(path) else None
    return _DB


def reset():
    """Close and forget the cached lore connection (the next get_db opens it again)."""
    global _DB
    with _DB_LOCK:
        if _DB is not None:
            _DB.con.close()
        _DB = None


def _article_level(profile, art):
    kind = art["kind"]
    if kind == "place":
        return K.place_level(profile, {"name": art["title"], "hold": art["hold"],
                                       "kind": art["place_kind"], "town": art["town"]})
    if kind == "npc":
        name = K.own_name(profile).lower()  # a modded namesake is not the person the wiki page is about
        if name and name == art["title"].lower():
            return 5
        tie = {t.get("npc", "").lower(): t for t in profile.get("ties") or []
               if isinstance(t, dict) and isinstance(t.get("npc"), str)}.get(art["title"].lower())
        if tie:
            return K._tie_level(tie)
        if art["town"]:
            return min(K.place_level(profile, art["town"]), 4)
        return 2
    if kind == "topic" and art["topic"]:
        return K.topic_level(profile, art["topic"])
    if kind == "creature":
        return max(2, K.topic_level(profile, "monsters"))
    edu = profile.get("education") if isinstance(profile.get("education"), int) else 2
    return 3 if edu >= 4 else 2


# Places almost nobody has been inside. Everyone gets one rumor line at most, never wiki facts (enemy lists, layout,
# loot, puzzles); what is really there comes only from a secret the NPC is in on.
DANGEROUS = {"dungeon", "cave", "fort", "nest", "camp", "giant_camp", "shipwreck", "tower"}
RUMORS = {
    "nordic": "{t} is an old Nordic tomb {w}. Folk say the dead do not rest there, and sensible people keep away.",
    "dwemer": "{t} is an old Dwarven ruin {w}. People say few who go in ever come back.",
    "dungeon": "{t} is an old ruin {w} that people say is best left alone.",
    "cave": "{t} is a cave {w}. Travellers say outlaws or beasts lair there and give it a wide berth.",
    "fort": "{t} is an old fort {w}. Word is that outlaws or worse hold it now.",
    "camp": "{t} is a camp {w} that travellers say is best avoided.",
    "giant_camp": "Giants camp at {t} {w}, and folk keep their herds well away.",
    "nest": "Folk say something dangerous has made its lair at {t} {w}.",
    "shipwreck": "{t} is a wreck {w}, and sailors call it bad luck to go near.",
    "tower": "{t} is an old ruined tower {w} that locals keep away from.",
}
RUMOR_DEPTH = 2
# Hidden groups and DLC leads: like a dangerous place, everyone gets at most the one public lead line (depth 1); the
# rest comes only from a secret the NPC is in on. SECRET_TITLES (inner circles, cults, named dragons, hidden places)
# give nobody even the lead.
HIDDEN_TITLES = {"dark brotherhood", "thieves guild (faction)", "thieves guild", "silver hand", "mythic dawn", "snow elf"}
SECRET_TITLES = {"black hand", "coven of namira", "nightingales", "volkihar clan", "the circle", "hunters of hircine",
                 "darklight tower coven", "shadowscales", "forgotten vale", "odahviing", "durnehviir", "miraak",
                 "mirmulnir", "sahloknir", "vulthuryol", "viinturuth", "nahagliiv", "voslaarum", "kruziikrel",
                 "vuljotnaak", "relonikiv", "sahrotaar", "naaslaarum"}
_WHERE_RE = re.compile(r"\b((?:north|south|east|west)[a-z-]* of|above|below|near|outside|in) "
                       r"((?:the )?[A-Z][\w']*(?: [A-Z][\w']*)*)")


def rumor(art, lead):
    """The one line people tell each other about a dangerous place: what it is and where, from the wiki lead."""
    where = ""
    for m in _WHERE_RE.finditer(lead or ""):
        if m.group(2) not in ("Skyrim", art["title"]):
            where = f"{m.group(1)} {m.group(2)}"
            break
    if not where and art.get("hold"):
        where = f"in {art['hold']}"
    kind = art.get("place_kind")
    if kind == "dungeon":
        low = (lead or "").lower()
        kind = "dwemer" if ("dwemer" in low or "dwarven" in low) else "nordic" if re.search(r"nord|tomb|barrow", low) else "dungeon"
    return re.sub(r"\s+([.,])", r"\1", re.sub(r" {2,}", " ", RUMORS[kind].format(t=art["title"], w=where)))


def place_secrets(title, name, world):
    """(id, text) of secrets about this place that the NPC is in on (secrets.json "places")."""
    out = []
    for sid, s in K.secrets().items():
        if title.lower() in {p.lower() for p in s.get("places") or []} and K.knows_secret(name, s, world):
            out += [(f"secret:{sid}:{i}", t) for i, t in enumerate(s.get("text_pieces") or [])]
    return out


# Game-guide wording: what a player reads in a guide, never what people in the world know.
_GUIDE_RE = re.compile(r"\b(can be found|is found|are found|is located|located (?:in|at|near)|the (?:last )?dragonborn|the player|"
                       # a guide's view of the story: who the player fights in the end
                       r"(?:main|primary|supporting) antagonist|"
                       r"you can|quest|walkthrough|tutorial|console|wears?\b|wearing|carries|equipped|spells?\b|"
                       r"\d{1,2}\s?(?:am|pm)\b|schedule|sells?\b|buy|merchant|gold\b|septims?\b|level \d|in skyrim|dragon language|initially|depending on|if you|once you|after you|"
                       # room inventories and loot: what a guide lists, not what anyone talks about
                       r"owned (?:single |double )?beds?|common books?|loose (?:gold|coins?)|bottles? of|potions? of|dresser|end table|"
                       r"night ?stand|wardrobe|cupboard|satchel|knapsack|leveled|randomly|random (?:items?|loot)|(?:un)?locked chest|"
                       r"(?:novice|apprentice|adept|expert|master)-locked|skill books?|(?:reading|in) (?:his|her|their|the) (?:journal|diary|note)|"
                       r"research notes|can be (?:picked|looted|taken)|respawn|"
                       # wiki and game-file wording: audio links, form ids, add-ons, patches, bonuses
                       r"\.ogg\b|\(\s*listen\b|FormID|Creation (?:Club|Kit)|installed|DLC|lore (?:page|article)|bonus(?:es)?|"
                       r"(?:unofficial |official )?patch(?:ed|es)? \d|unofficial patch|patched|add-ons?|"
                       # word walls, things to buy for a house, quest-timed notes
                       r"word walls?|purchas\w*|upgrades?)|†|"
                       # a quest named by its title in quotes ("The Cure for Madness"), and a guide's objectives
                       r"\"(?-i:[A-Z])[^\"]{3,60}\"|"
                       r"(?:^|[.!?]\s+)(?:Journey|Retrieve|Find|Speak|Travel|Return|Bring|Go|Follow|Enter|Take) ", re.I | re.M)


def is_guide_text(sentence):
    return bool(_GUIDE_RE.search(sentence or ""))


# a wiki roster or shop list entry ("Alding – A Pirate of the Blood Horkers."), not something people say
_LIST_ENTRY_RE = re.compile(r"^[A-Z][^.!?–—]{0,60} [–—] ")


def is_fragment(sentence):
    # a piece cut mid-sentence by the wiki parser, a stray line of dialogue, or a list entry
    s = (sentence or "").strip()
    return not s or s[0].islower() or len(s.split()) < 6 or bool(_LIST_ENTRY_RE.match(s))


# People: one who-and-where line, never the wiki's narration. Who has heard of whom: rulers everywhere, high-standing
# people (court, guild heads) in their hold or by well-travelled folk, everyone else only in their own town.
# Outlaws and monsters by nobody.
_HIDDEN_JOBS = {"bandit", "thief", "necromancer", "vampire", "creature", "assassin", "cultist", "forsworn", "warlock"}
# Minor places: one what-and-where line, known in their hold.
MINOR = {"house", "store", "inn", "farm", "mine", "shack", "building", "dock", "guild", "temple", "shrine", "palace",
         "military", "camp_military", "grove", "ship", "monastery"}
_KIND_WORD = {"store": "shop", "camp_military": "army camp", "military": "military post", "guild": "guild hall"}
MINOR_TIED_LEVEL = 4  # a tie or the own town: known from outside even in another hold (Ivarstead and High Hrothgar)


def _person_key(name):
    """A Jarl's name without the title, lower case: the game says "Elisif the Fair", a profile "Jarl Elisif the Fair"."""
    key = " ".join(str(name or "").split()).lower()
    return key[5:] if key.startswith("jarl ") else key


def plain_name(name):
    """A name without a leading "Jarl " (the line says "Jarl" itself where it needs it)."""
    text = " ".join(str(name or "").split())
    return text[5:] if text.lower().startswith("jarl ") else text


_HOLD_RULERS = {"table": None}


def starting_rulers():
    """{hold: (Jarl's profile name, their seat)} of the Jarls the game starts with (profiles.json: standing "ruler",
    a member of a court, a home in a hold)."""
    if _HOLD_RULERS["table"] is None:
        table = {}
        for p in K.profiles().values():
            hold = K.norm_hold(p.get("hold"))
            if p.get("standing") == "ruler" and p.get("profession") == "court" and hold and p.get("home"):
                table.setdefault(hold, (p["name"], p["home"]))
        _HOLD_RULERS["table"] = table
    return _HOLD_RULERS["table"]


def current_ruler(hold, rulers=None):
    """(the Jarl ruling this hold now, the one they replaced or "") by the game side's ruler checks (rulers: {hold:
    {"ruler", "was"}}), else the starting Jarl; ("", "") for a hold without one."""
    hold = K.norm_hold(hold)
    changed = (rulers or {}).get(hold) if hold else None
    if isinstance(changed, dict) and changed.get("ruler"):
        return changed["ruler"], changed.get("was") or ""
    return (starting_rulers().get(hold) or ("", ""))[0], ""


def _ruler_change_line(title, hold, rulers):
    """"X rules H now, in place of Y." for the Jarl the war put in; "X no longer rules H; Y does now." for the one it
    replaced; None when the hold kept its starting Jarl or the person is neither."""
    changed = (rulers or {}).get(K.norm_hold(hold)) if hold else None
    if not isinstance(changed, dict) or not changed.get("ruler"):
        return None
    now, was = changed["ruler"], changed.get("was") or ""
    if _person_key(title) == _person_key(now):
        return f"{plain_name(title)} rules {hold} now" + (f", in place of {plain_name(was)}." if was else ".")
    return f"{plain_name(title)} no longer rules {hold}; {plain_name(now)} does now."


def _rulers_by_person(rulers):
    """{person key: hold} of the Jarls the war put in, and of those it replaced."""
    out = {}
    for hold, changed in (rulers or {}).items():
        if isinstance(changed, dict):
            for name in (changed.get("ruler"), changed.get("was")):
                if name:
                    out[_person_key(name)] = hold
    return out


def people_line(title, listener, rulers=None):
    changed_hold = _rulers_by_person(rulers).get(_person_key(title))
    if changed_hold:
        return _ruler_change_line(title, changed_hold, rulers)
    who = K.profile_for(title) or {}
    if not who:
        return None
    job = (who.get("profession") or "").replace("_", " ")
    home, hold = who.get("home") or "", who.get("hold") or ""
    tied = any(isinstance(t, dict) and (t.get("npc") or "").lower() == title.lower() for t in listener.get("ties") or [])
    if who.get("profession") in _HIDDEN_JOBS and not tied:
        return None
    standing = who.get("standing")
    # only a Jarl or the Emperor is known everywhere; Daedra, dragons, Miraak and Harkon are "ruler" too
    is_ruler = standing == "ruler" and who.get("profession") in ("court", "noble")
    deposed = _ruler_change_line(title, hold, rulers) if is_ruler and who.get("profession") == "court" else None
    if deposed:
        return deposed  # a deposed Jarl the game side did not name as "was"
    same_town = home and home.lower() == (listener.get("home") or "").lower()
    same_hold = hold and hold.lower() == (listener.get("hold") or "").lower()
    known = tied or is_ruler or same_town or (standing == "high" and (same_hold or listener.get("travel") == "province"))
    if not known or not home:
        return None
    if is_ruler and hold:
        return f"{title} rules {hold} from {home}."
    job = {"": "local", "commoner": "local", "court": "member of the court"}.get(job, job)
    where = home if same_hold else f"{home}, {hold}" if hold else home
    return f"{title} is {'an' if job[0] in 'aeiou' else 'a'} {job} in {where}."


def minor_line(art, listener, level=0):
    hold = art.get("hold") or ""
    if not hold or (hold.lower() != (listener.get("hold") or "").lower() and level < MINOR_TIED_LEVEL):
        return None
    kind = _KIND_WORD.get(art.get("place_kind"), art.get("place_kind") or "place").replace("_", " ")
    where = art.get("town") or K.resolve_place(art["title"]).get("town") or hold
    return f"{art['title']} is {'an' if kind[0] in 'aeiou' else 'a'} {kind} in {where}."


# --- what the player's line is about ------------------------------------------------------------------------------------

TOWN_KINDS = {"city", "town", "village", "settlement"}
FOLLOW_UP_ARTICLES = 2  # a follow-up line ("tell me more", "what else is there?") goes on with up to this many names
# a question, or a request to hear about something: place words and roles count only in one ("I like this town")
_ASKING_RE = re.compile(r"\b(?:who|whom|whose|where|which|what|tell me|is there|are there|any)\b", re.I)
# "is there"/"are there" ask whether something exists; they do not point back at a place
_EXISTS_RE = re.compile(r"\b(?:is|are) there\b", re.I)
_THERE_RE = re.compile(r"\bthere\b|\bthat place\b", re.I)
# a line that goes on about what was just talked about ("what else?", "who are they?", "where is that?")
_FOLLOW_RE = re.compile(r"\b(?:he|she|it|its|they|them|their|him|her|his|there|that|those|more|else)\b", re.I)
# words for the place the talk is in -> which part of it they mean
PLACE_WORDS = (
    (re.compile(r"\bthis (?:town|city|village)\b|\bwhat (?:town|city|village) is this\b", re.I), "town"),
    (re.compile(r"\bthis hold\b|\bwhat hold\b", re.I), "hold"),
    (re.compile(r"\bthis place\b|\babout here\b|\bwhere are we\b|\bwhat place is this\b", re.I), "name"),
)
# words for someone or something every town has -> the role
ROLE_WORDS = (
    (re.compile(r"\bjarls?\b|\bwho (?:rules|runs|governs)\b|\bin charge\b|\bruler\b", re.I), "ruler"),
    (re.compile(r"\binns?\b|\btaverns?\b", re.I), "inn"),
    (re.compile(r"\btemples?\b", re.I), "temple"),
    (re.compile(r"\bthe keep\b|\bpalace\b|\bcastle\b", re.I), "palace"),
)
ROLE_PLACE_KINDS = {"inn": {"inn"}, "temple": {"temple"}, "palace": {"palace"}}
ROLE_PLACES_MAX = {"inn": 2, "temple": 1, "palace": 1}  # a city with two inns names both; the keep, not its dungeon


def article_of(db, name):
    """The lore article id of a name (a Jarl's with or without "Jarl"), or None."""
    for key in (" ".join(str(name or "").split()).lower(), _person_key(name)):
        if key and key in db.names:
            return db.names[key]
    return None


def where_is(db, place):
    """{"name", "town", "hold"} of a location: by places.json (a house, shop or inn inside a town counts as the town, a
    hold is its own hold), else by its lore article; {} for an empty one."""
    name = " ".join(str(place or "").split())
    if not name:
        return {}
    info = K.resolve_place(name)
    art = db.articles.get(article_of(db, name)) or {}
    kind = info.get("kind") or art.get("place_kind")
    town = name if kind in TOWN_KINDS else info.get("town") or art.get("town") or ""
    hold = (info.get("hold") or K.norm_hold(art.get("hold")) or (K.norm_hold(name) if kind == "hold" else None)
            or K.resolve_place(town).get("hold") or K.norm_hold(town) or "")
    return {"name": art.get("title") or name, "town": town, "hold": hold}


def _ruler_articles(db, where, rulers):
    name, _ = current_ruler(where.get("hold"), rulers)
    found = article_of(db, name) if name else None
    return [found] if found is not None else []


def _town_place_articles(db, where, role):
    town = (where.get("town") or "").lower()
    if not town:
        return []
    kinds = ROLE_PLACE_KINDS[role]
    keys = sorted(k for k, v in K.places().items() if v.get("kind") in kinds and (v.get("town") or "").lower() == town)
    return [db.names[k] for k in keys if k in db.names][:ROLE_PLACES_MAX[role]]


_ROLE_FINDERS = {"ruler": lambda db, where, rulers: _ruler_articles(db, where, rulers),
                 **{role: (lambda db, where, rulers, role=role: _town_place_articles(db, where, role))
                    for role in ROLE_PLACE_KINDS}}


def _role_articles(db, text, where, rulers):
    out = []
    for pattern, role in ROLE_WORDS:
        if pattern.search(text):
            out += _ROLE_FINDERS[role](db, where, rulers)
    return out


def _place_word_articles(db, text, where):
    found = (article_of(db, where.get(part)) for pattern, part in PLACE_WORDS if pattern.search(text) and where.get(part))
    return [a for a in found if a is not None]


def _first_place(db, article_ids):
    return next((db.articles[a]["title"] for a in article_ids if db.articles[a]["kind"] == "place"), None)


def _focus(db, text, player, earlier, reply_names, place):
    """Where a role word points: a place the line names, else the place just talked about when the line says "there",
    else where the talk is."""
    named = _first_place(db, player)
    if not named and _THERE_RE.search(_EXISTS_RE.sub(" ", text)):
        named = _first_place(db, list(earlier) + list(reply_names))
    return where_is(db, named or place)


def choose_articles(db, text, place=None, recent=None, reply="", rulers=None):
    """[(article id, source)] the player's line is about, most wanted first. Sources: "role" (the Jarl, the inn, the
    temple or the keep of the place meant), "player" (named in the line), "place" (this town, this hold, this place),
    "recent" (named earlier in this talk) and "reply" (named in the NPC's last reply); the last two only for a line that
    names nothing itself and goes on about what was said ("tell me more", "who are they?")."""
    player = db.find_articles(text)
    earlier = [a for a in recent or [] if a in db.articles][:FOLLOW_UP_ARTICLES]
    follows = not player and bool(_FOLLOW_RE.search(_EXISTS_RE.sub(" ", text)))
    reply_names = db.find_articles(reply) if follows and reply else []
    roles, words = [], []
    if _ASKING_RE.search(text):
        roles = _role_articles(db, text, _focus(db, text, player, earlier, reply_names, place), rulers)
        words = [] if roles else _place_word_articles(db, text, where_is(db, place))
    # the Jarl before the city: "who is the Jarl of Riften?" is answered by Laila, not by the city's lead
    chosen = [(a, "role") for a in roles] + [(a, "player") for a in player] + [(a, "place") for a in words]
    if not chosen and follows:
        chosen = ([(a, "recent") for a in earlier] + [(a, "reply") for a in reply_names])[:FOLLOW_UP_ARTICLES]
    seen, out = set(), []
    for aid, source in chosen:
        if aid not in seen:
            seen.add(aid)
            out.append((aid, source))
    return out[:MAX_ARTICLES]


def remember(recent, article_ids):
    """Keeps the talk's newest articles first in recent (a list, updated in place) for the next follow-up line."""
    if recent is None or not article_ids:
        return
    recent[:] = list(dict.fromkeys(list(article_ids) + list(recent)))[:FOLLOW_UP_ARTICLES]


# --- how sure the NPC is ----------------------------------------------------------------------------------------------

FIRST_HAND_GAP = 2  # a level this far above a fact's depth: they know it first hand
CONFIDENCE = {"first_hand": "", "heard": "Has heard: ", "rumour": "Rumour says: "}
UNKNOWN_LINE = "{npc} has only heard the name {name}, nothing more."


def _is_far(art, area, profile):
    """A place outside the NPC's own hold and its neighbours, or outside Skyrim."""
    if art.get("kind") != "place":
        return False
    if area == "tamriel":
        return True
    own = K.norm_hold(profile.get("hold"))
    place_hold = K.norm_hold(art.get("hold")) or K.norm_hold(art.get("title"))
    return not own or place_hold not in K.NEIGHBOURS.get(own, ())


def confidence(art, depth, level, profile, npc_levels=None):
    """How the NPC knows a wiki fact: "first_hand" (their level well above its depth, or a place in their own hold),
    "rumour" (a far place, or an area or topic they know next to nothing of), else "heard"."""
    area, topic = LV.lore_tags(art, profile)
    if level - depth >= FIRST_HAND_GAP or area in ("village", "hold"):
        return "first_hand"
    known = LV.level(npc_levels, area, topic)
    if _is_far(art, area, profile) or (known is not None and known <= 1):
        return "rumour"
    return "heard"


def without_confidence(line):
    """A fact line without its "Has heard: " / "Rumour says: " start."""
    for prefix in CONFIDENCE.values():
        if prefix and line.startswith(prefix):
            return line[len(prefix):]
    return line


def _never_confirmed(art):
    """Names that get no "only heard the name" line either: secret groups and places, and hidden people (outlaws,
    cultists, vampires), whose names alone would tell the player they are real."""
    if art["title"].lower() in SECRET_TITLES:
        return True
    return art["kind"] == "npc" and (K.profile_for(art["title"]) or {}).get("profession") in _HIDDEN_JOBS


# --- the lookup ---------------------------------------------------------------------------------------------------------

def _is_home(art, profile):
    # their own home needs no lore: they live there, and the scene already names it
    home = (profile.get("home") or "").lower()
    return bool(home) and art["kind"] == "place" and art["title"].lower() == home


def _generated_lines(db, arts, profile, levels, rulers, present=()):
    """People and minor places get one generated line instead of their wiki facts: {article id: line or None}. A minor
    place the talk is in (present) is known to everyone standing in it."""
    generated = {}
    for a in arts:
        art = db.articles[a]
        if art["kind"] == "npc":
            generated[a] = people_line(art["title"], profile, rulers)
        elif art["kind"] == "place" and art["place_kind"] in MINOR:
            level = max(levels[a], MINOR_TIED_LEVEL) if a in present else levels[a]
            generated[a] = minor_line(art, profile, level)
    return generated


def _candidates(db, arts, text, profile, world, sent, npc_levels, rulers, present=()):
    """(candidate lines, ids of the articles something passed every filter for). A candidate is (order, depth, rank,
    sort id, fact id, tokens, text); the filters: guide text, fragments, dangerous places (one rumour), hidden groups
    (one lead), secrets (only those in on them), the NPC's levels, inside facts (level 5), recent facts for the ancient."""
    levels = {a: LV.lore_level(_article_level(profile, db.articles[a]), db.articles[a], profile, npc_levels) for a in arts}
    words = [w for w in _WORD_RE.findall(text.lower()) if w not in _STOP and len(w) > 2]
    ancient = profile.get("era") == "ancient"
    name = K.own_name(profile)  # "" for a profile built from game data: no secrets
    dangerous = {a for a in arts if db.articles[a]["kind"] == "place" and db.articles[a]["place_kind"] in DANGEROUS}
    hidden = {a for a in arts if db.articles[a]["title"].lower() in HIDDEN_TITLES | SECRET_TITLES} - dangerous
    hidden_lead = {a for a in hidden if db.articles[a]["title"].lower() in SECRET_TITLES}  # no lead at all
    generated = _generated_lines(db, arts, profile, levels, rulers, present)
    leads, cands, reached = {}, [], set()
    for fid, aid, depth, inside, secret, era, ntok, ftext, rank in db.facts(arts, words):
        lvl = levels[aid]
        if aid in dangerous:
            if not inside and (aid not in leads or depth < leads[aid][0]):
                leads[aid] = (depth, ftext)
            continue
        if aid in generated and not secret:
            continue
        if not secret and (is_guide_text(ftext) or is_fragment(ftext)):
            continue
        if aid in hidden and not secret:
            if depth > 1 or aid in hidden_lead:
                continue
            hidden_lead.add(aid)
        if secret:
            # Secrets ignore levels both ways: only those in on it, and they know it fully.
            if not K.knows_secret(name, secret, world):
                continue
        elif depth > lvl or (inside and lvl < 5):
            continue
        if ancient and era == "4E":
            continue
        reached.add(aid)
        if sent is not None and fid in sent:
            continue
        prefix = "" if secret else CONFIDENCE[confidence(db.articles[aid], depth, lvl, profile, npc_levels)]
        cands.append((arts.index(aid), depth, rank, str(fid), fid, ntok + (len(prefix) + 3) // 4, prefix + ftext))
    for aid, line in generated.items():
        if line:
            reached.add(aid)
            if sent is None or f"who:{aid}" not in sent:
                cands.append((arts.index(aid), 0, 0.0, f"who:{aid}", f"who:{aid}", (len(line) + 3) // 4, line))
    for aid in dangerous:
        art = db.articles[aid]
        lines = place_secrets(art["title"], name, world)
        if levels[aid] >= RUMOR_DEPTH:
            lines.insert(0, (f"rumor:{aid}", rumor(art, leads.get(aid, (0, ""))[1])))
        if lines:
            reached.add(aid)
        for depth, (fid, ftext) in enumerate(lines):
            if sent is None or fid not in sent:
                cands.append((arts.index(aid), depth, 0.0, fid, fid, (len(ftext) + 3) // 4, ftext))
    return cands, reached


def _first_sentence(line):
    """A fact's first sentence, lower case: the wiki often repeats its lead as the start of a longer fact."""
    return re.split(r"(?<=[.!?])\s", without_confidence(line).strip(), maxsplit=1)[0].lower()


def _turns(cands):
    """The candidates article by article in turn, each article's best first: a line naming two places gets the lead
    of both before the second fact of either."""
    position, ranked = {}, []
    for cand in sorted(cands, key=lambda c: c[:4]):
        ranked.append((position.get(cand[0], 0), cand[0], cand))
        position[cand[0]] = ranked[-1][0] + 1
    return [cand for _, _, cand in sorted(ranked, key=lambda r: r[:2])]


def _within_budget(cands, budget, sent):
    """The candidates in turn that fit the budget, a fact repeating one already chosen left out: (lines, tokens)."""
    out, used, told = [], 0, set()
    for _, _, _, _, fid, ntok, ftext in _turns(cands):
        head = _first_sentence(ftext)
        if head in told:
            if sent is not None:
                sent.add(fid)  # the same fact again: never "new" in a later line either
            continue
        if used + ntok > budget:
            continue
        told.add(head)
        out.append(ftext)
        used += ntok
        if sent is not None:
            sent.add(fid)
    return out, used


def _unknown_lines(db, chosen, reached, profile, sent, budget):
    """"<NPC> has only heard the name <X>, nothing more." for each name the player said that every filter blocked
    (not for names whose facts were all told already), once a talk."""
    out, used = [], 0
    for aid, source in chosen:
        art = db.articles[aid]
        key = f"name:{aid}"
        if source != "player" or aid in reached or _never_confirmed(art) or (sent is not None and key in sent):
            continue
        line = UNKNOWN_LINE.format(npc=profile.get("name") or "They", name=art["title"])
        cost = (len(line) + 3) // 4
        if used + cost > budget:
            break
        out.append(line)
        used += cost
        if sent is not None:
            sent.add(key)
    return out


def retrieve(text, npc_profile, budget=150, world=None, sent=None, db_path=None, npc_levels=None, place=None,
             recent=None, reply="", rulers=None):
    """{"facts": lore lines, "unknown": "only heard the name" lines, "articles": the article ids looked at}.

    sent: optional set of fact ids already given this conversation; updated in place.
    npc_levels: the NPC's knowledge levels (the Hub's awareness), or None to go by the profile alone.
    place: where the talk is (Mantella's location), for "this town", "the Jarl", "the inn" and the like.
    recent: this NPC's articles from earlier lines of the talk (a list, updated in place), for follow-up lines.
    reply: the NPC's last reply; names in it are looked up for a follow-up line that names nothing itself.
    rulers: {hold: {"ruler", "was"}} for holds the civil war gave to another Jarl.
    Every article goes through the same filters, however it was found. Never raises: any error returns nothing."""
    empty = {"facts": [], "unknown": [], "articles": []}
    try:
        if not text or budget <= 0:
            return empty
        db = get_db(db_path)
        if db is None:
            return empty
        profile = npc_profile if isinstance(npc_profile, dict) else {}
        chosen = [(a, source) for a, source in choose_articles(db, text, place, recent, reply, rulers)
                  if not _is_home(db.articles[a], profile)]
        if not chosen:
            return empty
        arts = [a for a, _ in chosen]
        remember(recent, arts)
        here = where_is(db, place)
        present = {article_of(db, here.get("name")), article_of(db, here.get("town"))} - {None}
        cands, reached = _candidates(db, arts, text, profile, world, sent, npc_levels, rulers, present)
        facts, used = _within_budget(cands, budget, sent)
        unknown = _unknown_lines(db, chosen, reached, profile, sent, budget - used)
        return {"facts": facts, "unknown": unknown, "articles": arts}
    except Exception:  # noqa: BLE001 - lore is optional, never break the reply
        return empty


def lookup(text, npc_profile, budget=150, world=None, sent=None, db_path=None, npc_levels=None, place=None,
           recent=None, reply="", rulers=None):
    """Lore lines for this NPC about what text names or points at, within budget tokens: the facts, then one "only
    heard the name" line per name they know nothing more of. See retrieve() for the arguments. Never raises."""
    found = retrieve(text, npc_profile, budget, world, sent, db_path, npc_levels, place, recent, reply, rulers)
    return found["facts"] + found["unknown"]
