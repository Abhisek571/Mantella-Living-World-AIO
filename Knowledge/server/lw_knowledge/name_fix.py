"""Names the speech recognizer got nearly right: "Twema" for Dwemer, "Marketh" for Markarth, "on Dolma" for Ondolemar.
A word is compared with the lore names by its sound skeleton (consonants only, voiced and voiceless pairs as one, a
final r dropped), so a near miss finds the name it was meant to be. Only capitalised words that do not start a sentence
are tried: the recognizer writes a name it does not know with a capital.
A wrong guess is worse than none (the NPC starts talking about someone nobody mentioned), and followers and other modded
NPCs have names no lore file knows. So only a well-known name is ever guessed, only when the letters are close too, and
a name the talk already holds is never changed."""
import re
from difflib import SequenceMatcher

MIN_SKELETON = 3      # shorter skeletons ("Hello" -> "l") match far too much
CLOSE_SKELETON = 0.85  # how alike two skeletons of 4+ sounds must be when they are not the same
CLOSE_LETTERS = 0.8    # and the words themselves: "Soren" has Serana's consonants, "Taliesin" nearly those of Talos
KNOWN_WORD = 4         # each word this long of a known name is itself known ("Bannered", "Stormcloak")
JOINABLE = 4           # a short word before a capitalised one may be part of it ("on Dolma" -> Ondolemar)

DIGRAPHS = (('ph', 'f'), ('th', 't'), ('ck', 'k'), ('sh', 's'), ('ch', 'k'))
SOUNDS = str.maketrans({'d': 't', 'b': 'p', 'g': 'k', 'c': 'k', 'q': 'k', 'z': 's', 'v': 'f', 'j': 'k'})
SILENT = set('aeiouyh')
# capitalised words that are not names (the recognizer capitalises these too)
NOT_NAMES = {'i', 'im', "i'm", 'ill', 'ive', 'id', 'god', 'gods', 'sir', 'madam', 'lady', 'lord', 'mister', 'miss',
             'okay', 'ok', 'yes', 'no', 'hey', 'hello', 'thanks', 'please', 'sorry', 'mortal', 'mortals'}
# mishearings seen in live tests whose letters are too far off for CLOSE_LETTERS
HEARD_BEFORE = {'twema': 'dwemer'}
WORD = re.compile(r"[A-Za-z][A-Za-z'\-]*")
SENTENCE_END = re.compile(r'[.!?]\s*$')


def skeleton(word: str) -> str:
    """The consonant sounds of a word: 'Dwemer' -> 'twm', 'Twema' -> 'twm', 'Markarth' -> 'mrkrt'."""
    text = re.sub(r'[^a-z]', '', str(word or '').lower())
    for pair, sound in DIGRAPHS:
        text = text.replace(pair, sound)
    out = []
    for ch in text.translate(SOUNDS):
        if ch in SILENT or (out and out[-1] == ch):
            continue
        out.append(ch)
    if len(out) > MIN_SKELETON and out[-1] == 'r':
        out.pop()
    return ''.join(out)


class NameIndex:
    """names: every lore name, never changed. well_known: the ones a misheard word may be changed into."""

    def __init__(self, names, well_known=()):
        targets = {str(n).strip().lower() for n in well_known}
        self.exact = set()
        self.by_skeleton = {}
        for name in [*names, *targets]:
            low = str(name or '').strip().lower()
            if not low:
                continue
            self.exact.add(low)
            self.exact.update(w for w in re.findall(r"[a-z'\-]+", low) if len(w) >= KNOWN_WORD)
            key = skeleton(low)
            if low in targets and ' ' not in low and len(key) >= MIN_SKELETON:  # a heard word is fixed to a one-word name only
                self.by_skeleton.setdefault(key, set()).add(low)

    def best(self, heard: str, joined: bool = False) -> str | None:
        found = self.scored(heard, joined)
        return found[2] if found else None

    def scored(self, heard: str, joined: bool = False):
        """(skeleton likeness, letter likeness, name) of the one well-known name this heard word was most likely meant to
        be; None when none is close or two tie. A joined pair needs the same skeleton."""
        before = HEARD_BEFORE.get(heard.lower())
        if before in self.exact:
            return 1.0, 1.0, before
        key = skeleton(heard)
        if len(key) < MIN_SKELETON:
            return None
        flat = heard.lower().replace(' ', '')
        scored = []
        for other, names in self.by_skeleton.items():
            if joined and other != key:
                continue
            close = 1.0 if other == key else (SequenceMatcher(None, key, other).ratio() if len(key) >= 4 else 0.0)
            if close < CLOSE_SKELETON:
                continue
            for name in names:
                letters = SequenceMatcher(None, flat, name.replace(' ', '')).ratio()
                if letters >= CLOSE_LETTERS:
                    scored.append((close, letters, name))
        if not scored:
            return None
        scored.sort(reverse=True)
        if len(scored) > 1 and scored[0][:2] == scored[1][:2]:
            return None
        return scored[0]


def _candidates(text: str):
    """(word, joined) per capitalised word that does not start a sentence: the word as (start, end, heard), and the
    word joined with the short word before it ("on Dolma"), or None."""
    words = list(WORD.finditer(text))
    for i, match in enumerate(words):
        word = match.group(0)
        before = text[:match.start()]
        starts_sentence = not before.strip() or SENTENCE_END.search(before)
        if starts_sentence or not word[0].isupper() or word.lower() in NOT_NAMES:
            continue
        joined = None
        if i > 0 and len(words[i - 1].group(0)) <= JOINABLE and text[words[i - 1].end():match.start()].strip() == '':
            prev = words[i - 1]
            joined = (prev.start(), match.end(), prev.group(0) + ' ' + match.group(0))
        yield (match.start(), match.end(), word), joined


def _bare(word: str) -> str:
    return re.sub(r"'s$", '', word.lower())  # "Ulfric's" is a known name too


def names_in(text: str) -> set[str]:
    """Every capitalised word of a text, lower case and without 's: the names it holds (other words do no harm)."""
    return {_bare(word) for word in WORD.findall(str(text or '')) if word[0].isupper()}


def _is_known(heard: str, *known) -> bool:
    """Whether the word, or the same word with or without a plural s ("Argonians", "Greybeard"), is in one of the sets."""
    word = _bare(heard)
    forms = {word, word + 's', word.removesuffix('s')}
    return any(not forms.isdisjoint(names) for names in known)


def fix(text: str, index: NameIndex, talk_names=frozenset()) -> tuple[str, list[tuple[str, str]]]:
    """(text with near-miss names replaced by the lore name, [(heard, name)]). Known names, talk_names (lower-case names
    the talk already holds) and ordinary words stay."""
    text = str(text or '')
    if not index or not text:
        return text, []
    fixes = []
    for (start, end, heard), joined in _candidates(text):
        if _is_known(heard, index.exact, talk_names):
            continue
        single = index.scored(heard)
        pair = index.scored(joined[2].replace(' ', ''), joined=True) if joined else None
        if pair and (not single or pair[:2] > single[:2]):
            (start, end, heard), single = joined, pair
        name = single[2] if single else None
        if name and name.lower() != heard.lower():
            fixes.append((start, end, text[start:end], name))
    out = text
    for start, end, _, name in sorted(fixes, reverse=True):
        out = out[:start] + name.title() + out[end:]
    return out, [(heard, name.title()) for _, _, heard, name in fixes]


def note(fixes) -> str:
    """The line telling the model what the player most likely said; '' without fixes."""
    if not fixes:
        return ''
    said = ', '.join(f'{name} (written "{heard}")' for heard, name in fixes)
    return f"(The player said {said}; the transcript misspelled it. Answer as if you heard it clearly.)"
