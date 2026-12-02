"""Names the speech recognizer got nearly right: "Twema" for Dwemer, "Marketh" for Markarth, "on Dolma" for Ondolemar.
A word is compared with the lore names by its sound skeleton (consonants only, voiced and voiceless pairs as one, a
final r dropped), so a near miss finds the name it was meant to be. Only capitalised words that do not start a sentence
are tried: the recognizer writes a name it does not know with a capital, and a real name is never changed."""
import re
from difflib import SequenceMatcher

MIN_SKELETON = 3      # shorter skeletons ("Hello" -> "l") match far too much
CLOSE_SKELETON = 0.85  # how alike two skeletons of 4+ sounds must be when they are not the same
SAME_SOUND_LETTERS = 0.5  # letters needed when the skeletons are the same ("Twema" -> Dwemer)
CLOSE_LETTERS = 0.6    # and the words themselves, so a different word with the same consonants is not taken
JOINED_LETTERS = 0.7   # a joined pair ("on Dolma") must be closer still, and its skeleton the same
KNOWN_WORD = 4         # each word this long of a known name is itself known ("Bannered", "Stormcloak")
JOINABLE = 4           # a short word before a capitalised one may be part of it ("on Dolma" -> Ondolemar)

DIGRAPHS = (('ph', 'f'), ('th', 't'), ('ck', 'k'), ('sh', 's'), ('ch', 'k'))
SOUNDS = str.maketrans({'d': 't', 'b': 'p', 'g': 'k', 'c': 'k', 'q': 'k', 'z': 's', 'v': 'f', 'j': 'k'})
SILENT = set('aeiouyh')
# capitalised words that are not names (the recognizer capitalises these too)
NOT_NAMES = {'i', 'im', "i'm", 'ill', 'ive', 'id', 'god', 'gods', 'sir', 'madam', 'lady', 'lord', 'mister', 'miss',
             'okay', 'ok', 'yes', 'no', 'hey', 'hello', 'thanks', 'please', 'sorry'}
# everyday English first names: the recognizer spells these right when it hears them, so one is only changed into a
# well-known Skyrim name ("Serena" -> Serana), never into an obscure lore name that sounds the same ("Marcus" -> Markus,
# when the player said Markarth)
COMMON_NAMES = frozenset('''
aaron adam alan albert alex alexander alice amanda amy andrew angela anna anne anthony arthur barbara ben benjamin beth
betty bill bob brandon brian bruce carl carol caroline catherine charles charlie chris christian christina christopher
claire daniel david dennis diana donald dorothy douglas edward elena elizabeth emily emma eric eva frank fred gary george
grace greg harry helen henry jack jacob james jane jason jeff jennifer jeremy jerry jessica jim joe john jonathan joseph
joshua julia julie justin karen kate keith kelly kevin kyle larry laura lauren leo linda lisa louis lucas lucy luke maria
marcus margaret mark martha martin mary matt matthew max megan melissa michael michelle mike nancy nathan nicholas
nick nicole oliver olivia patrick paul peter philip rachel ralph rebecca richard robert roger ronald rose ruth ryan sam
samuel sandra sarah scott sean serena sharon simon sophia stephen steve steven susan thomas tim timothy tom tony victor
victoria walter william zach
'''.split())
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
    """Lore names of one or two words, by skeleton."""

    def __init__(self, names, well_known=()):
        self.well_known = {str(n).lower() for n in well_known}
        self.exact = set()
        self.by_skeleton = {}
        for name in names:
            low = str(name or '').strip().lower()
            if not low:
                continue
            self.exact.add(low)
            self.exact.update(w for w in re.findall(r"[a-z'\-]+", low) if len(w) >= KNOWN_WORD)
            key = skeleton(low)
            if ' ' not in low and len(key) >= MIN_SKELETON:  # a heard word is fixed to a one-word name only
                self.by_skeleton.setdefault(key, set()).add(low)

    def best(self, heard: str, joined: bool = False) -> str | None:
        found = self.scored(heard, joined)
        return found[2] if found else None

    def scored(self, heard: str, joined: bool = False):
        """The one lore name this heard word was most likely meant to be; None when none is close or two tie. A joined
        pair needs the same skeleton and closer letters."""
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
                need = JOINED_LETTERS if joined else (SAME_SOUND_LETTERS if close == 1.0 else CLOSE_LETTERS)
                if letters >= need:
                    scored.append((close, name in self.well_known, letters, name))
        if not scored:
            return None
        scored.sort(reverse=True)
        if len(scored) > 1 and scored[0][:3] == scored[1][:3] and scored[0][3] != scored[1][3]:
            return None
        close, _, letters, name = scored[0]
        return close, letters, name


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


def fix(text: str, index: NameIndex) -> tuple[str, list[tuple[str, str]]]:
    """(text with near-miss names replaced by the lore name, [(heard, name)]). Known names and ordinary words stay."""
    text = str(text or '')
    if not index or not text:
        return text, []
    fixes = []
    for (start, end, heard), joined in _candidates(text):
        if re.sub(r"'s$", '', heard.lower()) in index.exact:  # "Ulfric's" is a known name too
            continue
        single = index.scored(heard)
        pair = index.scored(joined[2].replace(' ', ''), joined=True) if joined else None
        if pair and (not single or pair[:2] > single[:2]):
            (start, end, heard), single = joined, pair
        name = single[2] if single else None
        if name and heard.lower() in COMMON_NAMES and name not in index.well_known:
            continue  # "Marcus" stays Marcus unless a well-known name was meant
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
