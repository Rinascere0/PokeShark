from __future__ import annotations


import unittest


from tests.test_stage2_rules import make_engine, put_hand, put_equipment, set_hero
from pokeshark.engine.ai import make_ai_policies, _hard_action_utility, _lookahead, infer_public_identities, _card_value
from pokeshark.engine.ai_cards import card_score
from pokeshark.engine.state import Visibility
from pokeshark.engine.actions import ActionIntent, DecisionRequest, ChoiceOption, GameAction
from pokeshark.data.modes import Difficulty


class HardBoardTests(unittest.TestCase):
    def scene(self, hero='caocao'):
        engine = make_engine('duel', hero)
        for cid in tuple(engine._zone('P1.hand').card_ids):
            engine._move(cid, 'draw_pile', owner_id=None, controller_id=None, visibility=Visibility.HIDDEN)
        policy = make_ai_policies(engine.state.players, seed=3, difficulty=Difficulty.HARD)['P1']
        return engine, policy

    def utility(self, engine, chosen):
        view = engine.observation_for('P1')
        actions = engine.available_actions('P1')
        return _hard_action_utility(view, chosen, actions, infer_public_identities(view))[0]

    def wild(self, skill_id, card, *targets, cost=()):
        """A skill of the wild kingdom's action as the engine offers it (``yingxi`` is one whose own worth says it is
        a blow): what it spends in ``cost_card_ids``."""
        return GameAction(":".join(["skill", skill_id, *(c.removeprefix('card:') for c in (card,) if c), *targets]),
                          skill_id, ActionIntent('P1', skill_id=skill_id, card_id=card,
                                                 cost_card_ids=tuple(cost), target_ids=targets))

    def test_black_kill_is_declined_against_renwang(self):
        engine, policy = self.scene()
        put_equipment(engine, 'AI1', 'renwang_shield')
        black = put_hand(engine, 'P1', 'sha', suit='spades')
        attack = next(a for a in engine.available_actions('P1') if a.intent.card_id == black)
        self.assertIsNone(policy.choose_action(engine.observation_for('P1'), (attack,)))

    def test_qinggang_is_equipped_before_blocked_black_kill(self):
        engine, policy = self.scene()
        put_equipment(engine, 'AI1', 'renwang_shield')
        put_hand(engine, 'P1', 'sha', suit='spades')
        weapon = put_hand(engine, 'P1', 'qinggang_sword')
        chosen = policy.choose_action(engine.observation_for('P1'), engine.available_actions('P1'))
        self.assertEqual(chosen.intent.card_id, weapon)

    def test_removal_is_preferred_before_blocked_attack(self):
        engine, policy = self.scene()
        put_equipment(engine, 'AI1', 'renwang_shield')
        put_hand(engine, 'P1', 'sha', suit='spades')
        trick = put_hand(engine, 'P1', 'dismantle')
        chosen = policy.choose_action(engine.observation_for('P1'), engine.available_actions('P1'))
        self.assertEqual(chosen.intent.card_id, trick)

    def test_the_trick_that_brokes_a_defence_is_worth_its_place_only_before_a_kill_that_follows(self):
        # the 八卦阵 would judge half the 杀 away: the 过河拆桥 goes first (48), though the 杀 alone is worth more here
        engine, policy = self.scene()
        put_equipment(engine, 'AI1', 'bagua_formation')
        kill = put_hand(engine, 'P1', 'sha', suit='hearts')
        dismantle = put_hand(engine, 'P1', 'dismantle')
        chosen = policy.choose_action(engine.observation_for('P1'), engine.available_actions('P1'))
        self.assertEqual(chosen.intent.card_id, dismantle)
        view = engine.observation_for('P1')
        beliefs, actions = infer_public_identities(view), engine.available_actions('P1')
        self.assertEqual(_hard_action_utility(view, next(a for a in actions if a.intent.card_id == dismantle), actions, beliefs),
                         (48, 'remove_defence_before_attack'))
        self.assertEqual(_hard_action_utility(view, next(a for a in actions if a.intent.card_id == kill), actions, beliefs),
                         (0, None))
        # and nothing of it where no blow follows in the hand, nor where nothing stands in the way of the blow
        engine, _ = self.scene()
        put_equipment(engine, 'AI1', 'bagua_formation')
        trick = put_hand(engine, 'P1', 'dismantle')
        view = engine.observation_for('P1')
        self.assertEqual(_hard_action_utility(view, next(a for a in engine.available_actions('P1')
                                                         if a.intent.card_id == trick),
                                               engine.available_actions('P1'), infer_public_identities(view)), (0, None))
        engine, _ = self.scene()
        kill = put_hand(engine, 'P1', 'sha', suit='hearts')
        trick = put_hand(engine, 'P1', 'dismantle')
        view = engine.observation_for('P1')
        self.assertEqual(_hard_action_utility(view, next(a for a in engine.available_actions('P1')
                                                         if a.intent.card_id == trick),
                                               engine.available_actions('P1'), infer_public_identities(view)), (0, None))

    def test_the_sword_is_worth_its_place_where_a_blocked_blow_waits(self):
        # the 青釭剑 goes on before the red 杀 is spent (60): the black one waits for it, and the red one kills the
        # better for the sword being on already
        engine, policy = self.scene()
        put_equipment(engine, 'AI1', 'renwang_shield')
        black = put_hand(engine, 'P1', 'sha', suit='spades')
        red = put_hand(engine, 'P1', 'sha', suit='hearts')
        sword = put_hand(engine, 'P1', 'qinggang_sword')
        chosen = policy.choose_action(engine.observation_for('P1'), engine.available_actions('P1'))
        self.assertEqual(chosen.intent.card_id, sword)
        view = engine.observation_for('P1')
        self.assertEqual(_hard_action_utility(view, chosen, engine.available_actions('P1'), infer_public_identities(view)),
                         (60, 'equip_armour_bypass_first'))
        # and nothing of it where no black blow waits: the red one is spent before the sword goes on
        engine, policy = self.scene()
        put_equipment(engine, 'AI1', 'renwang_shield')
        for _ in range(2):
            cid = engine._zone('AI1.hand').card_ids[0]
            engine._move(cid, 'draw_pile', owner_id=None, controller_id=None, visibility=Visibility.HIDDEN)
        put_hand(engine, 'P1', 'sha', suit='hearts')
        sword = put_hand(engine, 'P1', 'qinggang_sword')
        chosen = policy.choose_action(engine.observation_for('P1'), engine.available_actions('P1'))
        self.assertNotEqual(chosen.intent.card_id, sword)

    def test_drawing_is_worth_its_place_before_spending(self):
        # 无中生有 before the 决斗 (20): what it brings may change what the duel is worth, and two cards not seen are
        # worth more than the tie the two score here
        engine, policy = self.scene()
        draw = put_hand(engine, 'P1', 'draw_two')
        duel = put_hand(engine, 'P1', 'duel')
        put_hand(engine, 'P1', 'sha')
        put_hand(engine, 'P1', 'sha')
        chosen = policy.choose_action(engine.observation_for('P1'), engine.available_actions('P1'))
        self.assertEqual(chosen.intent.card_id, draw)
        view = engine.observation_for('P1')
        beliefs, actions = infer_public_identities(view), engine.available_actions('P1')
        self.assertEqual(_hard_action_utility(view, next(a for a in actions if a.intent.card_id == draw), actions, beliefs),
                         (20, 'draw_before_commit'))
        self.assertEqual(_hard_action_utility(view, next(a for a in actions if a.intent.card_id == duel), actions, beliefs),
                         (0, None))

    def test_the_guards_of_a_skill_s_attack_are_the_hard_layer_s_own(self):
        # a skill of the wild kingdom says its own worth, which knows no armour and no sides: the hard layer's guards
        # stop it where the card's own worth stops a card (``ai_cards.kill_value``).  Two cards at once cost what they
        # are worth kept
        engine, _ = self.scene()
        put_equipment(engine, 'AI1', 'renwang_shield')
        black = put_hand(engine, 'P1', 'sha', suit='spades')
        red = put_hand(engine, 'P1', 'sha', suit='hearts')
        spare = put_hand(engine, 'P1', 'shan')
        view = engine.observation_for('P1')
        beliefs, actions = infer_public_identities(view), engine.available_actions('P1')
        self.assertEqual(_hard_action_utility(view, self.wild('yingxi', black, 'AI1'), actions, beliefs),
                         (-1000, 'known_ineffective_attack'))
        self.assertEqual(_hard_action_utility(view, self.wild('yingxi', red, 'AI1'), actions, beliefs), (0, None))
        self.assertEqual(_hard_action_utility(view, self.wild('yingxi', red, 'AI1', cost=(spare,)), actions, beliefs),
                         (-17, 'multi_card_opportunity_cost'))
        # a seat believed on the computer's side is not struck by a skill whose own worth knows no sides
        engine = make_engine('five_player_identity', 'caocao')
        for player, role in zip(engine.state.players, ('lord', 'loyalist', 'rebel', 'rebel', 'turncoat')):
            player.identity = role
            player.identity_public = True
        red = put_hand(engine, 'P1', 'sha', suit='hearts')
        view = engine.observation_for('P1')
        beliefs = {**infer_public_identities(view), 'AI4': {'loyalist': 0.7, 'rebel': 0.3}}
        self.assertEqual(_hard_action_utility(view, self.wild('yingxi', red, 'AI4'), engine.available_actions('P1'), beliefs),
                         (-1000, 'avoid_team_damage'))
        beliefs = {**infer_public_identities(view), 'AI4': {'rebel': 0.7, 'loyalist': 0.3}}
        self.assertEqual(_hard_action_utility(view, self.wild('yingxi', red, 'AI4'), engine.available_actions('P1'), beliefs)[0], 0)
        # and only surely: a seat believed on the side by three in five is struck
        beliefs = {**infer_public_identities(view), 'AI4': {'loyalist': 0.6, 'rebel': 0.4}}
        self.assertEqual(_hard_action_utility(view, self.wild('yingxi', red, 'AI4'), engine.available_actions('P1'), beliefs)[0], 0)
        # a 刚烈 may take the computer's last vigour back: the wound's price is paid by the card's own worth, and what
        # is left is that it may kill
        set_hero(engine, 'AI1', 'xiahoudun')
        engine._player('AI1').identity = 'rebel'
        engine._player('AI1').identity_public = True
        for hp, utility in ((2, (0, None)), (1, (-33, 'retaliation_may_kill'))):
            engine._player('P1').hp = hp
            view = engine.observation_for('P1')
            self.assertEqual(_hard_action_utility(view, self.wild('yingxi', red, 'AI1'),
                                                  engine.available_actions('P1'), infer_public_identities(view)), utility)
        # and nothing of it where the seat has no skill that strikes back
        set_hero(engine, 'AI1', 'caocao')
        engine._player('P1').hp = 1
        view = engine.observation_for('P1')
        self.assertEqual(_hard_action_utility(view, self.wild('yingxi', red, 'AI1'),
                                              engine.available_actions('P1'), infer_public_identities(view)), (0, None))

    def test_rende_gives_to_a_seat_on_its_side_only(self):
        engine = make_engine('five_player_identity', 'liubei')
        for player, role in zip(engine.state.players, ('lord', 'loyalist', 'rebel', 'rebel', 'turncoat')):
            player.identity = role
            player.identity_public = True
        card = put_hand(engine, 'P1', 'sha', suit='hearts')
        view = engine.observation_for('P1')
        beliefs = {**infer_public_identities(view), 'AI1': {'loyalist': 1.0}, 'AI2': {'rebel': 1.0}}
        self.assertEqual(_hard_action_utility(view, self.wild('rende', card, 'AI1'), engine.available_actions('P1'), beliefs),
                         (30, 'team_transfer_value'))
        self.assertEqual(_hard_action_utility(view, self.wild('rende', card, 'AI2'), engine.available_actions('P1'), beliefs),
                         (-30, 'team_transfer_value'))
        # and a seat believed exactly half on each side is on its side here: half of what the heal is worth, by how
        # surely it is on the side
        beliefs = {**infer_public_identities(view), 'AI1': {'loyalist': 0.5, 'rebel': 0.5}}
        self.assertEqual(_hard_action_utility(view, self.wild('rende', card, 'AI1'), engine.available_actions('P1'), beliefs)[0], 15)

    def test_every_kind_of_blow_is_weighed_by_the_chance_it_lands(self):
        # the 杀 of the hand, what 武圣 and 龙胆 lend, the spear's two cards, 铁骑 -- each is a blow at the seat it names
        engine, _ = self.scene()
        for _ in range(2):
            cid = engine._zone('AI1.hand').card_ids[0]
            engine._move(cid, 'draw_pile', owner_id=None, controller_id=None, visibility=Visibility.HIDDEN)
        red = put_hand(engine, 'P1', 'sha', suit='hearts')
        flash = put_hand(engine, 'P1', 'shan')
        peach = put_hand(engine, 'P1', 'tao', suit='hearts')
        other = put_hand(engine, 'P1', 'shan')
        view = engine.observation_for('P1')
        beliefs = infer_public_identities(view)
        weighed = (-18, "by_the_chance_the_blow_lands")       # 65 * ((1 - 24/160) ** 2 - 1): a 闪 is 24 of the 160
        self.assertEqual(_lookahead(view, self.wild('wusheng', peach, 'AI1', cost=(peach,)), 65, beliefs), weighed)
        self.assertEqual(_lookahead(view, self.wild('longdan', flash, 'AI1', cost=(flash,)), 65, beliefs), weighed)
        self.assertEqual(_lookahead(view, self.wild('serpent_spear', None, 'AI1', cost=(flash, other)), 65, beliefs), weighed)
        self.assertEqual(_lookahead(view, self.wild('tieji', red, 'AI1'), 65, beliefs), weighed)
        attack = next(a for a in engine.available_actions('P1') if a.intent.card_id == red)
        self.assertEqual(_lookahead(view, attack, 65, beliefs), weighed)

    def test_the_duel_is_weighed_by_the_cards_the_two_hold_in_one_place(self):
        # ``_duel_score`` (``ai_cards``, every difficulty) weighs the 杀 the computer holds against the cards the seat
        # named holds.  The hard layer adds nothing of it -- until #32 it counted the kills a second time on top
        engine, _ = self.scene()
        engine._player('P1').hp = 1
        duel = put_hand(engine, 'P1', 'duel')
        chosen = next(a for a in engine.available_actions('P1') if a.intent.card_id == duel)
        view = engine.observation_for('P1')
        self.assertEqual(_hard_action_utility(view, chosen, engine.available_actions('P1'), infer_public_identities(view)), (0, None))
        self.assertEqual(card_score(view, chosen, infer_public_identities(view)), -10)     # two kills in ten: not played at one vigour
        put_hand(engine, 'P1', 'sha')
        put_hand(engine, 'P1', 'sha')
        view = engine.observation_for('P1')
        self.assertEqual(_hard_action_utility(view, chosen, engine.available_actions('P1'), infer_public_identities(view))[0], 0)
        self.assertEqual(card_score(view, chosen, infer_public_identities(view)), 86)      # nine in ten: played

    def test_an_attack_is_weighed_by_the_chance_it_lands_and_a_duel_is_not(self):
        # 目标有没有闪 (since #32): the middle and the hard computer weigh an attack by the chance the seat it names
        # holds no 闪 -- a 杀 at an empty hand lands always, at a hand of two about three times in four, of four about
        # half the time.  The 八卦阵 is the card's own worth to mind; a duel weighs the cards the two hold by itself
        engine, _ = self.scene()
        red = put_hand(engine, 'P1', 'sha', suit='hearts')
        duel = put_hand(engine, 'P1', 'duel')
        attack = next(a for a in engine.available_actions('P1') if a.intent.card_id == red)
        chosen = next(a for a in engine.available_actions('P1') if a.intent.card_id == duel)
        view = engine.observation_for('P1')
        beliefs = infer_public_identities(view)
        self.assertEqual(_lookahead(view, chosen, 65, beliefs), (0, None))                 # a duel is not weighed here
        self.assertEqual(_lookahead(view, attack, 0, beliefs), (0, None))                  # nothing to weigh
        self.assertEqual(_lookahead(view, attack, -10, beliefs), (0, None))                # nor a declined blow
        for _ in range(4):
            cid = engine._zone('AI1.hand').card_ids[0]
            engine._move(cid, 'draw_pile', owner_id=None, controller_id=None, visibility=Visibility.HIDDEN)
        view = engine.observation_for('P1')
        self.assertEqual(_lookahead(view, attack, 65, infer_public_identities(view)), (0, None))   # an empty hand: always lands
        put_hand(engine, 'AI1', 'shan')
        put_hand(engine, 'AI1', 'shan')
        view = engine.observation_for('P1')
        self.assertEqual(_lookahead(view, attack, 65, infer_public_identities(view)), (-18, "by_the_chance_the_blow_lands"))
        put_hand(engine, 'AI1', 'shan')
        put_hand(engine, 'AI1', 'shan')
        view = engine.observation_for('P1')
        self.assertEqual(_lookahead(view, attack, 65, infer_public_identities(view)), (-31, "by_the_chance_the_blow_lands"))

    def test_low_hp_wusheng_preserves_peach_material(self):
        engine, _ = self.scene('guanyu')
        peach = put_hand(engine, 'P1', 'tao')
        chosen = next(a for a in engine.available_actions('P1') if a.intent.skill_id == 'wusheng' and peach in a.intent.cost_card_ids)
        engine._player('P1').hp = 3
        healthy = self.utility(engine, chosen)
        engine._player('P1').hp = 2
        self.assertLessEqual(self.utility(engine, chosen), healthy - 65)
        view = engine.observation_for('P1')
        self.assertEqual(_hard_action_utility(view, chosen, engine.available_actions('P1'), infer_public_identities(view))[1],
                         'preserve_recovery')

    def test_last_flash_conversion_retains_defence_at_low_hp(self):
        engine, _ = self.scene('zhaoyun')
        flash = put_hand(engine, 'P1', 'shan')
        chosen = next(a for a in engine.available_actions('P1') if a.intent.skill_id == 'longdan' and flash in a.intent.cost_card_ids)
        engine._player('P1').hp = 3
        healthy = self.utility(engine, chosen)
        engine._player('P1').hp = 2
        self.assertLessEqual(self.utility(engine, chosen), healthy - 26)
        view = engine.observation_for('P1')
        self.assertEqual(_hard_action_utility(view, chosen, engine.available_actions('P1'), infer_public_identities(view))[1],
                         'preserve_last_defence')

    def test_real_card_costs_preserve_recovery_and_defence(self):
        engine, _ = self.scene()
        values = {kind: _card_value(put_hand(engine, 'P1', kind)) for kind in ('tao', 'shan', 'sha', 'negate')}
        self.assertGreater(values['tao'], values['shan'])
        self.assertGreater(values['shan'], values['sha'])
        self.assertGreater(values['sha'], values['negate'])

    def test_nullification_accounts_for_target_and_chain_parity(self):
        # both seats are down to one vigour and wear an armour, and the other holds a card: every trick here takes or
        # gives more on that seat than the 无懈可击 is worth kept.  Since #30 every difficulty goes by that worth
        # (engine/ai_answers.py); until then the hard computer went by tables of tricks that hurt and tricks that do
        # good, and counter to a 五谷丰登 on the other side whatever the card was worth
        engine, policy = self.scene()
        counter = put_hand(engine, 'P1', 'negate')
        put_equipment(engine, 'P1', 'bagua_formation')
        put_equipment(engine, 'AI1', 'bagua_formation')
        put_hand(engine, 'AI1', 'sha')
        engine._player('P1').hp = 1
        engine._player('AI1').hp = 1
        view = engine.observation_for('P1')
        for kind in ('steal', 'dismantle', 'arrows', 'lightning', 'draw_two', 'peach_garden'):
            harmful = kind in ('steal', 'dismantle', 'arrows', 'lightning')
            for target in ('P1', 'AI1'):
                for cancelled in (False, True):
                    with self.subTest(kind=kind, target=target, cancelled=cancelled):
                        request = DecisionRequest('nullification', 'P1', '', '', (
                            ChoiceOption('pass', '放弃', 'pass'),
                            ChoiceOption('counter', '无懈', 'negate', counter),
                        ), context=(('target_id', target), ('trick_kind_id', kind), ('cancelled', cancelled)))
                        desired = (target == 'P1') if harmful else (target != 'P1')
                        self.assertEqual(policy.choose_option(view, request), 'counter' if desired != cancelled else 'pass')

    def test_hard_rescues_public_teammate_not_opponent(self):
        engine = make_engine('two_heroes')
        engine.state.current_player_id = 'AI1'
        policy = make_ai_policies(engine.state.players, seed=3, difficulty=Difficulty.HARD)['AI1']
        peach = put_hand(engine, 'AI1', 'tao')
        for target, expected in (('AI2', 'heal'), ('P1', 'pass')):
            engine._player(target).hp = 0
            view = engine.observation_for('AI1')
            request = DecisionRequest('rescue', 'AI1', '', '', (
                ChoiceOption('pass', '放弃', 'pass'), ChoiceOption('heal', '桃', 'peach', peach),
            ), context=(('target_id', target),))
            self.assertEqual(policy.choose_option(view, request), expected)


if __name__ == '__main__':
    unittest.main()