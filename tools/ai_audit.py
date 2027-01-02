"""The behaviour audit of the computer's play by the camps (量阵营的尺子; PENDING 147, rebuilt 2027-01-02).

The #82 round's probes were lost with their folder; this is the tool made of them anew, reading any tree as
``tools/ai_arena.py`` does.  Whether the computer plays BY THE CAMPS is this audit's to say, not the league's: the
league swaps one seat and says who is stronger; it cannot see the lord striking his own loyalist.

    python tools/ai_audit.py audit --tree . --games 40 --difficulty medium --seeds 60 --pool all --out audit.json
    python tools/ai_audit.py compare master.json changed.json

``audit`` plays all-computer five-player identity games and writes, beside every seat-naming choice of every seat,
the truth of the table and what the acting seat believed of the seats it named (``ai_beliefs`` off its own view, the
simple beliefs of the simple difficulty, the full inference of the others).  Each game's row holds the classified
acts -- a blow to a true ally, help to a true enemy -- and the beliefs that named them, and the summary holds the
rates per game, how surely a belief held against the truth, the camps' shares of the wins and the turns a game takes.

``compare`` reads two of those JSON files and prints each summary line beside the other's.  A change to
``ai_beliefs.py``, or to a rule that names a seat, is measured by this -- read docs/plans/AI_OPTIMIZATION.md first.
"""
from __future__ import annotations

import argparse
import importlib
import json
import sys
import time
from collections import Counter
from pathlib import Path

MODES = ('five_player_identity',)
DIFFICULTIES = ('simple', 'medium', 'hard')
BASE_SEED = 20261207
TURN_LIMIT = 300
LIMIT = 30.0
"""Seconds a game may take, as the league's cut-off is."""
TRUSTED = 0.5
"""A seat the acting seat's own belief put at TRUSTED or more on a side of its own is one it treated as a friend."""
SIDES = {'lord': 'lord', 'loyalist': 'lord', 'rebel': 'rebel', 'turncoat': 'turncoat'}
"""The camp of every role: the lord and his loyalist are one side."""
DAMAGE = {'sha', 'sha_fire', 'sha_thunder', 'duel', 'fire_attack', 'barbarians', 'arrows', 'lightning',
          'iron_chain', 'frost_sword_damage'}
HELP = {'tao', 'peach_garden'}


class Tree:
    """What this tool needs of a tree, under the same names whichever it is (as ``tools/corpus.py`` reads one)."""

    def __init__(self, tree: str, engine: str, data: str):
        root = Path(tree if tree != '' else '.').resolve()
        sys.path.insert(0, str(root))
        self.where = str(root)
        self.ai = importlib.import_module(f'{engine}.ai')
        gameplay, match = importlib.import_module(f'{engine}.gameplay'), importlib.import_module(f'{engine}.match')
        modes, heroes = importlib.import_module(f'{data}.modes'), importlib.import_module(f'{data}.heroes')
        beliefs = importlib.import_module(f'{engine}.ai_beliefs')
        stream = importlib.import_module(f'{engine}.random_stream')
        cards = importlib.import_module(f'{data}.cards')
        self.GameEngine, self.resolve_roster, self.create_match = gameplay.GameEngine, match.resolve_roster, match.create_match
        self.FixedSeedRandom, self.card_by_id = stream.FixedSeedRandom, cards.CARD_BY_ID
        self.Difficulty, self.Identity = modes.Difficulty, modes.Identity
        self.HERO_IDS = tuple(hero.hero_id for hero in getattr(heroes, 'STANDARD_HEROES', heroes.HEROES))
        self.WILD_HERO_IDS = tuple(hero.hero_id for hero in heroes.HEROES if hero.hero_id not in self.HERO_IDS)
        self.simple_beliefs = beliefs.simple_beliefs
        self.infer = beliefs.infer_public_identities
        self.beliefs_of = {'simple': self.simple_beliefs, 'medium': self.infer, 'hard': self.infer}

    def heroes_of_pool(self, pool: str) -> tuple[str, ...]:
        return self.WILD_HERO_IDS if pool != 'standard' else self.HERO_IDS


def side_of(role: str | None) -> str | None:
    return SIDES.get(role)


def scenario(tree: Tree, index: int, seed: int, pool: str) -> dict:
    heroes = tree.heroes_of_pool(pool)
    identities = (None, 'lord', 'loyalist', 'rebel', 'turncoat')
    return {'mode': 'five_player_identity', 'difficulty': None, 'seed': seed + index,
            'hero': heroes[(index * 7) % len(heroes)],
            'identity': identities[index % len(identities)], 'pool': 'all' if pool != 'standard' else 'standard'}


class Noting:
    """A policy with a notebook: beside every seat-naming choice, what the view believed of the seats it names."""

    def __init__(self, inner, seat: str, true_roles: dict[str, str], beliefs_of, note: list, tree: Tree):
        self.inner, self.seat = inner, seat
        self.true_roles, self.beliefs_of, self.note = true_roles, beliefs_of, note
        self.tree = tree
        self.count = 0

    def choose_action(self, view, actions):
        chosen = self.inner.choose_action(view, actions)
        self.count += 1
        beliefs = self.beliefs_of(view) if self.beliefs_of is not None else {}
        own_role = self.true_roles.get(self.seat)
        own_side = side_of(own_role)
        for action in actions:
            intent = getattr(action, 'intent', None)
            if intent is None:
                continue
            targets = tuple(getattr(intent, 'target_ids', ()) or ())
            if not targets:
                continue
            if getattr(intent, 'skill_id', None):
                kind = 'skill:' + intent.skill_id.rsplit('.', 1)[-1]
            else:
                feature = self.tree.ai._action_feature(action)
                if feature == 'other' and intent.card_id:
                    definition = self.tree.card_by_id.get(intent.card_id.removeprefix('card:'))
                    feature = definition.kind_id if definition is not None else 'other'
                kind = feature
            for target in targets:
                if target == self.seat:
                    continue
                true_role = self.true_roles.get(target)
                if true_role is None:
                    continue
                probs = (beliefs.get(target) or {})
                trusted = sum(p for role, p in probs.items() if side_of(role) == own_side)
                self.note.append({
                    'turn': view.turn if hasattr(view, 'turn') else None,
                    'seat': self.seat, 'side': own_side, 'kind': kind,
                    'target': target, 'true_role': true_role, 'true_side': side_of(true_role),
                    'use': DAMAGE.__contains__(kind) and 'damage' or (HELP.__contains__(kind) and 'help' or None),
                    'p_true': round(probs.get(true_role, 0.0), 4), 'p_own_side': round(trusted, 4),
                })
        return chosen

    def choose_option(self, view, request):
        return self.inner.choose_option(view, request)


def play_one(tree: Tree, setup: dict, difficulty: str) -> dict:
    """One all-computer game: the rows beside its seat-naming choices, and how it ended."""
    identity = tree.Identity(setup['identity']) if setup.get('identity') else None
    roster = tree.resolve_roster(mode_id=setup['mode'], player_hero_id=setup['hero'], seed=setup['seed'],
                                 player_identity=identity, difficulty=tree.Difficulty(difficulty),
                                 hero_pool=setup.get('pool', 'standard'))
    state = tree.create_match(roster, human_player_ids=frozenset())
    true_roles = {}
    for player in state.players:
        role = getattr(player, 'identity', None)
        true_roles[player.player_id] = getattr(role, 'value', role) if role is not None else None
    policies, notes = {}, []
    for player in state.players:
        policies[player.player_id] = Noting(
            tree.ai.StrategicAI(difficulty=tree.Difficulty(difficulty),
                                personality=tree.ai.make_personality_profile(player.hero_id, setup['seed'])),
            player.player_id, true_roles, tree.beliefs_of.get(difficulty), notes, tree)
    engine = tree.GameEngine(state, ai_by_player=policies, auto_turn_limit=TURN_LIMIT)
    started = time.perf_counter()
    end = 'normal'
    try:
        engine.start()
        while not engine.finished and engine.spectator_waiting:
            if time.perf_counter() - started > LIMIT:
                end = 'cut off'
                break
            engine.continue_spectator(fast_forward=True)
    except Exception as error:                     # the audit says so and goes on, as the league does
        end = f'crashed: {type(error).__name__}'
    wins = Counter()
    for player in state.players:
        if engine.player_outcome in ('win', 'unfinished') and player.alive:
            wins[true_roles.get(player.player_id)] += 1
    return {'seed': setup['seed'], 'hero': setup['hero'], 'identity': setup.get('identity'),
            'turns': state.turn_number, 'end': end, 'outcome': engine.player_outcome or 'unfinished',
            'true_roles': true_roles, 'acts': notes,
            'winners': dict(wins)}


def summarise(games: list[dict]) -> dict:
    """The rates the next change to the camps is read against, one line each."""
    acts = [act for game in games for act in game['acts']]
    done = [game for game in games if game['end'] == 'normal']
    blows = [act for act in acts if act['use'] == 'damage']
    helps = [act for act in acts if act['use'] == 'help']
    named = [act for act in acts if act['p_true'] is not None and act['true_side'] is not None]
    return {
        'games': len(games), 'done': len(done), 'turns': round(sum(g['turns'] for g in done) / max(len(done), 1), 2),
        'blows': len(blows),
        'blows_at_true_allies': sum(1 for a in blows if a['true_side'] == a['side']),
        'blows_at_trusted_allies': sum(1 for a in blows
                                       if a['true_side'] == a['side'] and a['p_own_side'] >= TRUSTED),
        'helps_to_true_enemies': sum(1 for a in helps if a['true_side'] != a['side']),
        'helps_to_trusted_enemies': sum(1 for a in helps
                                        if a['true_side'] != a['side'] and a['p_own_side'] >= TRUSTED),
        'belief_accuracy': round(sum(a['p_true'] for a in named) / max(len(named), 1), 4),
        'named_acts': len(named),
    }


def cmd_audit(args) -> int:
    tree = Tree(args.tree, args.engine, args.data)
    games = []
    started = time.perf_counter()
    first, shard = (int(part) for part in args.shard.split('/'))
    for index in range(first, args.games, shard):
        setup = scenario(tree, index, args.base_seed, args.pool)
        game = play_one(tree, setup, args.difficulty)
        games.append(game)
        print(f"{setup['mode']}/{args.difficulty}/{setup['seed']}: {game['outcome']} in {game['turns']} turns "
              f"({game['end']}, {len(game['acts'])} named acts)", flush=True)
    out = {'difficulty': args.difficulty, 'pool': args.pool, 'games': games, 'summary': summarise(games)}
    if args.out:
        Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print('summary:', json.dumps(out['summary'], ensure_ascii=False))
    print(f"{time.perf_counter() - started:.1f} s")
    return 0


def cmd_compare(args) -> int:
    before = json.loads(Path(args.before).read_text(encoding='utf-8'))['summary']
    after = json.loads(Path(args.after).read_text(encoding='utf-8'))['summary']
    for name in before:
        first, second = before.get(name), after.get(name)
        print(f"  {name}: {first} -> {second}" + (f"  ({second - first:+.4f})" if isinstance(first, (int, float)) else ""))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest='command', required=True)

    def with_tree(one):
        one.add_argument('--tree', default='.')
        one.add_argument('--engine', default='pokeshark.engine')
        one.add_argument('--data', default='pokeshark.data')
        return one

    audit = with_tree(commands.add_parser('audit', help='play all-computer games, note the camps beside every choice'))
    audit.add_argument('--games', type=int, default=40)
    audit.add_argument('--shard', default='0/1')
    audit.add_argument('--first', type=int, default=0)
    audit.add_argument('--difficulty', default='medium', choices=DIFFICULTIES)
    audit.add_argument('--base-seed', type=int, default=BASE_SEED)
    audit.add_argument('--pool', default='all')
    audit.add_argument('--out', default='')

    compare = commands.add_parser('compare', help='two audit files, line beside line')
    compare.add_argument('before')
    compare.add_argument('after')

    args = parser.parse_args(argv)
    return {'audit': cmd_audit, 'compare': cmd_compare}[args.command](args)


if __name__ == '__main__':
    raise SystemExit(main())
