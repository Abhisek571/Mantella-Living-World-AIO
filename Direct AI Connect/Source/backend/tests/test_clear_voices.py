"""Offline tests for clear Mantella voices: the backend copy (src/clear_voices.py) and where game_manager calls it, the
game script's topic switch (Scripts/Source/MantellaConversation.psc), and the plugin source (Source/make_plugin.py and
the built Mantella - Direct AI Connect.esp). Run with a Python 3.11: test_clear_voices.py <repo Source/backend dir>"""
import ast, filecmp, importlib.util, json, os, re, struct, sys, tempfile
from pathlib import Path
from types import SimpleNamespace as NS

BACKEND = Path(sys.argv[1]).resolve()
ROOT = BACKEND.parent.parent
FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


C = load('clear_voices', BACKEND / 'src/clear_voices.py')
P = load('make_plugin', ROOT / 'Source/make_plugin.py')
STOCK = {1: 'MantellaDi_MantellaDialogu_00001D8B_1', 2: 'MantellaDi_MantellaDialogu_0018B644_1'}  # stock Skyrim.DIALOGUELINE1/2_FILENAME

# ---------- names ----------
check('stock names as stock Mantella writes them', {k: v[0] for k, v in C.TOPICS.items()} == STOCK)
check('the naming rule gives the stock names from Mantella.esp',
      P.info_file_name('MantellaDialogue', 'MantellaDialogueLine', 0x001D8B) == STOCK[1]
      and P.info_file_name('MantellaDialogue', 'MantellaDialogueLine2', 0x18B644) == STOCK[2])
check('the naming rule drops the load-order byte', P.info_file_name('MantellaDialogue', 'MantellaDialogueLine', 0x6F001D8B) == STOCK[1])
check('short EditorIDs are kept whole', P.info_file_name('MQ101', 'Hello', 0x1234) == 'MQ101_Hello_00001234_1')
check('a short quest leaves the topic the rest of the 25 characters',
      P.info_file_name('Q', 'T' * 30, 0x1) == 'Q_' + 'T' * 24 + '_00000001_1')
check('clear names match the plugin lines', [C.TOPICS[1][1], C.TOPICS[2][1]] == P.clear_file_names(), P.clear_file_names())
check('clear topics answer as 3 and 4', (C.TOPICS[1][2], C.TOPICS[2][2]) == (3, 4))
check('plugin name agrees', C.PLUGIN == P.PLUGIN == 'Mantella - Direct AI Connect.esp')
check('voice folder agrees', C.MANTELLA_VOICE_FOLDER == P.VOICE_FOLDER == 'MantellaVoice00')

# ---------- the setting ----------
check('JsonUtil int section: 0 off, 1 on', C.parse_setting({'int': {'clear_voices': 0}}) is False and C.parse_setting({'int': {'clear_voices': 1}}) is True)
check('missing key: on', C.parse_setting({'int': {'other': 0}}) is True and C.parse_setting({}) is True)
check('flat file, any case, true/false', C.parse_setting({'Clear_Voices': False}) is False and C.parse_setting({'clear_voices': True}) is True)
check('not a number or not a dict: on', C.parse_setting({'int': {'clear_voices': '0'}}) is True and C.parse_setting([0]) is True and C.parse_setting(None) is True)

with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, 'voices.json')
    check('missing file: on', C.setting_on(path) is True)
    Path(path).write_text(json.dumps({'int': {'clear_voices': 0}}), encoding='utf-8')
    check('file says 0: off', C.setting_on(path) is False)
    Path(path).write_text(json.dumps({'int': {'clear_voices': 1}}), encoding='utf-8')
    os.utime(path, ns=(10**18, 10**18))
    check('file changed on disk: read again', C.setting_on(path) is True)
    Path(path).write_bytes(b'{broken')
    os.utime(path, ns=(2 * 10**18, 2 * 10**18))
    check('broken file: on', C.setting_on(path) is True)
    Path(path).write_bytes(b'\xef\xbb\xbf{"int": {"clear_voices": 0}}')
    os.utime(path, ns=(3 * 10**18, 3 * 10**18))
    check('UTF-8 with BOM read', C.setting_on(path) is False)
    check('wanted needs the game flag', C.wanted({}, os.path.join(tmp, 'none.json')) is False
          and C.wanted({C.KEY_CLEAR_TOPICS: True}, os.path.join(tmp, 'none.json')) is True)
    check('wanted takes only a real true (not 1 or "true")', C.wanted({C.KEY_CLEAR_TOPICS: 1}, os.path.join(tmp, 'none.json')) is False
          and C.wanted({C.KEY_CLEAR_TOPICS: 'true'}, os.path.join(tmp, 'none.json')) is False)
    check('wanted is off when the setting is off', C.wanted({C.KEY_CLEAR_TOPICS: True}, path) is False)


# ---------- the copy after the stock write ----------
def snapshot(folder):
    """{relative path: bytes} of every file under folder."""
    out = {}
    for dirpath, _, files in os.walk(folder):
        for f in files:
            full = os.path.join(dirpath, f)
            out[os.path.relpath(full, folder)] = Path(full).read_bytes()
    return out


def scene(tmp, character_folder=False, lip=True):
    """A mod folder after the stock code saved one line for topic 1 and 2, and the request/config/sentence for it."""
    mod_base = os.path.join(tmp, 'mod')
    mod_path = mod_base + '/Sound/Voice/Mantella.esp'  # as ConfigLoader builds it
    sub = 'MaleNord' if character_folder else 'MantellaVoice00'
    stock = os.path.join(mod_path, sub)
    os.makedirs(stock)
    for topic, name in STOCK.items():
        Path(stock, name + '.wav').write_bytes(b'RIFF-wav-%d' % topic)
        if lip:
            Path(stock, name + '.lip').write_bytes(b'LIP-%d' % topic)
    voice = os.path.join(tmp, 'tts_out.wav')
    Path(voice).write_bytes(b'RIFF')
    config = NS(mod_path=mod_path, mod_path_base=mod_base, save_audio_data_to_character_folder=character_folder)
    sentence = NS(voice_file=voice, speaker=NS(in_game_voice_model='MaleNord'))
    clear = os.path.join(mod_base, 'Sound', 'Voice', C.PLUGIN, sub)
    return config, sentence, stock, clear, mod_base


with tempfile.TemporaryDirectory() as tmp:
    off_file = os.path.join(tmp, 'off.json')
    Path(off_file).write_text(json.dumps({'int': {'clear_voices': 0}}), encoding='utf-8')
    missing = os.path.join(tmp, 'missing.json')

    config, sentence, stock, clear, base = scene(os.path.join(tmp, 'a'))
    before = snapshot(base)
    check('no game flag: stock topic', C.after_stock_write({}, config, sentence, 1, missing) == 1)
    check('setting off: stock topic', C.after_stock_write({C.KEY_CLEAR_TOPICS: True}, config, sentence, 2, off_file) == 2)
    check('off: no file written, changed or removed (byte-identical to stock)', snapshot(base) == before)
    check('off: no clear folder made', not os.path.exists(os.path.join(base, 'Sound', 'Voice', C.PLUGIN)))

    on = {C.KEY_CLEAR_TOPICS: True}
    check('on, topic 1: answers 3', C.after_stock_write(on, config, sentence, 1, missing) == 3)
    check('on, topic 2: answers 4', C.after_stock_write(on, config, sentence, 2, missing) == 4)
    check('clear .wav and .lip are copies of the stock ones',
          all(filecmp.cmp(os.path.join(stock, STOCK[t] + ext), os.path.join(clear, C.TOPICS[t][1] + ext), shallow=False)
              for t in (1, 2) for ext in ('.wav', '.lip')))
    check('stock files left as they were', {k: v for k, v in snapshot(base).items() if k.startswith('Sound' + os.sep + 'Voice' + os.sep + 'Mantella.esp')} == before)
    check('unknown topic id: unchanged', C.after_stock_write(on, config, sentence, 7, missing) == 7)

    os.remove(os.path.join(stock, STOCK[1] + '.lip'))
    C.after_stock_write(on, config, sentence, 1, missing)
    check('no stock .lip this time: the old clear .lip is removed', not os.path.exists(os.path.join(clear, C.TOPICS[1][1] + '.lip')))

    gone = NS(voice_file=os.path.join(tmp, 'nothing.wav'), speaker=sentence.speaker)
    check('the stock code saved nothing (no voice file): stock topic', C.after_stock_write(on, config, gone, 1, missing) == 1)

    config, sentence, stock, clear, base = scene(os.path.join(tmp, 'b'), character_folder=True)
    check('character folders: answers clear', C.after_stock_write(on, config, sentence, 1, missing) == 3)
    check('character folders: copied into the same voice type folder', os.path.isfile(os.path.join(clear, C.TOPICS[1][1] + '.wav')), clear)

    config, sentence, stock, clear, base = scene(os.path.join(tmp, 'c'))
    os.remove(os.path.join(stock, STOCK[2] + '.wav'))
    check('no stock .wav to copy: stock topic', C.after_stock_write(on, config, sentence, 2, missing) == 2)

    config, sentence, stock, clear, base = scene(os.path.join(tmp, 'd'))
    os.makedirs(os.path.dirname(clear))
    Path(clear).write_bytes(b'a file where the folder should be')
    check('copy fails: stock topic, no error', C.after_stock_write(on, config, sentence, 1, missing) == 1)

# ---------- game_manager calls it after both stock writes ----------
gm = (BACKEND / 'src/game_manager.py').read_text(encoding='utf-8')
check('game_manager imports the module', 'from src import clear_voices' in gm)
calls = re.findall(r'prepare_sentence_for_game\((\w+), .*?\n\s+reply_topic = clear_voices\.after_stock_write\(input_json, self\.__config, (\w+), topicInfoID\)', gm)
check('both stock writes are followed by the clear copy of the same sentence', len(calls) == 2 and all(a == b for a, b in calls), calls)
check('the replies name the topic it returned', gm.count('self.sentence_to_json(sentence_to_play, reply_topic)') == 1
      and gm.count('self.sentence_to_json(player_spoken_sentence, reply_topic)') == 1)
check('no other stock behaviour changed: prepare_sentence_for_game still gets the topic the game sent',
      gm.count('topicInfoID, self.__first_line)') == 2)
tree = ast.parse((ROOT / 'setup_backend.py').read_text(encoding='utf-8'))
new_modules = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'NEW_MODULES')
check('the module is built into Mantella.exe', new_modules.get('src.clear_voices') == 'src/clear_voices.py')

# ---------- the game script ----------
PSC = (ROOT / 'Scripts/Source/MantellaConversation.psc').read_text(encoding='utf-8')


def func(head):
    i = PSC.lower().index(head.lower())
    end = re.compile(r'^\s*endfunction', re.I | re.M).search(PSC, i)
    return PSC[i:end.end()]


topic_fn = func('Topic Function GetTopicToUse(')
check('clear lines only for 3 and 4, and only when looked up',
      re.search(r'If \(transmittedID == 4 && _clearTopic2\)\s+return _clearTopic2\s+ElseIf \(transmittedID == 3 && _clearTopic1\)\s+return _clearTopic1', topic_fn) is not None)
check('otherwise the stock lines (3 falls back to 1, 4 to 2)',
      re.search(r'ElseIf \(transmittedID == 2 \|\| transmittedID == 4\)\s+return MantellaDialogueLine2\s+Else\s+return MantellaDialogueLine1', topic_fn) is not None)


def model(transmitted, loaded):
    """GetTopicToUse as a table: which line plays."""
    if transmitted == 4 and loaded:
        return 'clear2'
    if transmitted == 3 and loaded:
        return 'clear1'
    return 'stock2' if transmitted in (2, 4) else 'stock1'


check('model: stock ids always stock, clear ids fall back without the plugin',
      [model(t, True) for t in (1, 2, 3, 4)] == ['stock1', 'stock2', 'clear1', 'clear2']
      and [model(t, False) for t in (1, 2, 3, 4)] == ['stock1', 'stock2', 'stock1', 'stock2'])
lookup = func('Function LoadClearTopics(')
check('lookup clears first, then asks only when the plugin is loaded',
      re.search(r'_clearTopic1 = None\s+_clearTopic2 = None\s+If Game\.IsPluginInstalled\(CLEAR_PLUGIN\)', lookup) is not None)
check('lookup by GetFormFromFile (None without the plugin, no new script properties)',
      'Game.GetFormFromFile(CLEAR_TOPIC1_ID, CLEAR_PLUGIN) as Topic' in lookup and 'Game.GetFormFromFile(CLEAR_TOPIC2_ID, CLEAR_PLUGIN) as Topic' in lookup)
check('no new Topic properties on Mantella\'s quest', len(re.findall(r'^Topic property', PSC, re.I | re.M)) == 2)
ids = dict(re.findall(r'^int (CLEAR_TOPIC\d_ID) = (0x[0-9A-Fa-f]+)', PSC, re.M))
check('FormIDs are the plugin\'s topics', {k: int(v, 16) for k, v in ids.items()} == {'CLEAR_TOPIC1_ID': P.CLEAR_TOPICS[0]['topic'], 'CLEAR_TOPIC2_ID': P.CLEAR_TOPICS[1]['topic']}, ids)
check('plugin and key names agree with the backend', f'string CLEAR_PLUGIN = "{C.PLUGIN}"' in PSC and f'string KEY_CLEAR_TOPICS = "{C.KEY_CLEAR_TOPICS}"' in PSC)
check('looked up at each conversation start', re.search(r'function StartConversation\(Actor\[\] actorsToStartConversationWith\)\s+LoadClearTopics\(\)', PSC) is not None)
flag = func('Function AddClearTopicsFlag(')
check('the flag is sent only when both clear lines are loaded',
      re.search(r'If ClearTopicsLoaded\(\)\s+SKSE_HTTP\.setBool\(handle, KEY_CLEAR_TOPICS, true\)', flag) is not None
      and 'return _clearTopic1 != None && _clearTopic2 != None' in func('bool Function ClearTopicsLoaded('))
check('continue and player input requests carry it', 'AddClearTopicsFlag(handle)' in func('function RequestContinueConversation(')
      and 'AddClearTopicsFlag(handle)' in func('function sendRequestForPlayerInput('))
speak = func('function ProcessNpcSpeak(')
check('narration keeps the stock line',
      re.search(r'if isNarration\s+topicID = StockTopicID\(topicID\)', speak) is not None
      and speak.index('StockTopicID(topicID)') < speak.index('GetTopicToUse(topicID)'))
check('StockTopicID maps 3 to 1 and 4 to 2', re.search(r'If \(transmittedID > 2\)\s+return transmittedID - 2', func('int Function StockTopicID(')) is not None)
check('the request still sends the stock topic id', 'SKSE_HTTP.setInt(handle, mConsts.KEY_CONTINUECONVERSATION_TOPICINFOFILE, nextTopicInfo)' in PSC
      and 'If (_lastTopicInfo == 0 || _lastTopicInfo == 2)' in func('int Function GetNextTopicID('))
pex = ROOT / 'Scripts/MantellaConversation.pex'
check('compiled script carries the switch', pex.is_file() and b'LoadClearTopics' in pex.read_bytes() and b'mdac_clear_topics' in pex.read_bytes())

# ---------- the plugin ----------
ESP = ROOT / 'Mantella - Direct AI Connect.esp'


def header(path):
    """(flags, [masters]) of a plugin's TES4 record."""
    data = path.read_bytes()
    size, flags = struct.unpack_from('<II', data, 4)
    body, pos, masters = data[24:24 + size], 0, []
    while pos < len(body):
        sig, length = body[pos:pos + 4], struct.unpack_from('<H', body, pos + 4)[0]
        if sig == b'MAST':
            masters.append(body[pos + 6:pos + 6 + length].rstrip(b'\0').decode('ascii'))
        pos += 6 + length
    return flags, masters


check('plugin built', ESP.is_file())
flags, masters = header(ESP)
check('light plugin (ESL flag)', flags & 0x200 != 0, hex(flags))
check('masters: Skyrim.esm, Mantella.esp', masters == ['Skyrim.esm', 'Mantella.esp'], masters)
data = ESP.read_bytes()
check('records: 1 SOPM, 2 DIAL, 2 INFO', data.count(b'SOPM') >= 1 and data.count(b'MDAC_ClearLine1') == 1 and data.count(b'MDAC_ClearLine2') == 1)
check('FormIDs in the light range 0x800-0xFFF', all(0x800 <= v <= 0xFFF for t in P.CLEAR_TOPICS for v in (t['topic'], t['line'])) and 0x800 <= P.SOUND_MODEL['id'] <= 0xFFF)
model_yaml = P.sound_model_yaml()
check('sound model: fixed speakers that fade with distance', 'Type: DefinedSpeakerOutput' in model_yaml and '- AttenuatesWithDistance' in model_yaml)
check('sound model: a mono voice equally loud left and right', P.OUTPUT_CHANNELS['Channel0']['L'] == P.OUTPUT_CHANNELS['Channel0']['R'] > 0)
# bug report 2026-12-06: voices 3x louder than the game's; the clear model had a gentler curve (100, 80, 60, 35, 0)
check('sound model: same range and loudness as vanilla SOMDialogue3DDefault', P.ATTENUATION['MaxDistance'] == 3000
      and P.ATTENUATION['MinDistance'] == 70 and tuple(P.ATTENUATION['Curve']) == (100, 50, 20, 5, 0))
for topic in P.CLEAR_TOPICS:
    line = P.line_yaml(topic)
    check(f"{topic['editorid']}: Mantella's quest, no conditions, override set",
          f'Quest: {P.MANTELLA_QUEST}' in P.topic_yaml(topic) and 'Conditions' not in line
          and line.rstrip().endswith(f"AudioOutputOverride: {P.form_key(P.SOUND_MODEL['id'])}"))
esp_dir = ROOT / 'Source/esp'
check('the YAML source matches the generator', all(
    (esp_dir / rel).read_text(encoding='utf-8') == text for rel, text in [
        (f"SoundOutputModels/{P.SOUND_MODEL['editorid']} - {P.SOUND_MODEL['id']:06X}_{P.PLUGIN}.yaml", model_yaml)]
    + [(f"DialogTopics/{t['editorid']} - {t['topic']:06X}_{P.PLUGIN}/Responses/{t['line']:06X}_{P.PLUGIN}.yaml", P.line_yaml(t)) for t in P.CLEAR_TOPICS]))
voices = ROOT / 'Sound/Voice' / P.PLUGIN / P.VOICE_FOLDER
check('the clear voice folder ships with a file for each line', all((voices / (n + '.wav')).is_file() for n in P.clear_file_names()))

print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
