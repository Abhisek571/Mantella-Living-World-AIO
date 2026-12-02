"""Offline checks for the follower facts (MLWF_Facts.psc and its hooks in MLWF_Main.psc), no game needed:
  - every fact is a fact_mlwf_* string in the Integration Hub's "day|expires_day|priority|text" form, and the Hub's own
    reader (lw_state.game_facts) takes it, dates it and drops it once expired;
  - the file is written only when a value changed, saved once, and never for generic (non-unique) NPCs;
  - the five switches (orders, party, history, waited, habits) each turn their facts off;
  - NFF's ranks are read with the same numbers the orders set (role, follow range, combat style list);
  - orders stamp the exact day (wait, leave, follow, join); NFF's own menu is seen at talk start (a lower bound);
  - a wait or a dismissal is told once, only after a day or more; a dead member is not "sent away".
usage: py -3 test/check_facts.py
"""
import importlib.util
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODING = os.path.dirname(ROOT)
SCRIPTS = os.path.join(ROOT, 'Source', 'Scripts')
with open(os.path.join(SCRIPTS, 'MLWF_Facts.psc'), encoding='utf-8') as f:
    FACTS = f.read()
with open(os.path.join(SCRIPTS, 'MLWF_Main.psc'), encoding='utf-8') as f:
    MAIN = f.read()
fails = 0


def check(name, ok, detail=''):
    global fails
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else f': {detail}'))
    fails += not ok


def function(src, name):
    m = re.search(r'^(?:\S+ )?Function ' + name + r'\(.*?^EndFunction', src, re.M | re.S)
    return m.group(0) if m else ''


def event(src, name):
    m = re.search(r'^Event ' + name + r'\(.*?^EndEvent', src, re.M | re.S)
    return m.group(0) if m else ''


def string_array(body):
    """The values of a Papyrus string array filled as x[0] = "..", in index order."""
    return [v for _, v in sorted((int(i), v) for i, v in re.findall(r'\w+\[(\d+)\] = "([^"]*)"', body))]


# --- the Hub contract ------------------------------------------------------------------------------------------------
write = function(FACTS, 'Write')
keys = re.findall(r'"(fact_mlwf_\w+)"', write)
check('Write: eight facts, all fact_mlwf_*', sorted(keys) == sorted(['fact_mlwf_orders', 'fact_mlwf_loyalty', 'fact_mlwf_party', 'fact_mlwf_together', 'fact_mlwf_habits',
                                                                   'fact_mlwf_waited', 'fact_mlwf_back', 'fact_mlwf_grown']), keys)
check('TestFacts lists every fact Write writes', all(f'"{k}"' in function(MAIN, 'TestFacts') for k in keys))
put = function(FACTS, 'Put')
check('Put: "day|expires|priority|text"', 'value = aiDay + "|" + aiExpires + "|" + aiPriority + "|" + asText' in put, put)
check('Put: compares before writing, removes on empty text', 'If value == JsonUtil.GetStringValue(asPath, asKey)' in put
      and 'JsonUtil.UnsetStringValue(asPath, asKey)' in put, put)

spec = importlib.util.spec_from_file_location('lw_state', os.path.join(CODING, 'Integration Hub', 'server', 'living_world', 'lw_state.py'))
lw_state = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lw_state)
npc = {'fact_mlwf_together': '-1|-1|2|You have traveled in Hero\'s party for 40 days.',
       'fact_mlwf_waited': '10|12|1|You waited at Riverwood for 12 days until Hero came back for you.',
       'fact_mlwf_grown': '3|6|1|Since you first joined Hero\'s party (30 days ago) you have grown: level 10 to 16.'}
rows = lw_state.game_facts(npc, 11)
check('Hub reads the facts (undated, dated, priority first)', [r['text'][:20] for r in rows] == ['You have traveled in', 'You waited at Riverw'] and rows[1]['day'] == 10,
      rows)
check('Hub drops a recent fact after its expiry day', all('waited' not in r['text'] for r in lw_state.game_facts(npc, 13)))
check('Hub keeps Followers facts when no installed list is given', len(lw_state.game_facts(npc, 4)) == 3)

# --- writing the file --------------------------------------------------------------------------------------------------
check('Write: generic NPCs (non-unique base) get no facts', 'If !base || !base.IsUnique()' in write and write.index('IsUnique') < write.index('Put('), write)
check('Write: saved once, only when something changed', write.count('JsonUtil.Save(asPath)') == 1 and 'If changed\n\t\tJsonUtil.Save(asPath)' in write, write)
check('Write: every Put feeds "changed"', all('changed' in line for line in write.splitlines() if 'Put(' in line or 'PutRecent(' in line or 'PutInt(' in line))
check('Write: orders and party only while in the party', re.search(r'If abInParty\n(.*?)\n\tEndIf', write, re.S) and 'OrdersText(' in re.search(r'If abInParty\n(.*?)\n\tEndIf', write, re.S).group(1)
      and 'PartyText(' in re.search(r'If abInParty\n(.*?)\n\tEndIf', write, re.S).group(1))
recent = {m[0]: (m[1], m[2]) for m in re.findall(r'PutRecent\(asPath, "(\w+)", akActor, "\w+", (\d), "(\w+)"', write)}
check('recent facts: wait and dismissal 2 days, growth 3 days', recent == {'fact_mlwf_waited': ('2', 'waited'), 'fact_mlwf_back': ('2', 'waited'), 'fact_mlwf_grown': ('3', 'history')}, recent)
pr = function(FACTS, 'PutRecent')
check('PutRecent: expires = day + keep days, then forgotten on the actor', 'day + aiKeepDays' in pr and 'StorageUtil.UnsetStringValue(akActor, asPrefix + "Text")' in pr, pr)
check('nff_days: a number for other modules, under the nff prefix the Hub drops with Followers', 'PutInt(asPath, "nff_days"' in write)

# --- switches ------------------------------------------------------------------------------------------------------
for switch in ('orders', 'party', 'history', 'waited', 'habits'):
    check(f'switch "{switch}" is read', f'IsOn("{switch}")' in FACTS or f'"{switch}", today)' in write, switch)
    check(f'switch "{switch}" is documented in the script header', switch in FACTS.split('}')[0])
check('switches default on', 'JsonUtil.GetIntValue(SettingsFile(), asSwitch, 1) != 0' in function(FACTS, 'IsOn'))
check('settings file in the Living World folder', '"MantellaLivingWorld/followers_settings.json"' in function(FACTS, 'SettingsFile'))

# --- NFF numbers match the orders ------------------------------------------------------------------------------------
NFF_STYLES = ['Mercenary', 'Defender', 'Berserker', 'Archer', 'Ranger', 'Spellsword', 'Wizard', 'Magician', 'Priest', 'Balanced',
              'Arcane Archer', 'War Priest']  # NFF's MCM, $FF_CStyle1..12 (rank + 1)
styles = string_array(function(FACTS, 'StyleName'))
check('StyleName: NFF\'s combat style list in rank order', styles == NFF_STYLES, styles)
cs = function(MAIN, 'CombatStyle')
for word, rank in (('melee', 0), ('ranged', 3), ('magic', 6)):
    check(f'CombatStyle {word} sets rank {rank} = {NFF_STYLES[rank]}', f'asStyle == "{word}"\n\t\tstyle = {rank}' in cs)
role_fn, roles = function(MAIN, 'Role'), function(FACTS, 'RoleName')
check('RoleName: 1 healer, 2 tank, as Role() sets them', 'roles[1] = "healer"' in roles and 'roles[2] = "tank"' in roles
      and 'asRole == "healer"\n\t\trole = 1' in role_fn and 'asRole == "tank"\n\t\trole = 2' in role_fn)
dist, ranges = function(MAIN, 'FollowDistance'), function(FACTS, 'RangeOrder')
check('RangeOrder: 1 close, 2 far, as FollowDistance sets them', 'ranges[1] = "keep close"' in ranges and 'ranges[2] = "keep far back"' in ranges
      and 'asDistance == "near"\n\t\trange = 1' in dist and 'asDistance == "far"\n\t\trange = 2' in dist)
orders = function(FACTS, 'OrdersText')
check('OrdersText: passive = assistance 0 (what Behave sets)', 'GetActorValue("Assistance") == 0.0' in orders and 'assistance = 0' in function(MAIN, 'Behave'))
check('OrdersText: NFF defaults are not orders', '!akActor.IsInFaction(vars.nwsFF_DefaultCombat)' in orders and '!akActor.IsInFaction(vars.nwsFF_DefaultFollow)' in orders)
check('OrdersText: torch off = NFF holds the taken torches', 'slot.torchCount > 0' in orders)
with open(os.path.join(ROOT, 'build', 'stubs', 'followeraliasscript.psc'), encoding='utf-8') as f:
    check('NFF stub: followeraliasscript.torchCount', 'Int Property torchCount Auto' in f.read())
check('OrdersText: "" when nothing differs', 'If orders == ""\n\t\tReturn ""' in orders)
skills, shown = string_array(function(FACTS, 'SkillValues')), string_array(function(FACTS, 'SkillName'))
check('skills: 18 actor values, 18 names, none twice', len(skills) == 18 == len(shown) and len(set(skills)) == 18 and len(set(shown)) == 18)
check('skills: Marksman is shown as Archery', shown[skills.index('Marksman')] == 'Archery')

# --- stamps: orders exact, NFF's menu a lower bound ------------------------------------------------------------------
after = function(MAIN, 'AfterOrder')
check('AfterOrder: leave stamps the exact day', 'aiOrder == ORDER_LEAVE\n\t\tMLWF_Facts.Left(akActor, true)' in after)
check('AfterOrder: wait stamps the exact day', 'aiOrder == ORDER_WAIT\n\t\tMLWF_Facts.Waits(akActor, true)' in after)
check('AfterOrder: join, follow, stay behind end a wait (pickup) and start a stay',
      all(f'aiOrder == {o}' in after for o in ('ORDER_JOIN', 'ORDER_FOLLOW', 'ORDER_BEHIND')) and 'MLWF_Facts.Joined(akActor)' in after and 'MLWF_Facts.PickedUp(akActor)' in after)
check('AfterOrder: attacks and clothes write nothing', 'If aiOrder == ORDER_ATTACK || aiOrder == ORDER_WEAR\n\t\tReturn' in after)
order = function(MAIN, 'Order')
check('Order: membership taken before the order (a leave empties the slot)', order.index('bool wasMember = InParty(nff, akActor)') < order.index('OrderGiven('))
check('Order: facts only for a member, or a join that worked', 'If wasMember || (aiOrder == ORDER_JOIN && InParty(nff, akActor))' in order)
check('stay behind for a group: a waiting member is picked up', 'MLWF_Facts.PickedUp(source)' in event(MAIN, 'OnBehindAdvanced'))
track = function(FACTS, 'Track')
check('Track: a wait first seen is a lower bound (not exact)', 'Waits(akActor, false)' in track and 'PickedUp(akActor)' in track)
check('Waits: an exact stamp replaces a first-seen one, a first-seen one never replaces a stamp',
      'If abExact || StorageUtil.GetIntValue(akActor, "MLWF_WaitDay", -1) < 0' in function(FACTS, 'Waits'))
check('Span: "at least" for a first-seen stamp', 'Return "at least " + Days(aiDays)' in function(FACTS, 'Span'))
leavers = function(FACTS, 'NoticeLeavers')
check('NoticeLeavers: a dead member is not sent away', 'known.IsDead()' in leavers and leavers.find('known.IsDead()') < leavers.find('Left(known, false)') and 'EndStay(known)' in leavers)
check('NoticeLeavers: a member still in the party is left alone', 'akMembers.Find(known) >= 0' in leavers)
for fn in ('PickedUp', 'Joined'):
    body = function(FACTS, fn)
    check(f'{fn}: told only after a day or more, and only with "waited" on', re.search(r'If \w+ >= 1 && IsOn\("waited"\)', body), body)
check('TakeNote: a note is told once (forgotten when taken)', 'StorageUtil.UnsetStringValue(akActor, "MLWF_Note")' in function(FACTS, 'TakeNote'))
check('days are game days, never the real clock', 'Utility.GetCurrentGameTime() as int' in function(FACTS, 'Today') and 'GetCurrentRealTime' not in FACTS)
check('every StorageUtil key of this script starts with MLWF_', all(k.startswith('MLWF_') for k in re.findall(r'StorageUtil\.\w+\((?:akActor|akMember|None|known), "(\w+)', FACTS)))

# --- growth --------------------------------------------------------------------------------------------------------
grow = function(FACTS, 'CheckGrowth')
check('growth: a step is level +5 or a skill +10 since last told', '"MLWF_GrowLevelSeen") >= 5' in grow and 'IntListGet(akActor, "MLWF_GrowSeen", i) >= 10' in grow)
check('growth: told gains are since joining', 'now - from >= 10' in grow and 'level - levelFrom >= 5' in grow)
check('growth: the last told values move up after a step (no repeat)', 'IntListSet(akActor, "MLWF_GrowSeen"' in grow and 'SetIntValue(akActor, "MLWF_GrowLevelSeen", level)' in grow)
check('growth: a fact, no event line', 'Remember(akActor, "MLWF_Grown", "",' in grow)
check('growth snapshot at the first join only', 'SnapshotGrowth(akActor)' in re.search(r'If StorageUtil.GetIntValue\(akActor, "MLWF_FirstJoin", -1\) < 0\n(.*?)EndIf', function(FACTS, 'Joined'), re.S).group(1))

# --- habits --------------------------------------------------------------------------------------------------------
tables = [string_array(function(FACTS, f)) for f in ('HabitStats', 'HabitVerbs', 'HabitNouns')]
steps = re.findall(r'steps\[\d+\] = (\d+)', function(FACTS, 'HabitSteps'))
check('habits: counters, words and steps line up', len(set(map(len, tables))) == 1 and len(steps) == len(tables[0]) == 6, [len(t) for t in tables] + [len(steps)])
check('habits: vanilla counter names', tables[0] == ['Locks Picked', 'Pockets Picked', 'Items Stolen', 'Books Read', 'Potions Mixed', 'Sneak Attacks'], tables[0])
count_fn = function(FACTS, 'CountHabits')
check('habits: counted only when following at both looks', 'following && StorageUtil.GetIntValue(akActor, "MLWF_HabitFollowing") == 1' in count_fn)
check('habits: the counters are read once per look', MAIN.count('MLWF_Facts.ReadStats()') == 1)
check('habits: time away from the party is not counted', 'StorageUtil.SetIntValue(akActor, "MLWF_HabitFollowing", 0)' in function(FACTS, 'EndStay'))
habit_text = function(FACTS, 'HabitText')
check('habits: 7 days together first, renewed every 3 days', 'DaysTogether(akActor, aiToday) < 7' in habit_text and 'aiToday - day < 3' in habit_text)
check('habits: only while in the party', 'habits = HabitText(' in re.search(r'If abInParty\n(.*?)\n\tEndIf', write, re.S).group(1))
# --- members already there before the first look ------------------------------------------------------------------
joined = function(FACTS, 'Joined')
check('Joined: a join is known only after the first look at the party', 'int known = StorageUtil.GetIntValue(None, "MLWF_Looked")' in joined
      and '"MLWF_JoinKnown", known' in joined and '"MLWF_FirstKnown", known' in joined)
check('LookAtParty: the first look is marked at its end', function(MAIN, 'LookAtParty').rstrip().endswith('StorageUtil.SetIntValue(None, "MLWF_Looked", 1)\nEndFunction'))
together = function(FACTS, 'TogetherText')
check('TogetherText: "at least" and no "joined today" for an unknown first join', 'Span(total, known)' in together and 'If abInParty && known' in together)
check('MemberText: no join day for an unknown join', '"MLWF_JoinKnown") == 1' in function(FACTS, 'MemberText'))
check('growth: "since you first joined" only for a known first join', '"MLWF_FirstKnown") == 1' in grow)
# --- when it runs --------------------------------------------------------------------------------------------------
check('talk start: the party is looked at once', 'LookAtParty()' in event(MAIN, 'OnConversationStarted'))
look = function(MAIN, 'LookAtParty')
check('LookAtParty: leavers first, then every living member tracked and written', look.index('NoticeLeavers') < look.index('MLWF_Facts.Track(')
      and '!members[i].IsDead()' in look)
check('LookAtParty: party-wide orders read once', look.count('MLWF_Facts.PartyOrders(') == 1)
check('LookAtParty: a note is told only to a talk the follower is in', 'If InTalk(talk, members[i])\n\t\t\t\tTellNote(members[i])' in look)
added = event(MAIN, 'OnNpcAdded')
check('NPC joins a talk: a party member is tracked and their facts written', 'If nff && !npc.IsDead() && InParty(nff, npc)' in added and 'FactsFor(nff, npc)' in added)
part = function(FACTS, 'PartyText')
check('PartyText: three others at most, newest first, then "and N more"', 'new Actor[3]' in part and '"and " + (others - picked) + " more"' in part)
check('MemberText: the join day goes after three weeks', 'aiToday - joinDay <= 21' in function(FACTS, 'MemberText'))

print(f'{fails} failed')
raise SystemExit(1 if fails else 0)
