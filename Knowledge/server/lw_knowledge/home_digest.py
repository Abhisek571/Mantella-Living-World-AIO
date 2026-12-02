"""Home digest: a few short lines about the NPC's own town for the cached part of the prompt (who rules it, the inn and
who keeps it, the temple, the smith, the steward, and a nearby danger only as a rumour), so "who runs this town?" or
"where's the inn?" never waits for a lore lookup. Each line has a depth and is sent only when the NPC's village level
(the Hub's knowledge levels) reaches it; without levels every line is sent. A hold the civil war gave to another Jarl
names the Jarl ruling it now (the game side's ruler checks), never the one the war replaced.

Built from profiles.json, places.json and the lore database; nothing here raises."""
import logging

from . import knowledge as K
from . import levels as LV
from . import lore as L

DIGEST_BUDGET = 68  # tokens of lines per NPC (under 80 with the "What X knows of Y:" start), 4 characters a token
TOKEN_CHARS = 4
KEEPERS_MAX = 2  # names per inn or smithy
INNS_MAX = 2
# who keeps a place, by profession, and the place kinds they keep
KEEPER_KINDS = {"innkeeper": {"inn"}, "blacksmith": {"store"}}
STEWARD_WORD = "steward"
STEWARD_FACT_DEPTH = 2  # the steward is named in the lead of their article

_log = logging.getLogger('Mantella')
_cache = {}


def home_town(profile) -> str:
    """The town or city the NPC lives in (their home, or the town their home house or shop is in); '' for none."""
    home = (profile or {}).get("home") if isinstance(profile, dict) else None
    if not isinstance(home, str) or not home.strip():
        return ""
    info = K.resolve_place(home.strip())
    if info.get("kind") in L.TOWN_KINDS:
        return home.strip()
    town = info.get("town") or ""
    return town if K.resolve_place(town).get("kind") in L.TOWN_KINDS else ""


def _title(key) -> str:
    """A places.json key (lower case) as the lore article spells it, else as written."""
    db = L.get_db()
    aid = db.names.get(key) if db else None
    return db.articles[aid]["title"] if aid is not None else key.title()


def _places_in(town, kinds) -> list[str]:
    """Keys of the places of these kinds in the town, sorted; hideouts never."""
    low = town.lower()
    return sorted(k for k, v in K.places().items()
                  if v.get("kind") in kinds and (v.get("town") or "").lower() == low and not is_hideout(k))


def _alive(profile, dead) -> bool:
    return not dead or not any(K.same_base(profile.get("base_id") or "", d) for d in dead)


def _works_inside(profile, place_key) -> bool:
    return any(isinstance(t, dict) and t.get("inside") and (t.get("place") or "").lower() == place_key
               for t in profile.get("ties") or [])


_HIDEOUTS = {"set": None}


def is_hideout(place_key) -> bool:
    """A place mostly outlaws, thieves or cultists are at home in (the Ragged Flagon): never named as the town's shop
    or inn. An inn where one thief drinks is still the inn."""
    if _HIDEOUTS["set"] is None:
        counts = {}
        for p in K.profiles().values():
            hidden = p.get("profession") in L._HIDDEN_JOBS
            for t in p.get("ties") or []:
                if isinstance(t, dict) and t.get("inside") and isinstance(t.get("place"), str):
                    got = counts.setdefault(t["place"].lower(), [0, 0])
                    got[0 if hidden else 1] += 1
        _HIDEOUTS["set"] = {place for place, (hidden, others) in counts.items() if hidden > others}
    return place_key in _HIDEOUTS["set"]


def _keepers(place_key, profession, dead) -> list[str]:
    """Names of the people of this profession who work inside the place (their profile ties it, inside)."""
    names = {p["name"] for p in K.profiles().values()
             if p.get("profession") == profession and _alive(p, dead) and _works_inside(p, place_key)}
    return sorted(names)[:KEEPERS_MAX]


def _with_people(title, names) -> str:
    return f"{title} ({', '.join(names)})" if names else title


def _seat(town, hold):
    """The palace the hold is ruled from when this town is its seat: the one the starting Jarl lives in."""
    jarl = K.profile_for(L.starting_rulers().get(hold, ("", ""))[0]) or {}
    tied = {(t.get("place") or "").lower() for t in jarl.get("ties") or [] if isinstance(t, dict)}
    return next((_title(k) for k in _places_in(town, {"palace"}) if k in tied), "")


# --- the lines, each from the town's facts (ctx: town, hold, rulers, dead) -----------------------------------------------

def ruler_line(ctx):
    name, was = L.current_ruler(ctx["hold"], ctx["rulers"])
    if not name or not _alive(K.profile_for(name) or {}, ctx["dead"]):
        return None
    seat_town = L.starting_rulers().get(ctx["hold"], ("", ""))[1]
    instead = f", in place of {L.plain_name(was)}" if was else ""
    if seat_town.lower() == ctx["town"].lower():
        seat = _seat(ctx["town"], ctx["hold"]) or seat_town
        return f"Jarl {L.plain_name(name)} rules {ctx['hold']} from {seat}{instead}."
    return f"{ctx['town']} is in {ctx['hold']}, ruled by Jarl {L.plain_name(name)} from {seat_town}{instead}."


def inn_line(ctx):
    inns = [_with_people(_title(k), _keepers(k, "innkeeper", ctx["dead"])) for k in _places_in(ctx["town"], {"inn"})]
    inns = inns[:INNS_MAX]
    if not inns:
        return None
    return f"Inn: {inns[0]}." if len(inns) == 1 else f"Inns: {'; '.join(inns)}."


def temple_line(ctx):
    temples = [_title(k) for k in _places_in(ctx["town"], {"temple"})]
    return f"Temple: {temples[0]}." if temples else None


def smith_line(ctx):
    """The smithy and its smiths (blacksmiths tied to a shop in town), else the town's blacksmiths by name."""
    for key in _places_in(ctx["town"], KEEPER_KINDS["blacksmith"]):
        names = _keepers(key, "blacksmith", ctx["dead"])
        if names:
            return f"Smith: {_with_people(_title(key), names)}."
    town = ctx["town"].lower()
    names = sorted(p["name"] for p in K.profiles().values() if p.get("profession") == "blacksmith"
                   and (p.get("home") or "").lower() == town and _alive(p, ctx["dead"]))[:KEEPERS_MAX]
    return f"Smith: {', '.join(names)}." if names else None


def _is_steward(db, name) -> bool:
    aid = db.names.get(name.lower())
    if aid is None:
        return False
    with db.lock:
        rows = db.con.execute("SELECT text FROM facts WHERE article = ? AND depth <= ? AND inside = 0",
                              (aid, STEWARD_FACT_DEPTH)).fetchall()
    # "Proventus Avenicci is the Imperial steward to Jarl Balgruuf": their own lead calls them steward, not a mention of
    # someone else's steward in it
    first = name.split()[0].lower()
    return any(text.lower().startswith(first) and STEWARD_WORD in text.split(". ")[0].lower() for (text,) in rows)


def steward_line(ctx):
    """The steward of a hold's seat, only while it keeps its starting Jarl (a new Jarl brings their own) and only when
    exactly one steward is known there."""
    db = L.get_db()
    if db is None or (ctx["rulers"] or {}).get(ctx["hold"]):
        return None
    if L.starting_rulers().get(ctx["hold"], ("", ""))[1].lower() != ctx["town"].lower():
        return None
    town = ctx["town"].lower()
    stewards = [p["name"] for p in K.profiles().values() if p.get("profession") == "court"
                and (p.get("home") or "").lower() == town and _alive(p, ctx["dead"]) and _is_steward(db, p["name"])]
    return f"Steward: {stewards[0]}." if len(set(stewards)) == 1 else None


_DANGER = {"index": None}


def _lead(db, aid) -> str:
    with db.lock:
        row = db.con.execute("SELECT text FROM facts WHERE article = ? AND inside = 0 ORDER BY depth, seq LIMIT 1",
                             (aid,)).fetchone()
    return row[0] if row else ""


def danger_index(db) -> dict:
    """{town (lower case): [(title, where)]} of the dangerous places whose lead says they lie near, above, west of...
    a town; hidden and secret places never."""
    if _DANGER["index"] is None:
        index = {}
        hidden = L.HIDDEN_TITLES | L.SECRET_TITLES
        for aid, art in sorted(db.articles.items(), key=lambda item: item[1]["title"]):
            if art["kind"] != "place" or art["place_kind"] not in L.DANGEROUS or art["title"].lower() in hidden:
                continue
            for match in L._WHERE_RE.finditer(_lead(db, aid)):
                if match.group(1) != "in":
                    index.setdefault(match.group(2).lower(), []).append((art["title"], f"{match.group(1)} {match.group(2)}"))
                    break
        _DANGER["index"] = index
    return _DANGER["index"]


def danger_line(ctx):
    db = L.get_db()
    near = danger_index(db).get(ctx["town"].lower()) if db else None
    if not near:
        return None
    title, where = near[0]
    return f"Folk avoid {title}, {where}."


# (village level needed, line maker), most wanted first
LINES = ((1, ruler_line), (1, inn_line), (1, temple_line), (2, smith_line), (3, steward_line), (2, danger_line))


def _tokens(text) -> int:
    return (len(text) + TOKEN_CHARS - 1) // TOKEN_CHARS


def _within(lines, budget) -> list[str]:
    out, used = [], 0
    for line in lines:
        if used + _tokens(line) <= budget:
            out.append(line)
            used += _tokens(line)
    return out


def _town_lines(town, hold, village, rulers, dead) -> list[str]:
    ctx = {"town": town, "hold": hold, "rulers": rulers or {}, "dead": dead or set()}
    lines = [make(ctx) for depth, make in LINES if village is None or village >= depth]
    return _within([line for line in lines if line], DIGEST_BUDGET)


def _rulers_key(rulers):
    return tuple(sorted((h, str(r.get("ruler")), str(r.get("was"))) for h, r in (rulers or {}).items() if isinstance(r, dict)))


def digest_lines(profile, levels=None, rulers=None, dead=None) -> list[str]:
    """The NPC's home digest lines (at most DIGEST_BUDGET tokens), or [] without a known home town, for beings of
    another age, or without the lore database. levels: the NPC's knowledge levels (None: every line); rulers: {hold:
    {"ruler", "was"}} for holds the war gave to another Jarl; dead: base ids the game found dead."""
    try:
        profile = profile if isinstance(profile, dict) else {}
        town = home_town(profile)
        if not town or profile.get("era") == "ancient" or profile.get("profession") == "creature" or L.get_db() is None:
            return []
        hold = K.resolve_place(town).get("hold") or K.norm_hold(profile.get("hold")) or ""
        village = LV.level(levels, "village")
        key = (town.lower(), hold, village, _rulers_key(rulers), tuple(sorted(dead or ())))
        if key not in _cache:
            _cache[key] = _town_lines(town, hold, village, rulers, dead)
        return list(_cache[key])
    except Exception as e:  # noqa: BLE001 - the digest is optional, never break a reply
        _log.warning(f"Knowledge: home digest left out ({e})")
        return []


def reset():
    """Forgets the built digests and the danger index (after the data or the lore database changed)."""
    _cache.clear()
    _DANGER["index"] = None
    _HIDEOUTS["set"] = None


def digest_block(entries) -> str:
    """The prompt text for [(name, profile, lines)]: one line per town, the NPCs who share the same lines named together
    ("What Camilla Valerius and Faendal know of Riverwood: ...")."""
    groups = {}
    for name, profile, lines in entries:
        if lines:
            groups.setdefault((home_town(profile), tuple(lines)), []).append(name)
    out = []
    for (town, lines), names in groups.items():
        who = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
        out.append(f"What {who} know{'s' if len(names) == 1 else ''} of {town}: {' '.join(lines)}")
    return "\n".join(out)
