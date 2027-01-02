"""The corpus: games the computer plays against itself from fixed seeds, one digest per game.

The rules get refactored; what a game does must not change unless that is declared.  A corpus
file (JSON lines) has one line per game: the scenario it was played from, a few counts and a
digest of everything the engine was told, did and ended with.  Record one before a change and one
after, then ``compare`` them: a difference is explained to the game, the step and the item
(``one`` dumps a whole game for that).

The tool runs against any tree, because the package names are arguments: the engine it was taken
from and this repository's are recorded the same way.

    python tools/corpus.py record --tree src --engine xssgkpz.core --data xssgkpz.data --out before.jsonl
    python tools/corpus.py record --tree . --engine pokeshark.engine --data pokeshark.data --out after.jsonl
    python tools/corpus.py compare before.jsonl after.jsonl
    python tools/corpus.py compare before.jsonl after.jsonl --tree . --allow-lord caocao,liubei --allow-human-died
                                                                         # games of a declared class may differ
    python tools/corpus.py one --tree . --mode five_player_identity --difficulty hard --seed 20261207 --dump game.json
    python tools/corpus.py bench --tree . --games 10
"""
from __future__ import annotations

import argparse
import dataclasses
import enum
import hashlib
import importlib
import json
import statistics
import sys
import time
from pathlib import Path

MODES = ('duel', 'two_heroes', 'five_player_identity', 'arena')
"""The modes the corpora hold (2027-01-02, the user's word for PENDING 184: the arena enters the matrix): each
mode is recorded at every difficulty of the shard's seeds, the arena's own draft and all.  Until then the
corpora held the three of the take-over."""
DIFFICULTIES = ('simple', 'medium', 'hard')
IDENTITIES = ('lord', 'loyalist', 'rebel', 'turncoat')      # the first seat's identity in five players, in turn with None
BASE_SEED = 20261207
TURN_LIMIT = 300


class Engine:
    """The engine of one tree: what this tool needs of it, under the same names whichever it is."""

    def __init__(self, tree: str, engine: str, data: str):
        # the script's own directory is what Python puts on the path; the tree is what must be there
        sys.path.insert(0, str(Path(tree if tree != '' else '.').resolve()))
        ai, gameplay, match, state = (importlib.import_module(f'{engine}.{name}') for name in ('ai', 'gameplay', 'match', 'state'))
        self.ArenaDraft, self.FixedSeedRandom = getattr(importlib.import_module(f'{engine}.draft'), 'ArenaDraft', None), importlib.import_module(f'{engine}.random_stream').FixedSeedRandom
        self.auto_salt = importlib.import_module(f'{engine.split(".", 1)[0]}.table').AUTO_SALT
        modes, heroes = importlib.import_module(f'{data}.modes'), importlib.import_module(f'{data}.heroes')
        self.make_ai_policies, self.GameEngine = ai.make_ai_policies, gameplay.GameEngine
        self.resolve_roster, self.create_match, self.snapshot_game_state = match.resolve_roster, match.create_match, state.snapshot_game_state
        self.EventLog = gameplay.EventLog
        # the corpus is that of the twenty-five heroes the rules were taken with: a tree with more heroes than those
        # has them under STANDARD_HEROES, and its games are laid out from them alone just as before
        standard = tuple(hero.hero_id for hero in getattr(heroes, 'STANDARD_HEROES', heroes.HEROES))
        self.Difficulty, self.Identity, self.HERO_IDS = modes.Difficulty, modes.Identity, standard
        self.WILD_HERO_IDS = tuple(hero.hero_id for hero in heroes.HEROES if hero.hero_id not in standard)

    def scenario(self, mode: str, index: int, base_seed: int, pool: str = 'standard') -> dict:
        """The game ``index`` of a mode: its seed, the hero of the first seat and (in five players) its identity.
        The seed is the same in every mode and difficulty, as in the upstream AI matrix.  ``pool`` is which heroes the
        game is laid out from: the standard twenty-five, or all of them with the first seat's one of the wild fifty
        (the second corpus, ``tests/corpus/skills.jsonl``)."""
        identities = (None,) + IDENTITIES
        heroes = self.WILD_HERO_IDS if pool != 'standard' else self.HERO_IDS
        return {
            'mode': mode,
            'difficulty': None,
            'seed': base_seed + index,
            'hero': heroes[(index * 7) % len(heroes)],
            'identity': identities[index % len(identities)] if mode == 'five_player_identity' else None,
            'pool': 'all' if pool != 'standard' else 'standard',
        }

    def play(self, scenario: dict, sink: list | None = None) -> dict:
        """One game every seat of which is played by the computer: what it told, did and ended with."""
        difficulty = self.Difficulty(scenario['difficulty'])
        identity = self.Identity(scenario['identity']) if scenario.get('identity') else None
        if scenario['mode'] == 'arena':
            # 擂台 (PENDING 184, 2027-01-02 the user's word: it enters the matrix): every seat of the draft is the
            # seed's to say, as the league's games are dealt
            draft = self.ArenaDraft('arena', scenario['seed'], scenario.get('pool', 'standard'))
            while not draft.complete:
                # one of the candidates, from the seed with the pick's own salt -- the table's own way of answering a
                # pick (``Table.computer_answer``), so a table of the same seed replays the game this records
                draft.pick(self.FixedSeedRandom(scenario['seed'] ^ self.auto_salt).choice(list(draft.offer)))
            roster = self.resolve_roster(mode_id='arena', player_hero_id=None, seed=scenario['seed'],
                                         difficulty=difficulty, hero_pool=scenario.get('pool', 'standard'),
                                         hero_ids=draft.hero_ids, identities=draft.identity_by_player,
                                         opening_seat=draft.lord)
        else:
            roster = self.resolve_roster(mode_id=scenario['mode'], player_hero_id=scenario['hero'], seed=scenario['seed'],
                                         player_identity=identity, difficulty=difficulty, hero_pool=scenario.get('pool', 'standard'))
        state = self.create_match(roster, human_player_ids=frozenset())
        policies = self.make_ai_policies(state.players, seed=scenario['seed'], difficulty=difficulty)
        if sink is not None:
            policies = {pid: Timed(policy, sink) for pid, policy in policies.items()}
        engine = self.GameEngine(state, ai_by_player=policies, auto_turn_limit=TURN_LIMIT)
        engine.start()
        while not engine.finished and engine.spectator_waiting:
            engine.continue_spectator(fast_forward=True)
        logs = list(engine.logs)
        draft_said: list[dict] = []
        if scenario['mode'] == 'arena':
            # the draft's own lines are a field of their own: the engine's log keeps its last-400 law, and the
            # table tells the draft's ahead of the game's (a dict line is private to the seat it names)
            for line in draft.lines:
                text, to = ((line, ()) if isinstance(line, str) else (line['text'], tuple(line.get('to', ()))))
                draft_said.append({'text': text, 'to': list(to)})
        traces = {}
        for pid, policy in sorted(policies.items()):
            inner = getattr(policy, 'inner', policy)
            traces[pid] = {'actions': list(getattr(inner, 'decisions', ())), 'options': list(getattr(inner, 'option_decisions', ()))}
        return {
            'outcome': engine.player_outcome or 'unfinished',
            'turns': state.turn_number,
            'end_reason': state.end_reason,
            'state': self.snapshot_game_state(state),
            'logs': logs,
            'draft': draft_said,
            'actions': list(engine.public_action_history),
            'traces': traces,
            'issues': list(engine.ai_issues),
        }


class Timed:
    """An AI policy with the clock taken around its two decisions; the times go to ``sink``."""

    def __init__(self, inner, sink: list):
        self.inner, self.sink = inner, sink

    def choose_action(self, view, actions):
        start = time.perf_counter()
        answer = self.inner.choose_action(view, actions)
        self.sink.append(time.perf_counter() - start)
        return answer

    def choose_option(self, view, request):
        start = time.perf_counter()
        answer = self.inner.choose_option(view, request)
        self.sink.append(time.perf_counter() - start)
        return answer


def canonical(value):
    """``value`` as JSON-safe data whose text does not depend on the process: dataclasses by their
    fields, enums by their name, sets sorted, dictionaries by their sorted keys.

    A field of a dataclass may say of itself that it is not in the digest, in its ``metadata`` under
    ``"digest"``: ``"never"`` for one that says of a game nothing the digest does not already hold (the cards a
    line of the log names: the line is in the digest), ``"default"`` for one added after a recording was made,
    which is left out while it holds its default -- a game that never touched it has the digest it had when it
    was recorded, and one that did has it in its digest."""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return canonical({f.name: getattr(value, f.name) for f in dataclasses.fields(value)
                          if not _out_of_digest(f, getattr(value, f.name))})
    if isinstance(value, enum.Enum):
        return '%s.%s' % (type(value).__name__, value.name)
    if isinstance(value, dict):
        return {str(key): canonical(value[key]) for key in sorted(value, key=str)}
    if isinstance(value, (set, frozenset)):
        return [canonical(item) for item in sorted(value, key=repr)]
    if isinstance(value, (list, tuple)):
        return [canonical(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return repr(value)


def _out_of_digest(field, value) -> bool:
    """Whether ``field`` (by what its ``metadata`` says under ``"digest"``) is not in the digest as it holds ``value``:
    never, or -- one added after a recording was made -- while it holds its default."""
    rule = field.metadata.get("digest")
    if rule == "never":
        return True
    if rule != "default":
        return False
    default = field.default_factory() if field.default_factory is not dataclasses.MISSING else field.default
    return value == default


def text_of(record: dict) -> str:
    return json.dumps(canonical(record), ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def key_of(scenario: dict) -> str:
    return '%s/%s/%d' % (scenario['mode'], scenario['difficulty'], scenario['seed'])


def line_of(scenario: dict, record: dict) -> dict:
    return {'key': key_of(scenario), 'mode': scenario['mode'], 'difficulty': scenario['difficulty'], 'seed': scenario['seed'],
            'hero': scenario['hero'], 'identity': scenario.get('identity'), 'pool': scenario.get('pool', 'standard'),
            'outcome': record['outcome'], 'turns': record['turns'],
            'end_reason': record['end_reason'], 'logs': len(record['logs']), 'actions': len(record['actions']),
            'decisions': sum(len(t['actions']) for t in record['traces'].values()),
            'issues': len(record['issues']), 'digest': hashlib.sha256(text_of(record).encode('utf-8')).hexdigest()}


def scenarios(engine: Engine, modes, difficulties, seeds: int, base_seed: int, shard: str, pool: str = 'standard'):
    first, count = (int(part) for part in shard.split('/'))
    for mode in modes:
        for index in range(first, seeds, count):
            base = engine.scenario(mode, index, base_seed, pool)
            for difficulty in difficulties:
                yield dict(base, difficulty=difficulty)


def cmd_record(args) -> int:
    engine = Engine(args.tree, args.engine, args.data)
    written = 0
    with open(args.out, 'w', encoding='utf-8') as out:
        for scenario in scenarios(engine, args.modes.split(','), args.difficulties.split(','), args.seeds, args.base_seed,
                              args.shard, args.pool):
            line = line_of(scenario, engine.play(scenario))
            out.write(json.dumps(line, ensure_ascii=False) + ('\n' if args.pool == 'standard' else '  # %s\n' % scenario['hero']))
            written += 1
    print('recorded %d games into %s' % (written, args.out))
    return 0


def _pool_of(engine: Engine, row: dict) -> dict:
    """What to say of the pool of heroes when the roster of a game of the corpus is laid out again: nothing to a tree
    whose roster does not know of pools (it has the twenty-five heroes alone)."""
    takes = getattr(engine.resolve_roster, '__code__', None)
    if takes is not None and 'hero_pool' not in takes.co_varnames:
        return {}
    return {'hero_pool': row.get('pool', 'standard')}


def lord_of(engine: Engine, row: dict) -> str | None:
    """The hero of the lord of a five-player game (None in the other modes), from the seed alone."""
    if row['mode'] != 'five_player_identity':
        return None
    identity = engine.Identity(row['identity']) if row.get('identity') else None
    roster = engine.resolve_roster(mode_id=row['mode'], player_hero_id=row['hero'], seed=row['seed'],
                                   player_identity=identity, difficulty=engine.Difficulty(row['difficulty']),
                                   **_pool_of(engine, row))
    seats = ('P1', *(f'AI{index}' for index in range(1, len(roster.identities))))
    return next((roster.hero_ids[seats.index(player_id)] for player_id, role in roster.identities if role == 'lord'), None)


def human_died(engine: Engine, row: dict) -> bool:
    """Whether the human seat (P1) is dead when the game of ``row`` ends: the game went on without it."""
    record = engine.play(row)
    return not next(player.alive for player in record['state'].players if player.player_id == 'P1')


def cmd_compare(args) -> int:
    def load(path):
        rows = {}
        with open(path, encoding='utf-8') as source:
            for line in source:
                if line.strip() and not line.startswith('#'):
                    # record ends the line of a game laid out from another pool with the hero of the person's seat
                    row = json.loads(line.split('  # ')[0])
                    rows[row['key']] = row
        return rows

    def show(key):
        first, second = before[key], after[key]
        fields = ('outcome', 'turns', 'end_reason', 'logs', 'actions', 'decisions', 'issues')
        print('  %s: before %s' % (key, ' '.join('%s=%s' % (name, first.get(name)) for name in fields)))
        print('  %s: after  %s' % (' ' * len(key), ' '.join('%s=%s' % (name, second.get(name)) for name in fields)))

    before, after = load(args.before), load(args.after)
    gone, come = sorted(set(before) - set(after)), sorted(set(after) - set(before))
    same = [key for key in before if key in after and before[key]['digest'] == after[key]['digest']]
    other = [key for key in sorted(before) if key in after and key not in set(same)]
    # Games a change was declared to touch: five-player games whose lord is one of --allow-lord, games the
    # human seat did not live to see the end of (--allow-human-died).  Anything else that differs counts.
    declared, reasons = [], {}
    if args.allow_lord or args.allow_human_died:
        engine = Engine(args.tree, args.engine, args.data)
        lords = args.allow_lord.split(',') if args.allow_lord else ()
        for key in other:
            why = []
            if lords and lord_of(engine, after[key]) in lords:
                why.append('five players, lord ' + lord_of(engine, after[key]))
            if args.allow_human_died and human_died(engine, after[key]):
                why.append('the human seat died and the game went on')
            if why:
                declared.append(key)
                reasons[key] = why
        other = [key for key in other if key not in set(declared)]
    print('%d games before, %d after; %d the same, %d different; only before: %d, only after: %d'
          % (len(before), len(after), len(same), len(other), len(gone), len(come)))
    if declared:
        counted = {}
        for why in reasons.values():
            counted[' and '.join(why)] = counted.get(' and '.join(why), 0) + 1
        print('%d of the different games are in a declared class: %s' % (len(declared), counted))
    for title, keys in (('only before', gone), ('only after', come)):
        for key in keys[:args.details]:
            print('  %s: %s' % (title, key))
    for key in other[:args.details]:
        show(key)
    for key in declared[:args.declared]:
        show(key)
        print('  %s  declared: %s' % (' ' * len(key), '; '.join(reasons[key])))
    return 1 if other or gone or come else 0


def cmd_one(args) -> int:
    engine = Engine(args.tree, args.engine, args.data)
    pool = '' if args.hero else args.pool
    # the seat's identity comes from the scenario too (PENDING 90): a key of the corpus read out and replayed with
    # --mode/--difficulty/--seed alone was another game of the same seed, the person's identity not the recorded one
    drawn = engine.scenario(args.mode, args.seed - args.base_seed, args.base_seed, pool)
    scenario = {'mode': args.mode, 'difficulty': args.difficulty, 'seed': args.seed,
                'hero': args.hero or drawn['hero'],
                'identity': args.identity or drawn['identity'], 'pool': args.pool}
    record = engine.play(scenario)
    with open(args.dump, 'w', encoding='utf-8') as out:
        json.dump(canonical(record), out, ensure_ascii=False, indent=1)
    print('%s: %s in %s turns, %s log lines, %s public actions' % (key_of(scenario), record['outcome'], record['turns'],
                                                              len(record['logs']), len(record['actions'])))
    return 0


def cmd_bench(args) -> int:
    engine = Engine(args.tree, args.engine, args.data)
    print('load %s' % ' '.join(Path('/proc/loadavg').read_text().split()[:3]) if Path('/proc/loadavg').exists() else '')
    for difficulty in DIFFICULTIES:
        times, elapsed = [], 0.0
        for index in range(args.games):
            sink = []
            start = time.perf_counter()
            engine.play(dict(engine.scenario(args.mode, index, args.base_seed), difficulty=difficulty), sink)
            elapsed += time.perf_counter() - start
            times.extend(sink)
        times.sort()
        if not times:
            print('%-7s no decision was timed' % difficulty)
            continue
        print('%-7s %d games, %.1f s; %d decisions, median %.2f ms, p95 %.2f ms, max %.2f ms'
              % (difficulty, args.games, elapsed, len(times), 1000 * statistics.median(times),
                 1000 * times[int(0.95 * (len(times) - 1))], 1000 * times[-1]))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    commands = parser.add_subparsers(dest='command', required=True)

    def with_tree(sub):
        sub.add_argument('--tree', default='.', help='the directory the packages are imported from')
        sub.add_argument('--engine', default='pokeshark.engine', help='the engine package')
        sub.add_argument('--data', default='pokeshark.data', help='the data package')

    record = commands.add_parser('record', help='play the games and write one line each')
    with_tree(record)
    record.add_argument('--out', required=True)
    record.add_argument('--modes', default=','.join(MODES))
    record.add_argument('--difficulties', default=','.join(DIFFICULTIES))
    record.add_argument('--seeds', type=int, default=200)
    record.add_argument('--base-seed', type=int, default=BASE_SEED)
    record.add_argument('--shard', default='0/1', help='i/n: this process plays the seeds i, i+n, ...')
    record.add_argument('--pool', default='standard', choices=('standard', 'all'),
                        help='standard: the twenty-five heroes (the first corpus); all: the first seat one of the wild fifty '
                             'and every seat drawn from all the heroes (the second corpus, tests/corpus/skills.jsonl)')

    compare = commands.add_parser('compare', help='two corpus files against each other')
    compare.add_argument('before')
    compare.add_argument('after')
    compare.add_argument('--details', type=int, default=10)
    compare.add_argument('--allow-lord', default='', help='heroes whose five-player games, their lord, may differ')
    compare.add_argument('--allow-human-died', action='store_true',
                         help='games the human seat died in may differ (replays them on --tree to tell)')
    compare.add_argument('--declared', type=int, default=0, help='how many games of that class to show')
    with_tree(compare)

    one = commands.add_parser('one', help='one game, written out whole')
    with_tree(one)
    one.add_argument('--mode', default='five_player_identity')
    one.add_argument('--difficulty', default='hard')
    one.add_argument('--seed', type=int, default=BASE_SEED)
    one.add_argument('--base-seed', type=int, default=BASE_SEED)
    one.add_argument('--hero', default='')
    one.add_argument('--identity', default='')
    one.add_argument('--pool', default='standard', choices=('standard', 'all'))
    one.add_argument('--dump', required=True)

    bench = commands.add_parser('bench', help='how long the computer takes to decide')
    with_tree(bench)
    bench.add_argument('--mode', default='five_player_identity')
    bench.add_argument('--games', type=int, default=10)
    bench.add_argument('--base-seed', type=int, default=BASE_SEED)

    args = parser.parse_args(argv)
    return {'record': cmd_record, 'compare': cmd_compare, 'one': cmd_one, 'bench': cmd_bench}[args.command](args)


if __name__ == '__main__':
    raise SystemExit(main())
