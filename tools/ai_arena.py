"""How well the computer plays: a league of its difficulties, a report of what it does, and the time it takes.

The corpora say whether a game changed (``tools/corpus.py``); this says whether the computer plays better.  A change
to ``engine/ai.py`` is weighed here before it and after it.

    python tools/ai_arena.py league --tree . --mode all --pool all --games 1000 --jobs 8
    python tools/ai_arena.py league --tree . --against <another tree> --games 1000 --jobs 8
    python tools/ai_arena.py report --tree . --mode all --pool all --difficulty hard --games 300 --jobs 8
    python tools/ai_arena.py bench --tree . --games 60

A league plays the difficulties against each other on paired games.  The same game (seed, heroes, deal) is played
twice: once with the first seat of the one and the other seats of the other, and once the other way round.  The share
of the first is how many of the two games its side won, as a fraction: one half where neither plays better.  The seats
are not the same in the two games (one against the rest, then the rest against one), so a difference says which plays
better, not by how much one seat is worth; and a tree played against itself is one half exactly, which is the check of
the pairing.  Against another tree (``--against``) each difficulty of this tree plays against one difficulty of that
tree (``--versus``, hard): this tree's at the first seat and that tree's at the others, then that tree's at the first
seat and this tree's at the others.  (Until 2026-12-16 the second game of such a pair had this tree at the first seat
again, so a difficulty against that same difficulty of the other tree came out 0.500 whatever either played.)

A report says what the computer did in games where every seat is of one difficulty: in its play phases, how often each
kind of action was offered to it and how often it took one (an action is counted at every decision it was still offered
at; a kind offered and never taken is one it does not play), the prompts it was asked and the reasons it answered with,
and the time its decisions took.

A game that takes longer than ``LIMIT`` seconds is cut off and said to be ``stuck``: the rules and the computer's
answers bring about the same moment for ever.  There should be none; where there is one, the league says how many.

A game the ENGINE comes apart on -- an exception raised while the game was played, where none should be --
is said to be ``crashed``:
it is worth a drawn game to the first seat, the league and the report say how many there were and where each happened
(the seed of the game, the turn, the file and the line), and the run goes on.  (Until 2026-12-29 one such game ended
the whole run.)
"""

from __future__ import annotations

import argparse
import contextlib
import importlib
import importlib.abc
import importlib.util
import json
import math
import multiprocessing
import re
import signal
import subprocess
import sys
import time
import traceback
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

DIFFICULTIES = ('simple', 'medium', 'hard')
LEAGUE_MODES = ('duel', 'two_heroes', 'five_player_identity', 'arena')
"""The modes a league runs when ``--mode all``: the corpus's three, frozen as the corpora's scenarios are -- the
league rows of a stage stay comparable across trees that differ in the modes they have.  A mode enters a league by
name until then: ``--mode eight_player_identity`` plays its rows alone."""
TURN_LIMIT = 300
LIMIT = 30.0
"""Seconds a game may take: a game is cut off after them (a game takes under one; one that takes longer goes round and
round -- the rules and the computer's answers bring about the same moment for ever) and is said to be ``stuck``."""
DEFAULT_SEED = 20261216
"""The base seed of the arena's games: the corpora are recorded from 20261207, and a game of theirs is never played here."""
POINTS = {'win': 1.0, 'loss': 0.0, 'draw': 0.5, 'unfinished': 0.5, 'stuck': 0.5, 'crashed': 0.5}
"""What the outcome of the first seat is worth to it.  A game that did not end, one that was cut off and one the engine
came apart on are each worth a drawn game: neither won nor lost."""
IDENTITIES = (None, 'lord', 'loyalist', 'rebel', 'turncoat')
SIDES = ('drawn', 'lord', 'loyalist', 'rebel', 'turncoat')
"""The side the first seat is on in five players: its identity is drawn, or it is this one."""
OTHER = 'pokeshark_other'
"""The name the package of another tree is read under."""
_NAMED = re.compile(r'(?P<head>\b(?:from|import)\s+)pokeshark(?=[.\s])')
COUNTS = ('offered', 'taken', 'asked', 'answered', 'why')
NO_RULE = ('first_legal_option', 'no_available_options', 'empty_optional_choice')
"""The reasons of an answer the computer has no rule of its own for."""


class _OtherTree(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """The package of another tree, read under the name ``OTHER``: each of its modules is compiled with that name
    written where its imports name the package, so that they import one another and never the tree under test."""

    def __init__(self, root: Path) -> None:
        self.package = root.resolve() / 'pokeshark'

    def find_spec(self, fullname, path=None, target=None):
        parts = fullname.split('.')
        if parts[0] != OTHER:
            return None
        where = self.package.joinpath(*parts[1:])
        if where.is_dir():
            return importlib.util.spec_from_file_location(fullname, where / '__init__.py', loader=self,
                                                          submodule_search_locations=[str(where)])
        if where.with_suffix('.py').is_file():
            return importlib.util.spec_from_file_location(fullname, where.with_suffix('.py'), loader=self)
        return None

    def create_module(self, spec):
        return None

    def exec_module(self, module) -> None:
        spec = module.__spec__
        source = Path(spec.origin).read_text(encoding='utf-8')
        exec(compile(_NAMED.sub(lambda found: found['head'] + OTHER, source), spec.origin, 'exec'), module.__dict__)


def load_other(tree: str) -> SimpleNamespace:
    """The computer's play of another tree -- its ``ai`` module and its ``Difficulty`` -- to play against.  Its policies
    read what they are given by its attributes alone (the view, the actions and the request are the tree under test's),
    so they play on that tree's engine: the rules are the tree under test's, the play is the other tree's."""
    if not any(isinstance(finder, _OtherTree) for finder in sys.meta_path):
        sys.meta_path.insert(0, _OtherTree(Path(tree if tree != '' else '.')))
    return SimpleNamespace(ai=importlib.import_module(f'{OTHER}.engine.ai'),
                          Difficulty=importlib.import_module(f'{OTHER}.data.modes').Difficulty)


class Tree:
    """What this tool needs of a tree, under the same names whichever it is (as ``tools/corpus.py`` reads one)."""

    def __init__(self, tree: str, engine: str, data: str):
        # the script's own directory is what Python puts on the path; the tree is what must be there
        root = Path(tree if tree != '' else '.').resolve()
        sys.path.insert(0, str(root))
        self.where = str(root)
        self.ai = importlib.import_module(f'{engine}.ai')
        gameplay, match = importlib.import_module(f'{engine}.gameplay'), importlib.import_module(f'{engine}.match')
        modes, cards = importlib.import_module(f'{data}.modes'), importlib.import_module(f'{data}.cards')
        draft, stream = importlib.import_module(f'{engine}.draft'), importlib.import_module(f'{engine}.random_stream')
        self.GameEngine, self.resolve_roster, self.create_match = gameplay.GameEngine, match.resolve_roster, match.create_match
        self.ArenaDraft, self.FixedSeedRandom = getattr(draft, 'ArenaDraft', None), stream.FixedSeedRandom
        self.Difficulty, self.Identity = modes.Difficulty, modes.Identity
        self.mode_ids, self.heroes_of_pool = LEAGUE_MODES, modes.heroes_of_pool
        self.card_by_id = cards.CARD_BY_ID

    def scenario(self, mode: str, index: int, seed: int, pool: str) -> dict:
        """The game ``index`` of a mode: its seed, the hero of the first seat and (in five players) its identity.  The
        first seat's hero goes round the pool and its side changes every eleven games; every other seat's hero, the
        seats' places and the deal are drawn from the seed."""
        heroes = self.heroes_of_pool(pool)
        return {'mode': mode, 'seed': seed + index, 'hero': heroes[(index * 7) % len(heroes)],
                'identity': IDENTITIES[(index // 11) % len(IDENTITIES)] if mode == 'five_player_identity' else None,
                'pool': pool}

    def feature(self, action) -> str:
        """What kind of action this is: a skill by its name; a card as the computer itself tells its kinds apart, and
        by its kind where the computer has no name for it."""
        intent = action.intent
        if intent.skill_id:
            return 'skill:' + intent.skill_id.rsplit('.', 1)[-1]
        feature = self.ai._action_feature(action)
        if feature == 'other' and intent.card_id:
            definition = self.card_by_id.get(intent.card_id.removeprefix('card:'))
            if definition is not None:
                return definition.kind_id
        return feature

    def play(self, scenario: dict, seats: tuple[str, str], watch: bool = False, other=None, swapped: bool = False) -> dict:
        """One game every seat of which the computer plays: ``seats`` is the difficulty of the first seat and that of
        the others.  What the game came to and how long it was -- and, where ``watch`` is so, what the policies were
        offered, took and asked.  A game that is not over ``LIMIT`` seconds after it began is ``stuck``; one the engine
        comes apart on is ``crashed`` and says where (its seed, its turn, the error).  Where
        ``other`` is given (the play of another tree, ``load_other``), the first seat plays by this tree at the first
        difficulty and every other seat by that tree at the second -- the other way round where ``swapped`` is so (the
        second game of a pair against another tree)."""
        identity = self.Identity(scenario['identity']) if scenario.get('identity') else None
        if scenario['mode'] == 'arena':
            # 擂台: every seat of the draft is the seed's to say again -- the scenario's hero names nothing here
            draft = self.ArenaDraft('arena', scenario['seed'], scenario['pool'])
            rng = self.FixedSeedRandom(scenario['seed'])
            while not draft.complete:
                draft.pick(rng.choice(draft.offer))
            roster = self.resolve_roster(mode_id='arena', player_hero_id=None, seed=scenario['seed'],
                                         difficulty=self.Difficulty(seats[0]), hero_pool=scenario['pool'],
                                         hero_ids=draft.hero_ids, identities=draft.identity_by_player,
                                         opening_seat=draft.lord)
        else:
            roster = self.resolve_roster(mode_id=scenario['mode'], player_hero_id=scenario['hero'], seed=scenario['seed'],
                                         player_identity=identity, difficulty=self.Difficulty(seats[0]),
                                         hero_pool=scenario['pool'])
        state = self.create_match(roster, human_player_ids=frozenset())
        policies, notebooks = {}, []
        for player in state.players:
            first = player.player_id == 'P1'
            by = self if other is None or first != swapped else other
            level = (seats[0] if first else seats[1]) if other is None else (seats[0] if by is self else seats[1])
            policy = by.ai.StrategicAI(
                difficulty=by.Difficulty(level),
                personality=by.ai.make_personality_profile(player.hero_id, scenario['seed']))
            policy = Watch(policy, self, watch)
            notebooks.append(policy)
            policies[player.player_id] = policy
        engine = self.GameEngine(state, ai_by_player=policies, auto_turn_limit=TURN_LIMIT)
        try:
            with _cut_off(LIMIT):
                engine.start()
                while not engine.finished and engine.spectator_waiting:
                    engine.continue_spectator(fast_forward=True)
        except Stuck:
            return {'outcome': 'stuck', 'turns': state.turn_number, 'end_reason': 'cut off',
                    'issues': len(engine.ai_issues), 'identity': scenario.get('identity'),
                    'asked': sum(notebook.count for notebook in notebooks)}
        except Exception as error:                 # the engine's own: this game is written down, and the run goes on
            return {'outcome': 'crashed', 'turns': state.turn_number, 'end_reason': _where_raised(error, self.where),
                    'issues': len(engine.ai_issues), 'identity': scenario.get('identity'), 'seed': scenario['seed'],
                    'asked': sum(notebook.count for notebook in notebooks)}
        game = {'outcome': engine.player_outcome or 'unfinished', 'turns': state.turn_number, 'end_reason': state.end_reason,
                'issues': len(engine.ai_issues), 'identity': scenario.get('identity')}
        if watch:
            game['notebook'] = Watch.together(notebooks)
        return game


class Stuck(Exception):
    """A game that did not end in the time a game takes: it was cut off."""


def _where_raised(error: BaseException, root: str) -> str:
    """What an exception out of the engine was and where it was raised: its kind, the file and the line of its last
    frame (the path from ``root`` where it is under it) and its message on one line -- 200 characters at the most."""
    frames = traceback.extract_tb(error.__traceback__)
    place = ''
    if frames:
        last = Path(frames[-1].filename)
        try:
            last = last.resolve().relative_to(Path(root).resolve())
        except ValueError:
            pass
        place = f' at {last}:{frames[-1].lineno}'
    return f'{type(error).__name__}{place}: {" ".join(str(error).split())}'[-200:]


def _crashed(games: list[dict]) -> list[list]:
    """The games the engine came apart on: the seed, the turn and the error of each."""
    return [[game['seed'], game['turns'], game['end_reason']] for game in games if game['outcome'] == 'crashed']


@contextlib.contextmanager
def _cut_off(seconds: float):
    """Raises ``Stuck`` in what goes on inside after ``seconds``.  A clock of the process's own, so only in the main
    thread of one; elsewhere it keeps nothing."""
    def raise_stuck(signum, frame):
        raise Stuck()

    try:
        before = signal.signal(signal.SIGALRM, raise_stuck)
    except ValueError:
        yield
        return
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, before)


class Watch:
    """A policy with a notebook: how often it was asked (always), and -- where ``note`` is so -- what it was offered and
    what it took in its play phases, how it answered, why it took what it took, and how long each decision took (in
    seconds)."""

    def __init__(self, inner, tree: Tree, note: bool = True):
        self.inner, self.tree, self.note = inner, tree, note
        self.offered, self.taken = Counter(), Counter()
        self.asked, self.answered, self.why = Counter(), Counter(), Counter()
        self.ended = self.nothing = self.count = 0
        self.action_ms, self.option_ms = [], []

    def choose_action(self, view, actions):
        if not self.note:
            return self.inner.choose_action(view, actions)
        start = time.perf_counter()
        chosen = self.inner.choose_action(view, actions)
        self.action_ms.append(time.perf_counter() - start)
        self.nothing += not actions
        for action in actions:
            self.offered[self.tree.feature(action)] += 1
        if chosen is None:
            self.ended += bool(actions)
        else:
            self.taken[self.tree.feature(chosen)] += 1
        self.why[self.inner.decisions[-1].reason] += 1
        return chosen

    def choose_option(self, view, request):
        self.count += 1
        if not self.note:
            return self.inner.choose_option(view, request)
        start = time.perf_counter()
        answer = self.inner.choose_option(view, request)
        self.option_ms.append(time.perf_counter() - start)
        self.asked[request.kind] += 1
        self.answered[f'{request.kind}:{self.inner.option_decisions[-1].reason}'] += 1
        return answer

    @staticmethod
    def together(notebooks) -> dict:
        """The notebooks of one game as one record."""
        record = {name: Counter() for name in COUNTS}
        for notebook in notebooks:
            for name in COUNTS:
                record[name].update(getattr(notebook, name))
            for name in ('ended', 'nothing'):
                record[name] = record.get(name, 0) + getattr(notebook, name)
            for name in ('action_ms', 'option_ms'):
                record[name] = record.get(name, []) + getattr(notebook, name)
        return {name: dict(value) if isinstance(value, Counter) else value for name, value in record.items()}


_TREE: Tree | None = None
_OTHER: SimpleNamespace | None = None


def _one(job) -> dict:
    """One game, in this process or in a worker the tree was loaded in before it was forked.  The job is the scenario,
    the two difficulties, whether the policies are watched -- and, against another tree, whether that tree is at the
    first seat."""
    scenario, seats, watch = job[:3]
    return _TREE.play(scenario, seats, watch, _OTHER, swapped=len(job) > 3 and job[3])


def _run(tree: Tree, other, jobs: list, count: int) -> list[dict]:
    """Play the jobs in ``count`` processes at most (in this one where there are few)."""
    global _TREE, _OTHER
    _TREE, _OTHER = tree, other
    if count == 1 or len(jobs) < 2:
        return [_one(job) for job in jobs]
    with multiprocessing.get_context('fork').Pool(min(count, len(jobs))) as pool:
        return pool.map(_one, jobs, chunksize=16)


def share(first: str, other: str) -> float:
    """The share of the two paired games that the policy at the first seat in the first game won: ``first`` is the
    outcome of that seat in the first game, ``other`` its outcome in the second, where the other policy was there and
    the first was at the other seats."""
    return (POINTS[first] + 1 - POINTS[other]) / 2


def _mean(values: list[float]) -> tuple[float, float]:
    """The mean of the values, and the half of the 95 per cent interval around it."""
    mean = sum(values) / len(values)
    if len(values) < 2:
        return mean, 0.0
    deviation = math.sqrt(sum((value - mean) ** 2 for value in values) / (len(values) - 1))
    return mean, 1.96 * deviation / math.sqrt(len(values))


def _spread(times: list[float]) -> dict:
    """How long decisions took: their count, their mean, their 95th percentile and their longest, in milliseconds."""
    ordered = sorted(times)
    return {'count': len(ordered), 'mean_ms': round(1000 * sum(ordered) / len(ordered), 3) if ordered else 0,
            'p95_ms': round(1000 * ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))], 3) if ordered else 0,
            'max_ms': round(1000 * ordered[-1], 3) if ordered else 0}


def _said(times: list[float]) -> str:
    spread = _spread(times)
    return (f'{spread["count"]} decisions, {spread["mean_ms"]:.3f} ms each, {spread["p95_ms"]:.1f} ms at the 95th '
            f'percentile, {spread["max_ms"]:.1f} ms at most')


def _revision(tree: str) -> str:
    """What a tree is: its branch and its last commit, and whether anything in it is not committed."""
    def git(*words: str) -> str:
        return subprocess.run(['git', '-C', tree, *words], capture_output=True, text=True, timeout=30).stdout.strip()
    try:
        commit = git('log', '-1', '--format=%h %s')
        if not commit:
            return Path(tree).resolve().name
        dirty = '; changes not committed' if git('status', '--porcelain', '--untracked-files=no') else ''
        return f'{Path(tree).resolve().name} ({git("rev-parse", "--abbrev-ref", "HEAD")}: {commit}{dirty})'
    except (OSError, subprocess.SubprocessError):
        return Path(tree).resolve().name


def _summarise(games: list[dict]) -> dict:
    """The notebooks of games where every seat is of one difficulty, as one record.  A game that was stuck or crashed
    has no notebook: it is counted among the outcomes and nowhere else (where each crashed is kept, to find it again)."""
    played = [game for game in games if 'notebook' in game]
    record = {'games': len(games), 'outcomes': dict(Counter(game['outcome'] for game in games)),
              'turns': sum(game['turns'] for game in played), 'issues': sum(game['issues'] for game in games),
              'crashed': _crashed(games),
              'ended': sum(game['notebook']['ended'] for game in played),
              'nothing': sum(game['notebook']['nothing'] for game in played)}
    record['mean_turns'] = round(record['turns'] / len(played), 1) if played else 0
    for name in COUNTS:
        record[name] = dict(sum((Counter(game['notebook'][name]) for game in played), Counter()))
    for name in ('action_ms', 'option_ms'):
        record[name] = [moment for game in played for moment in game['notebook'][name]]
    return record


def _paired(scenarios: list, first: str, second: str, against: bool = False) -> list:
    """The games of a row: each scenario once with ``first`` at the first seat and ``second`` at the others, then each
    once the other way round.  Against another tree the two difficulties are this tree's and that tree's, wherever
    they sit: the second game keeps them and puts that tree at the first seat."""
    if against:
        return ([(scenario, (first, second), False, False) for scenario in scenarios]
                + [(scenario, (first, second), False, True) for scenario in scenarios])
    return ([(scenario, (first, second), False) for scenario in scenarios]
            + [(scenario, (second, first), False) for scenario in scenarios])


def _pairs(args) -> list[tuple[str, str]]:
    """Who is at the first seat and who at the others, a row at a time."""
    if args.against:
        return [(difficulty, args.versus) for difficulty in DIFFICULTIES]
    return [(first, second) for index, first in enumerate(DIFFICULTIES) for second in DIFFICULTIES[index + 1:]]


def cmd_league(args) -> int:
    tree = Tree(args.tree, args.engine, args.data)
    other = load_other(args.against) if args.against else None
    modes = tree.mode_ids if args.mode == 'all' else (args.mode,)
    result = {'revision': _revision(tree.where), 'against': _revision(args.against) if other else None,
              'games': args.games, 'pool': args.pool, 'seed': args.seed, 'modes': {}}
    print(f'league: this tree {_revision(tree.where)}')
    print(f'         against {_revision(args.against)}' if other else '         against itself')
    print(f'         {args.games} scenarios a row (two games each), pool {args.pool}, base seed {args.seed}, {args.jobs} processes')
    for mode in modes:
        scenarios = [tree.scenario(mode, index, args.seed, args.pool) for index in range(args.games)]
        print(f'\n{mode}')
        print('   ' + f'{"first seat":8} {"the others":11} {"share":>6} {"±95%":>6}   {"won":>5} {"lost":>5} {"drawn":>5} {"cut off":>7} {"stuck":>5} '
              f'{"crashed":>7} {"turns":>6}   by the side of the first seat: share (scenarios)')
        result['modes'][mode] = {}
        for first, second in _pairs(args):
            games = _run(tree, other, _paired(scenarios, first, second, other is not None), args.jobs)
            mine, theirs = games[:args.games], games[args.games:]
            scores = [share(a['outcome'], b['outcome']) for a, b in zip(mine, theirs)]
            mean, wide = _mean(scores)
            won = sum(game['outcome'] == 'win' for game in mine) + sum(game['outcome'] == 'loss' for game in theirs)
            lost = sum(game['outcome'] == 'loss' for game in mine) + sum(game['outcome'] == 'win' for game in theirs)
            cut = sum(game['outcome'] == 'unfinished' for game in games)
            stuck = sum(game['outcome'] == 'stuck' for game in games)
            crashed = _crashed(games)
            by_side = {}
            for index, side in enumerate(SIDES):
                picked = [score for score, game in zip(scores, mine) if game['identity'] == IDENTITIES[index]]
                if picked:
                    by_side[side] = [_mean(picked)[0], len(picked)]
            print(f'   {first:8} {second:11} {mean:6.3f} {wide:6.3f}   {won:5} {lost:5} '
                  f'{2 * args.games - won - lost - cut - stuck - len(crashed):5} {cut:7} {stuck:5} {len(crashed):7} '
                  f'{sum(game["turns"] for game in games) / len(games):6.1f}   '
                  + '  '.join(f'{side} {value[0]:.3f} ({value[1]})' for side, value in by_side.items()))
            for seed, turn, error in crashed[:12]:
                print(f'{"":11}the engine came apart on the game of seed {seed} at turn {turn}: {error}')
            result['modes'][mode][f'{first}/{second}'] = {
                'share': round(mean, 4), 'interval': round(wide, 4), 'won': won, 'lost': lost,
                'drawn': 2 * args.games - won - lost - cut - stuck - len(crashed), 'cut_off': cut, 'stuck': stuck,
                'crashed': len(crashed), 'crashed_games': crashed,
                'mean_turns': round(sum(game['turns'] for game in games) / len(games), 1),
                'by_side': {side: [round(value[0], 4), value[1]] for side, value in by_side.items()}}
    if args.json:
        _write(args.json, result)
    return 0


def cmd_report(args) -> int:
    tree = Tree(args.tree, args.engine, args.data)
    modes = tree.mode_ids if args.mode == 'all' else (args.mode,)
    difficulties = DIFFICULTIES if args.difficulty == 'all' else (args.difficulty,)
    result = {'revision': _revision(tree.where), 'games': args.games, 'pool': args.pool, 'seed': args.seed, 'modes': {}}
    print(f'report: {_revision(tree.where)}; {args.games} games a mode and difficulty, pool {args.pool}, base seed {args.seed}')
    for mode in modes:
        scenarios = [tree.scenario(mode, index, args.seed, args.pool) for index in range(args.games)]
        result['modes'][mode] = {}
        for difficulty in difficulties:
            record = _summarise(_run(tree, None, [(scenario, (difficulty, difficulty), True) for scenario in scenarios], args.jobs))
            result['modes'][mode][difficulty] = record
            _print_report(mode, difficulty, record)
    if args.json:
        for mode in result['modes'].values():
            for record in mode.values():
                for name in ('action_ms', 'option_ms'):
                    record[name] = _spread(record[name])
        _write(args.json, result)
    return 0


def _print_report(mode: str, difficulty: str, record: dict) -> None:
    turns = record['turns'] or 1
    stuck = record['outcomes'].get('stuck', 0)
    crashed = len(record['crashed'])
    print(f'\n{mode}, every seat {difficulty}: {record["games"]} games, {record["mean_turns"]} turns a game; outcomes '
          f'{record["outcomes"]}; the engine refused what the computer chose {record["issues"]} times'
          + f'; {stuck} of them went on for ever and were cut off' * bool(stuck)
          + f'; {crashed} of them the engine came apart on' * bool(crashed))
    for seed, turn, error in record['crashed'][:12]:
        print(f'   the engine came apart on the game of seed {seed} at turn {turn}: {error}')
    print(f'   in its play phases: {_said(record["action_ms"])}; {record["ended"]} ended with nothing taken, '
          f'{record["nothing"]} with nothing to take')
    print(f'   answering prompts:  {_said(record["option_ms"])}')
    print(f'   {"kind of action":26} {"offered":>8} {"taken":>8} {"taken %":>8} {"taken a 1,000 turns":>19}')
    for kind, offered in sorted(record['offered'].items(), key=lambda item: (-item[1], item[0])):
        taken = record['taken'].get(kind, 0)
        print(f'   {kind:26} {offered:8} {taken:8} {taken / offered:7.1%} {taken * 1000 / turns:19.1f}' + ('' if taken else '   never'))
    print('   why it took what it took: ' + ', '.join(
        f'{why} {count}' for why, count in sorted(record['why'].items(), key=lambda item: (-item[1], item[0]))))
    print('   prompts by kind: ' + ', '.join(
        f'{kind} {count}' for kind, count in sorted(record['asked'].items(), key=lambda item: (-item[1], item[0]))))
    no_rule = [(name, count) for name, count in sorted(record['answered'].items(), key=lambda item: (-item[1], item[0]))
               if name.rsplit(':', 1)[-1] in NO_RULE]
    print('   answers with no rule of the computer\'s own: '
          + (', '.join(f'{name} {count}' for name, count in no_rule) or 'none'))


def cmd_bench(args) -> int:
    tree = Tree(args.tree, args.engine, args.data)
    print(f'bench: {_revision(tree.where)}; {args.games} games of five players a difficulty, pool all, every seat of one '
          f'difficulty, {args.jobs} processes')
    for difficulty in DIFFICULTIES:
        scenarios = [tree.scenario('five_player_identity', index, args.seed, 'all') for index in range(args.games)]
        record = _summarise(_run(tree, None, [(scenario, (difficulty, difficulty), True) for scenario in scenarios], args.jobs))
        print(f'   {difficulty:7} in its play phases {_said(record["action_ms"])}')
        print(f'   {"":7} answering prompts {_said(record["option_ms"])}')
    return 0


def _write(path: str, result: dict) -> None:
    Path(path).write_text(json.dumps(result, ensure_ascii=False, indent=1, sort_keys=True), encoding='utf-8')
    print(f'\nwritten to {path}')


def main(argv=None) -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument('--tree', default='.', help='the directory the packages are imported from')
    common.add_argument('--engine', default='pokeshark.engine')
    common.add_argument('--data', default='pokeshark.data')
    common.add_argument('--jobs', type=int, default=8, help='processes to play in at most (the machine is shared)')
    common.add_argument('--seed', type=int, default=DEFAULT_SEED, help='the base seed: game i is played from seed + i')
    common.add_argument('--json', default=None, help='write what was found to this file as well')
    parser = argparse.ArgumentParser(description='How well the computer plays: leagues, a report of what it does, and the time it takes.')
    commands = parser.add_subparsers(dest='command', required=True)
    league = commands.add_parser('league', parents=[common], help='the difficulties against each other, or against another tree, on paired games')
    league.add_argument('--mode', default='all', help='a mode of the rules, or all')
    league.add_argument('--pool', default='all', help='which heroes are drawn: standard, wild, all, or a pool of packs')
    league.add_argument('--games', type=int, default=200, help='scenarios a row (two games each)')
    league.add_argument('--against', default=None, help='a tree whose computer plays at every seat but the first')
    league.add_argument('--versus', default='hard', choices=DIFFICULTIES, help='the difficulty of that tree (hard)')
    report = commands.add_parser('report', parents=[common], help='what the computer does in games where every seat is of one difficulty')
    report.add_argument('--mode', default='all', help='a mode of the rules, or all')
    report.add_argument('--pool', default='all', help='which heroes are drawn: standard, wild, all, or a pool of packs')
    report.add_argument('--difficulty', default='all', help='simple, medium, hard or all')
    report.add_argument('--games', type=int, default=100, help='games a mode and difficulty')
    bench = commands.add_parser('bench', parents=[common], help='how long a decision takes')
    bench.add_argument('--games', type=int, default=60)
    args = parser.parse_args(argv)
    if args.jobs < 1:
        parser.error('--jobs is at least 1')
    if args.games < 1:
        parser.error('--games is at least 1')
    return {'league': cmd_league, 'report': cmd_report, 'bench': cmd_bench}[args.command](args)


if __name__ == '__main__':
    raise SystemExit(main())
