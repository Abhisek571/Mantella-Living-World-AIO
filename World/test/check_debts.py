"""Offline checks for typed debts and contracts: the scripts themselves run on a made-up game (papyrus_sim.py), with a small stand-in for
the loan mod. No game needed.
usage: py -3 test/check_debts.py"""
import os
import random
import re
import sys
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import checklib  # noqa: E402
import papyrus_sim  # noqa: E402
from checklib import check  # noqa: E402

SCRIPTS = os.path.join(ROOT, 'Source', 'Scripts')
NAMES = ('MLWW_Debts', 'MLWW_DebtText', 'MLWW_Loans', 'MLWW_LoanMod', 'MLWW_Purse', 'MLWW_Settle', 'MLWW_Contracts', 'MLWW_Ledger')
WORLD, LOAN_MOD = 'Mantella Living World - World.esp', 'Septims on Credit.esp'
REQUESTS, RESULTS = 'MantellaLivingWorld/deals.json', 'MantellaLivingWorld/deal_results.json'


class LoanMod:
    """Septims on Credit as far as World calls it. A function its version lacks is an error, as in the game."""

    def __init__(self, version):
        self.version, self.owed, self.terms, self.visits, self.accepts = version, {}, {}, [], True
        self.interest_due = {}  # added by the next payment

    def need(self, version):
        if self.version < version:
            raise AssertionError('the loan mod has no such function')

    def Owed(self, npc): return self.owed.get(npc, 0)
    def Text(self, npc, player): return f'{player} borrowed {self.owed[npc]} gold from them'

    def Make(self, npc, amount, rate, days, give=True):
        self.owed[npc], self.terms[npc] = amount + amount * rate // 100, (rate, days, 0)
        return True

    def Lend(self, npc, amount, rate, days, every, give=True):
        self.need(120)
        self.Make(npc, amount, rate, days)
        self.terms[npc] = (rate, days, every)
        return True

    def Pay(self, npc, amount, take=True):
        owed = self.owed[npc] + self.interest_due.pop(npc, 0)
        self.owed[npc] = owed - min(amount, owed)
        return min(amount, owed)

    def InterestDays(self):
        self.need(120)
        return 7

    def Version(self):
        self.need(131)
        return self.version

    def GiveNotebook(self, again): self.need(131)

    def VisitFor(self, debtor, creditor, owed):
        self.need(131)
        self.visits.append((debtor, creditor, owed))
        return self.accepts


def new_game(loan_mod=0, **switches):
    """A game with Lydia (travels with the player), Bellator and Nazeem; loan_mod: the installed version, 0 for none."""
    synced = []
    loans = LoanMod(loan_mod)
    util = papyrus_sim.Namespace(
        SettingOn=lambda key: switches.get(key, True), PlayerName=lambda: 'Kai', Today=lambda: int(game.day),
        Quote=lambda text: '"' + text.replace('"', '\\"') + '"', Log=lambda text: None, Hud=lambda text: game.notes.append(text))
    facts = papyrus_sim.Namespace(Sync=synced.append, Times=lambda n: {1: 'once', 2: 'twice'}.get(n, f'{n} times'))
    people = papyrus_sim.Namespace(Find=lambda name, ref, talk: game.people.get(name))
    game = papyrus_sim.Game(SCRIPTS, NAMES, MLWW_Util=util, MLWW_Facts=facts, MLWW_People=people, SOC_Loans=loans)
    game.people = {n: game.person(n, **v) for n, v in
                   {'Lydia': {'teammate': True}, 'Bellator': {'gold': 50}, 'Nazeem': {'gold': 300}, 'Mila': {'child': True}}.items()}
    game.loans, game.synced, game.letters = loans, synced, []

    def move(giver, taker, gold):
        if giver.gold < gold or gold <= 0:
            return False
        giver.gold, taker.gold = giver.gold - gold, taker.gold + gold
        return True
    game.forms[0x000808, WORLD] = papyrus_sim.Namespace(MoveGold=move)
    game.forms[0x000809, WORLD] = game.MLWW_Ledger
    game.forms[0x039F82, 'Skyrim.esm'] = papyrus_sim.Namespace(addItemToContainer=game.letters.append)
    for form, version in ((0x000824, 120), (0x00082B, 131)):
        game.forms[form, LOAN_MOD] = True if loan_mod >= version else None
    for script in NAMES:
        getattr(game, script).Game.IsPluginInstalled = lambda plugin: loan_mod > 0
    game.MLWW_Ledger.Register()
    return game


def request(game, number=1, **row):
    side = {f'{s}_{k}': v for s in ('who', 'whom') for k, v in (('ref', '00001234'), ('player', int(row.get(s) == 'Kai')))}
    base = {'id': f'd{number}', 'kind': 'owe', 'why': '', 'amount': 100, 'days': 7, 'pay_first': 0, 'target': '', 'player': 'Kai', 'day': game.day}
    return {**base, **side, **row}


def send(game, *rows):
    game.json.files[REQUESTS] = {'stamp': str(len(game.boxes)) + ','.join(r['id'] for r in rows),
                                 'requests': [{f'deal_{key}': value for key, value in r.items()} for r in rows]}
    game.MLWW_Ledger.HandleRequests()


def result(game):
    rows = game.json.files.get(RESULTS, {}).get('results', [])
    return rows[-1]['result'] if rows else None


def pass_days(game, days, may_ask=True):
    for _ in range(days):
        game.day += 1
        game.MLWW_Ledger.Hourly(may_ask)


def rows(game):
    debts = game.MLWW_Debts
    return [(debts.Text(r, 'kind'), debts.Text(r, 'state'), debts.Left(r)) for r in (debts.At(i) for i in range(debts.Count()))]


def debt(game, gold=1000, days=7, **row):
    game.answers.append('Make it real')
    send(game, request(game, who='Lydia', whom='Bellator', amount=gold, days=days, why='the horse', **row))
    return game.people['Lydia'], game.people['Bellator']


# --- requests ---------------------------------------------------------------------------------------------------------
game = new_game()
lydia, bellator = debt(game)
check('a debt between NPCs is asked in plain words', game.boxes[0][0] == 'Lydia owes Bellator 1,000 gold for the horse, due in 7 days.', game.boxes)
check('yes: a row, result real, both know it', rows(game) == [('owe', '', 1000)] and result(game) == 'real' and {lydia, bellator} <= set(game.synced))
text = game.MLWW_DebtText.Debts(bellator)
check('both people read the same line', text == game.MLWW_DebtText.Debts(lydia) == 'Lydia owes Bellator 1,000 gold for the horse, due in 7 days', text)
send(game, request(game, who='Lydia', whom='Bellator'))
check('a handled id is never asked again', len(game.boxes) == 1)

game = new_game()
game.answers.append('Only as a story')
send(game, request(game, who='Lydia', whom='Bellator'))
check('only as a story: nothing is made', rows(game) == [] and result(game) == 'story')

game = new_game(debts_real=False)
send(game, request(game, who='Lydia', whom='Bellator'))
check('switch off: a story, without a box', result(game) == 'story' and not game.boxes)

for name, row, want in (('a child owes nothing', {'who': 'Mila', 'whom': 'Bellator'}, 'not_possible'),
                        ('a child is owed nothing', {'who': 'Lydia', 'whom': 'Mila'}, 'not_possible'),
                        ('an unknown debtor', {'who': 'Nobody', 'whom': 'Bellator'}, 'not_possible'),
                        ('the player cannot owe a mere name', {'who': 'Kai', 'whom': 'Nobody'}, 'not_possible'),
                        ('another character', {'who': 'Lydia', 'whom': 'Bellator', 'player': 'Inga'}, None),
                        ('agreed days ago', {'who': 'Lydia', 'whom': 'Bellator', 'day': 90.0}, None),
                        ('agreed in a later save', {'who': 'Lydia', 'whom': 'Bellator', 'day': 110.0}, None)):
    game = new_game()
    send(game, request(game, **row))
    check(f'request: {name}', result(game) == want and not game.boxes and rows(game) == [], (result(game), game.boxes))

# typed in a talk: only a save that had that talk asks (an older save of the same day was loaded, the file still has the row)
game = new_game()
game.storage.SetStringValue(None, 'MLW_TalkLast', '4-earlier')
send(game, request(game, who='Lydia', whom='Bellator', talk='5-later'))
check('request: typed in a talk this save never had', result(game) is None and not game.boxes and rows(game) == [], game.boxes)
game.answers += ['Make it real'] * 3
game.storage.SetStringValue(None, 'MLW_TalkId', '6-now')
game.MLWW_Ledger.HandleRequests()
game.storage.SetStringValue(None, 'MLW_TalkId', '7-next')
send(game, *(request(game, n, who='Lydia', whom='Bellator', talk=talk) for n, talk in enumerate(('4-earlier', '6-now', '7-next'), 11)))
check('request: typed in the last, a former or the running talk of this save', len(rows(game)) == 3, rows(game))

game = new_game()
game.player.IsInCombat = lambda: True
send(game, request(game, who='Lydia', whom='Bellator'))
check('in a fight the question waits', not game.boxes and result(game) is None and game.MLWW_Ledger.waiting)
game.player.IsInCombat = lambda: False
game.answers.append('Make it real')
game.MLWW_Ledger.HandleRequests()
check('and comes afterwards', result(game) == 'real')

# --- debts with the player --------------------------------------------------------------------------------------------
game = new_game()
nazeem = game.people['Nazeem']
game.answers += ['Make it real', 'Make it real']
send(game, request(game, who='Kai', whom='Nazeem', amount=500, why='the house'), request(game, 2, who='Nazeem', whom='Kai', amount=200))
owed = game.MLWW_Loans.Owed(nazeem)
check('what both owe each other is set off, no gold moves', owed == 300 and (game.player.gold, nazeem.gold) == (5000, 300), owed)
line = game.MLWW_Loans.Text(nazeem, 'Kai')
check('the fact says what for', line == 'Kai has a debt to them for the house, 300 gold unpaid, to be repaid within 7 days', line)
send(game, {'id': 'x-d1', 'kind': 'cancel', 'target': 'd1', 'player': 'Kai', 'day': game.day})
check('taken back: the debt ends without a question, what they owe stays', game.MLWW_Loans.Owed(nazeem) == -200 and result(game) == 'cancelled' and len(game.boxes) == 2)

# --- taking back one debt among others --------------------------------------------------------------------------------
def typed(game, number, gold, npc='Nazeem', **row):
    """A typed debt made real: gold the player owes, below 0 gold they owe the player."""
    who, whom = ('Kai', npc) if gold > 0 else (npc, 'Kai')
    game.answers.append('Make it real')
    send(game, request(game, number, who=who, whom=whom, amount=abs(gold), **row))


def take_back(game, number):
    send(game, {'id': f'x-d{number}', 'kind': 'cancel', 'target': f'd{number}', 'player': 'Kai', 'day': game.day})


def after(*steps, loan_mod=0):
    """(owed in all, in the loan mod, kept here) with Nazeem after steps: ('lend', gold), ('typed', number, gold), ('pay', gold) to them
    (below 0: to the player), ('paid in the loan mod', gold), ('days', n), ('back', number)."""
    game = new_game(loan_mod=loan_mod)
    npc = game.people['Nazeem']
    does = {'lend': lambda gold, rate=0: game.MLWW_Loans.Lend(npc, gold, 7, rate), 'typed': lambda n, gold: typed(game, n, gold),
            'pay': lambda gold: game.MLWW_Loans.Repay(npc, gold), 'paid in the loan mod': lambda gold: game.loans.Pay(npc, gold),
            'days': lambda n: pass_days(game, n), 'back': lambda n: take_back(game, n)}
    for name, *values in steps:
        does[name](*values)
    return game.MLWW_Loans.Owed(npc), game.loans.Owed(npc), game.MLWW_Loans.Own(npc)


for name, steps, want in (
        ('alone', [('typed', 1, 500), ('back', 1)], 0),
        ('set off against a loan: the loan is back', [('lend', 300), ('typed', 1, -500), ('back', 1)], 300),
        ('set off in full, a day later', [('lend', 500), ('typed', 1, -500), ('days', 2), ('back', 1)], 500),
        ('partly paid, then another loan: the other loan stays', [('typed', 1, 500), ('pay', 400), ('lend', 1000), ('back', 1)], 1000),
        ('on top of an older loan: payments cleared that first', [('lend', 300), ('typed', 1, 500), ('pay', 400), ('back', 1)], 0),
        ('paid off: nothing more happens', [('typed', 1, 500), ('pay', 500), ('lend', 200), ('back', 1)], 200),
        ('what they owe, partly paid', [('typed', 1, -500), ('pay', -200), ('lend', -100), ('back', 1)], -100),
        ('the first of two typed ones', [('typed', 1, 500), ('typed', 2, 200), ('pay', 100), ('back', 1)], 200),
        ('both, one after the other', [('typed', 1, 500), ('typed', 2, 200), ('back', 1), ('back', 2)], 0)):
    owed = after(*steps)[0]
    check(f'taken back: {name}', owed == want, owed)

for name, steps, want in (
        ('the real loan is untouched', [('lend', 1000, 10), ('typed', 1, 200), ('back', 1)], (1100, 1100, 0)),
        ('kept in the loan mod', [('typed', 1, 500), ('lend', 100), ('back', 1)], (100, 0, 100)),
        ('partly paid in the loan mod itself', [('typed', 1, 500), ('paid in the loan mod', 400), ('back', 1)], (0, 0, 0)),
        ('set off against what they owe', [('lend', -200), ('typed', 1, 500), ('back', 1)], (-200, 0, -200)),
        ('set off by what they borrowed later', [('typed', 1, 500), ('lend', -300), ('back', 1)], (-300, 0, -300)),
        ('what they owe, set off against the loan', [('lend', 1000), ('typed', 1, -300), ('back', 1)], (1000, 700, 300))):
    owed = after(*steps, loan_mod=131)
    check(f'taken back with the loan mod: {name}', owed == want, owed)

dice = random.Random(7)
for _ in range(60):  # any order of debts and payments, against a plain list of who owes what
    steps, book = [], []  # book: [typed number or 0, gold still unpaid], oldest first
    for number in range(1, 8):
        net = sum(gold for _, gold in book)
        kind = dice.choice(('lend', 'typed', 'pay'))
        gold = dice.choice((-1, 1)) * dice.randint(1, 9) * 100
        if kind == 'pay':
            gold = left = min(abs(gold), abs(net)) * (1 if net > 0 else -1)
            for row in book:
                part = min(abs(left), abs(row[1])) * (1 if left > 0 else -1) if left * row[1] > 0 else 0
                row[1], left = row[1] - part, left - part
        else:
            left = gold
            for row in book[::-1]:  # two loans that no request made, one each way, cancel out (the newest first)
                if kind == 'lend' and row[0] == 0 and row[1] * left < 0:
                    part = min(abs(left), abs(row[1])) * (1 if left > 0 else -1)
                    row[1], left = row[1] + part, left - part
            book.append([number if kind == 'typed' else 0, left])
        steps.append((kind, number, gold) if kind == 'typed' else (kind, gold))
    for number in [n for n, _ in book if n]:
        steps.append(('back', number))
        book = [row for row in book if row[0] != number]
        owed, want = after(*steps)[0], sum(gold for _, gold in book)
        if owed != want:
            break
    else:
        continue
    check('taken back: any order of debts and payments', False, (steps, owed, want))
    break
else:
    check('taken back: any order of debts and payments', True)

game = new_game()
nazeem = game.people['Nazeem']
typed(game, 1, 500, why='the house', days=5)
typed(game, 2, 200, why='the horse', days=20)
take_back(game, 2)
line = game.MLWW_Loans.Text(nazeem, 'Kai')
check('the other debt has its own reason and day again', line == 'Kai has a debt to them for the house, 500 gold unpaid, to be repaid within 5 days', line)

game = new_game()
typed(game, 1, 500)
for key in [key for key in game.storage.data if key[2].endswith('_tracked')]:
    del game.storage.data[key]
take_back(game, 1)
check('a typed debt made by an older version is taken back as before', game.MLWW_Loans.Owed(game.people['Nazeem']) == 0 and rows(game) == [])


game = new_game(loan_mod=131)
nazeem = game.people['Nazeem']
loans = game.MLWW_Loans
loans.Lend(nazeem, 400, 7)
check('with the loan mod it keeps what the player owes', game.loans.owed[nazeem] == 400 and loans.Own(nazeem) == 0)
loans.Lend(nazeem, 100, 7)
check('more on top of a loan mod loan is not counted twice', loans.Owed(nazeem) == 500 and loans.Own(nazeem) == 100)
clause = loans.Repay(nazeem, 450)
check('paying back clears the loan mod first', game.loans.owed[nazeem] == 0 and loans.Own(nazeem) == 50 and clause.endswith('50 gold still unpaid'), clause)
loans.Lend(nazeem, -80, 7)
check('lending to a lender pays them, the rest is theirs', loans.Owed(nazeem) == -30 and loans.TheyOwe(nazeem) == 30)
check('they pay back no more than they owe', loans.Repay(nazeem, -100) == "; that repays Nazeem's loan in full" and loans.Owed(nazeem) == 0)
for given, left, told in ((400, 40, '; that repays 400 gold of the player\'s loan, 40 gold still unpaid'), (420, 20, '; that repays 420 gold of the player\'s loan, 20 gold still unpaid'),
                          (440, 0, "; that repays the player's loan in full"), (900, 0, "; that repays the player's loan in full")):
    loans.Lend(nazeem, 400, 7)
    game.loans.interest_due[nazeem] = 40
    clause = loans.Repay(nazeem, given)
    check(f'interest that is added while paying {given} of 400 counts', loans.Owed(nazeem) == left and clause == told, (loans.Owed(nazeem), clause))
    loans.Repay(nazeem, left)
loans.Lend(nazeem, 1_000_000_000, 7)
loans.Lend(nazeem, 900_000_000, 7)
loans.Lend(nazeem, 900_000_000, 7)
check('sums stay within what the game can hold', 0 < loans.Owed(nazeem) <= 1_000_000_000, loans.Owed(nazeem))

for version, terms in ((100, (10, 5, 0)), (120, (10, 5, 7)), (131, (10, 5, 7))):
    game = new_game(loan_mod=version)
    game.MLWW_Loans.Lend(game.people['Nazeem'], 100, 5, 10)
    check(f'loan mod {version}: interest days when it has them', game.loans.terms[game.people['Nazeem']] == terms and game.MLWW_LoanMod.Version() == version)

# --- settling ---------------------------------------------------------------------------------------------------------
game = new_game()
lydia, bellator = debt(game)
lydia.gold = 3000  # stored on her by the player
pass_days(game, 8)
check("gold stored on a follower is never touched", (lydia.gold, bellator.gold) == (3000, 50) and rows(game)[0][2] == 1000)
game.MLWW_Purse.Add(lydia, 300)
pass_days(game, 1)
check('their own purse pays part of it', (lydia.gold, bellator.gold, rows(game)[0][2]) == (2700, 350, 700))
lydia.teammate = False
pass_days(game, 1)
check('nor after she left the party', lydia.gold == 2700)

for name, look in (('a day', lambda: pass_days(game, 1)), ('a talk', lambda: game.MLWW_Ledger.OnNpcAdded(lydia))):
    game = new_game()
    lydia, bellator = debt(game)
    game.MLWW_Purse.Add(lydia, 700)  # handed to her in a talk, and taken back from her inventory
    lydia.gold = 0
    look()
    lydia.gold = 3000  # stored on her
    pass_days(game, 8)
    check(f'gold taken back is not hers any more: seen after {name}', (lydia.gold, rows(game)[0][2]) == (3000, 1000), (lydia.gold, rows(game)))

game = new_game()
game.answers.append('Make it real')
send(game, request(game, who='Nazeem', whom='Bellator', amount=250, days=2))
pass_days(game, 1)
check('before the due day a stranger keeps their gold', game.people['Nazeem'].gold == 300)
pass_days(game, 1)
check('from the due day on they pay from all they carry', game.people['Nazeem'].gold == 50 and rows(game) == [('owe', 'paid', 0)])
check('the paid debt is told', game.MLWW_DebtText.Debts(game.people['Nazeem']) == 'Nazeem paid Bellator back the 250 gold owed')
pass_days(game, 9)
check('and forgotten after a week', rows(game) == [])

for answer, owes, left in (('Yes', 0, 600), ('Yes, and they owe me', 400, 600), ('No', 0, 1000)):
    game = new_game()
    lydia, bellator = debt(game)
    game.answers.append(answer)
    clause = game.MLWW_Settle.OfferGold(bellator, 400)
    check(f'gold to the creditor, {answer}', game.MLWW_Loans.TheyOwe(lydia) == owes and rows(game)[0][2] == left and (clause == '') == (answer == 'No'))
check('nobody owes them: no question', game.MLWW_Settle.OfferGold(lydia, 400) == '' and len(game.boxes) == 2)

# --- unpaid -----------------------------------------------------------------------------------------------------------
game = new_game()
lydia, bellator = debt(game)
pass_days(game, 18)  # 11 days late
text = game.MLWW_DebtText.Debts(lydia)
check('without the loan mod collectors come off-screen, 7 days apart', text.endswith('11 days late, Lydia got a letter about it, collectors came twice'), text)
check('a follower\'s visits are told on screen, with no box', len(game.boxes) == 1 and sum('Collectors asked Lydia' in n for n in game.notes) == 2)
lydia.dead = True
pass_days(game, 1)
check('the debtor died: the debt ends', rows(game) == [])

for answer, gold, want in (('paid', 1000, ('paid_by_player', 0)), ('taken', 1000, ('taken', 1000)), ('left', 0, ('', 1000)), ('missed', 0, ('', 1000))):
    game = new_game(loan_mod=131)
    lydia, bellator = debt(game)
    pass_days(game, 10)
    check(f'collectors of the loan mod are sent once ({answer})', game.loans.visits == [(lydia, 'Bellator', 1000)], game.loans.visits)
    game.MLWW_Ledger.OnOtherDebt('SOC_OtherDebt', answer, float(gold), lydia)
    check(f'their answer: {answer}', rows(game)[0][1:] == want and bellator.gold == 50 + (gold if answer == 'paid' else 0), rows(game))
    check(f'the player owes it only when taken over ({answer})', game.MLWW_Loans.Owed(bellator) == (1000 if answer == 'taken' else 0))
    pass_days(game, 1)
    check(f'another visit the next day only when they were missed ({answer})', len(game.loans.visits) == 1 + (answer == 'missed'))
game = new_game(loan_mod=131)
lydia, bellator = debt(game)
pass_days(game, 10)
game.player.gold = 0
game.MLWW_Debts.Remove(1)
game.MLWW_Ledger.OnOtherDebt('SOC_OtherDebt', 'paid', 1000.0, lydia)
check('paid for a debt that just ended: the gold comes back', game.player.gold == 1000)

game = new_game(loan_mod=131)
lydia, bellator = debt(game)
pass_days(game, 10)
game.answers.append('Yes')
game.MLWW_Settle.OfferGold(bellator, 800)
check('part of it paid while they are on their way: they hear the new sum', game.loans.visits[1:] == [(lydia, 'Bellator', 200)], game.loans.visits)
game.MLWW_Ledger.OnOtherDebt('SOC_OtherDebt', 'paid', 1000.0, lydia)
check('collectors paid the old sum: the rest comes back', (bellator.gold, game.player.gold, rows(game)) == (250, 5800, [('owe', 'paid_by_player', 0)]), (bellator.gold, game.player.gold, rows(game)))

game = new_game(loan_mod=131)
lydia, bellator = debt(game)
pass_days(game, 14)  # sent on the 10th day, and the player saw no open sky since
check('not heard of for 3 days: sent again', len(game.loans.visits) == 2, game.loans.visits)
game.MLWW_Ledger.OnOtherDebt('SOC_OtherDebt', 'taken', 1000.0, lydia)
check('a late answer still counts', rows(game) == [('owe', 'taken', 1000)] and game.MLWW_Loans.Owed(bellator) == 1000, rows(game))
game = new_game(loan_mod=131)
lydia, _ = debt(game)
pass_days(game, 13)
game.loans.accepts = False
pass_days(game, 1)
check('not sent again: they missed them', game.MLWW_Settle.WaitingFor(lydia) == 0 and rows(game) == [('owe', '', 1000)])

# --- contracts --------------------------------------------------------------------------------------------------------
def contract(first, kind='follow', days=7, gold=700, who='Lydia', whom='Kai'):
    made = new_game()
    made.answers.append('Make it real')
    send(made, request(made, kind=kind, who=who, whom=whom, amount=gold, days=days, pay_first=int(first), why='clean the house'))
    return made, made.people.get('Lydia')


game, lydia = contract(False)
check('a contract is asked in plain words', game.boxes[0][0] == 'Lydia travels with you for 7 days for 700 gold, paid when it is done.', game.boxes)
pass_days(game, 7)
check('served in full: the player owes the pay', rows(game) == [('follow', 'done', 700)] and game.MLWW_Loans.Owed(lydia) == 700)
game, lydia = contract(True)
check('paid now: the gold moves and is hers', (game.player.gold, lydia.gold, game.MLWW_Purse.Has(lydia)) == (4300, 700, 700))
pass_days(game, 7)
check('nothing more is owed at the end', game.MLWW_Loans.Owed(lydia) == 0)
for first, answer, owed in ((False, 'They left', 300), (False, 'I sent them away', 300), (True, 'They left', -400), (True, 'I sent them away', 0)):
    game, lydia = contract(first)
    pass_days(game, 3)
    lydia.teammate = False
    game.answers.append(answer)
    pass_days(game, 1)
    check(f'ended after 3 of 7 days, paid first {first}, {answer}: {owed}', game.MLWW_Loans.Owed(lydia) == owed and not rows(game)[0][1] == '', (game.MLWW_Loans.Owed(lydia), rows(game)))
for name, leaves_after, answer, owed in (('never travelled', 0, 'They left', 0), ('left after 2 hours', 2, 'I sent them away', 58),
                                         ('left after 14 hours', 14, None, 700), ('stayed', 99, None, 700)):
    game, lydia = contract(False, days=1)
    if answer:
        game.answers.append(answer)
    for hour in range(30):
        lydia.teammate = hour < leaves_after
        game.day += 1 / 24
        game.MLWW_Ledger.Hourly(True)
    check(f'one day agreed, {name}: {owed}', game.MLWW_Loans.Owed(lydia) == owed and len(game.boxes) == 1 + (answer is not None), (game.MLWW_Loans.Owed(lydia), rows(game), game.boxes[1:]))
game, lydia = contract(False)
lydia.teammate = False
pass_days(game, 1, may_ask=False)
check('a day of grace, and no question at a bad moment', len(game.boxes) == 1)
game = new_game()
game.player.gold = 10
game.answers += ['Make it real', 'OK']
send(game, request(game, kind='follow', who='Lydia', whom='Kai', amount=700, pay_first=1))
check('not enough gold to pay now: nothing is made', rows(game) == [] and result(game) == 'not_possible' and 'only 10 gold' in game.boxes[-1][0], game.boxes)

for who, whom, first, answer, want in (('Nazeem', 'Kai', False, 'Yes', 200), ('Nazeem', 'Kai', True, 'Yes', 0), ('Nazeem', 'Kai', True, 'No', -200),
                                       ('Nazeem', 'Kai', False, 'No', 0), ('Kai', 'Nazeem', False, 'Yes', -200), ('Kai', 'Nazeem', True, 'No', 200)):
    game, _ = contract(first, 'task', 2, 200, who, whom)
    game.answers.append(answer)
    pass_days(game, 2)
    owed = game.MLWW_Loans.Owed(game.people['Nazeem'])
    check(f'job of {who} for {whom}, paid first {first}, {answer}: {want}', owed == want, owed)
game, _ = contract(False, 'task', 2, 200, 'Nazeem', 'Bellator')
game.answers += ['3 more days', 'Yes']
pass_days(game, 4)
check('3 more days: no question before that', len(game.boxes) == 2 and rows(game) == [('task', '', 200)])
pass_days(game, 1)
check('a job between NPCs ends in a debt between them', rows(game) == [('task', 'done', 200), ('owe', '', 200)], rows(game))

# --- letters ----------------------------------------------------------------------------------------------------------
game = new_game()
nazeem = game.people['Nazeem']
game.MLWW_Loans.Lend(nazeem, 900, 2)
pass_days(game, 5)
check('an overdue lender writes once per due day', len(game.letters) == 1)
game.answers.append('Ask for 7 more days')
game.MLWW_Ledger.ReadLetters()
pass_days(game, 9)
check('more time: another letter after the new day', len(game.letters) == 2)
game.player.gold = 500
game.answers.append('Pay 500 gold')
game.MLWW_Ledger.ReadLetters()
check('the letter takes part of it', game.MLWW_Loans.Owed(nazeem) == 400 and nazeem.gold == 800)
game.player.gold = 500
game.answers.append('Pay 400 gold')
game.MLWW_Ledger.ReadLetters()
game.MLWW_Ledger.ReadLetters()
check('a settled letter says so', game.notes[-1] == 'This debt is settled' and game.MLWW_Loans.Owed(nazeem) == 0)
for setup in ({'loan_collect': False}, {'loan_mod': 131}):
    game = new_game(**setup)
    game.MLWW_Loans.Lend(game.people['Nazeem'], 900, 2)
    pass_days(game, 5)
    check(f'no letter of ours with {setup}', game.letters == [])

# --- who is meant ------------------------------------------------------------------------------------------------------
class Actors(list):
    Length = property(len)


def find(name, ref='', near=(), talk=(), aimed=None):
    """MLWW_People.Find among these people; the whole game (the plugin's FindPerson) has nobody of that name alone."""
    found = papyrus_sim.Game(SCRIPTS, ('MLWW_People',), PO3_SKSEFunctions=papyrus_sim.Namespace(GetActorsByProcessingLevel=lambda level: Actors(near)),
                             MLWW_Native=papyrus_sim.Namespace(FindPerson=lambda name, low: None))
    found.MLWW_People.Game.GetCurrentCrosshairRef = lambda: aimed
    found.MLWW_People.Game.GetFormEx = lambda form_id: None
    running = papyrus_sim.Namespace(IsRunning=lambda: True, CountActorsInConversation=lambda: len(talk), GetActorInConversationByIndex=lambda i: talk[i])
    return found.MLWW_People.Find(name, ref, running if talk else None)


guard, other_guard, dead_guard, lydia = (papyrus_sim.Person(None, name, form_id) for name, form_id in
                                         (('Whiterun Guard', 0x0010AAAA), ('Whiterun Guard', 0x0010BBBB), ('Whiterun Guard', 0x0010CCCC), ('Lydia', 0x000A2C94)))
dead_guard.dead = True
GUARD = 'Whiterun Guard'
check('a name one person nearby has is theirs', find(GUARD, near=[lydia, guard]) is guard)
check('a name several people nearby have is nobody\'s', find(GUARD, near=[guard, lydia, other_guard]) is None)
check('nor is one several people in the talk have', find(GUARD, near=[guard, other_guard], talk=[guard, other_guard]) is None)
check('the one the player looks at is meant', find(GUARD, near=[guard, other_guard], aimed=other_guard) is other_guard)
check('looking at somebody else changes nothing', find(GUARD, near=[guard, other_guard], aimed=lydia) is None)
check('the dead do not count', find(GUARD, near=[dead_guard, guard], aimed=dead_guard) is guard)
check('a number decides between people of one name', find(GUARD, '0010BBBB', near=[guard, other_guard], aimed=guard) is other_guard)
light, normal = papyrus_sim.Person(None, 'Inigo', 0xFE012ABC), papyrus_sim.Person(None, 'Inigo', 0x05012ABC)
check('three digits are only for somebody from a light plugin', find('Inigo', 'ABC', near=[normal, light]) is light)
light.form_id -= 1 << 32  # as Papyrus has it
check('also with the number below 0', find('Inigo', 'FE012ABC', near=[normal, light]) is light)

# --- the notebook, the texts ------------------------------------------------------------------------------------------
game = new_game(loan_mod=131)
lydia, _ = debt(game)
game.MLWW_Loans.Lend(game.people['Nazeem'], -250, 7)
lines = game.storage.data['listString', None, 'soc_notebooklines']
check('the notebook lists who owes the player and the debts between NPCs', lines == ['Nazeem owes you 250 gold, due in 7 days', 'Lydia owes Bellator 1,000 gold for the horse, due in 7 days'], lines)
game = new_game(loan_mod=120)
debt(game)
check('an older loan mod gets no lines', not game.storage.data.get(('listString', None, 'soc_notebooklines')))
banned = re.compile(r'\b(should|must|soon|recently|ago|today|grateful|angry|trusts?)\b', re.I)
source = Path(SCRIPTS, 'MLWW_DebtText.psc').read_text(encoding='utf-8')
check('fact texts hold no feeling or relative date', not [t for t in re.findall(r'"([^"]*)"', source) if banned.search(t)])
game = new_game()
for number in range(12):
    game.answers.append('Make it real')
    send(game, request(game, number, who='Lydia', whom='Bellator', why='a long story about a horse and a cart', amount=10 + number))
check('many debts still fit the fact line', len(game.MLWW_DebtText.Debts(game.people['Lydia'])) <= 280)

print(f'{checklib.fails} failed')
sys.exit(1 if checklib.fails else 0)
