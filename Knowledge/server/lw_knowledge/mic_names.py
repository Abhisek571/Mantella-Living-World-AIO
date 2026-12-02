"""Skyrim names for the speech recognizer's hint (Direct AI Connect's mic_prompt hook). The recognizer spells what it
hears; a name it has never seen comes out as a near miss ("Twema" for Dwemer, "Marketh" for Markarth), and the lore
lookup then finds nothing. Naming the likely words before the player speaks fixes the spelling. The hint goes only to
the recognizer, never to the model, so it costs no tokens."""

# Places, groups, peoples, gods and well-known people a player is likely to say aloud. Kept short: the recognizer reads
# only the end of a long hint, and Mantella's own hint (who is talking, where) comes first.
CORE_NAMES = (
    'Skyrim', 'Tamriel', 'Cyrodiil', 'Morrowind', 'Solstheim', 'High Rock', 'Hammerfell', 'Elsweyr', 'Valenwood',
    'Black Marsh', 'Summerset', 'Whiterun', 'Solitude', 'Windhelm', 'Riften', 'Markarth', 'Morthal', 'Dawnstar',
    'Winterhold', 'Falkreath', 'Riverwood', 'Rorikstead', 'Ivarstead', 'Helgen', 'High Hrothgar', 'Sovngarde', 'Haafingar', 'Eastmarch', 'the Reach',
    'the Rift', 'the Pale', 'Hjaalmarch', 'Thalmor', 'Stormcloaks', 'Imperial Legion', 'Companions', 'Thieves Guild',
    'Dark Brotherhood', 'College of Winterhold', 'Greybeards', 'Blades', 'Dawnguard', 'Forsworn', 'Dwemer', 'Falmer',
    'Dunmer', 'Altmer', 'Bosmer', 'Khajiit', 'Argonian', 'Orsimer', 'Daedra', 'Talos', 'Akatosh', 'Dovahkiin',
    "Thu'um", 'Jarl', 'Ulfric Stormcloak', 'Tullius', 'Elisif', 'Balgruuf', 'Igmund', 'Ondolemar', 'Elenwen',
    'Delphine', 'Esbern', 'Paarthurnax', 'Alduin', 'Arngeir', 'Harkon', 'Serana', 'Brynjolf', 'Mercer Frey', 'Astrid',
    'Kodlak', 'Farengar', 'Molag Bal', 'Azura', 'Hircine', 'Mehrunes Dagon', 'Hermaeus Mora', 'Sheogorath',
)
MAX_RECENT = 8      # names from this talk's lore (what was just talked about) go first: the likeliest next words
MAX_HINT_CHARS = 900  # about 200 tokens; the recognizer keeps at most about 224 tokens of hint
LEAD = ' Names you may hear: '


def recent_names(recent: dict) -> list[str]:
    """The article titles this talk's lore used, newest last per NPC, without repeats, at most MAX_RECENT."""
    seen, out = set(), []
    for titles in (recent or {}).values():
        for title in reversed(list(titles or [])):
            name = str(title or '').strip()
            if name and name.lower() not in seen:
                seen.add(name.lower())
                out.append(name)
    return out[:MAX_RECENT]


def hint(prompt: str, recent: dict | None = None, people=()) -> str:
    """Mantella's hint plus the names, within MAX_HINT_CHARS; the hint unchanged when nothing fits."""
    prompt = str(prompt or '')
    taken = {p.lower() for p in people or ()} | {w.lower() for w in prompt.replace('.', ' ').split()}
    names, seen = [], set()
    for name in recent_names(recent or {}) + list(CORE_NAMES):
        low = name.lower()
        if low in seen or low in taken:
            continue
        seen.add(low)
        names.append(name)
    room = MAX_HINT_CHARS - len(prompt) - len(LEAD) - 1
    picked, used = [], 0
    for name in names:
        cost = len(name) + 2
        if used + cost > room:
            break
        picked.append(name)
        used += cost
    return prompt + LEAD + ', '.join(picked) + '.' if picked else prompt
