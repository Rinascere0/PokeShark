"""What a skill has to hand.  ``SkillRules`` inherits this mixin, so every method here is a method of the engine.

A skill says what it does with these words of the rules' language -- who is there, what a card is, taking a card of
another player, a contest of cards (拼点), laying a card over a card -- and never moves a card or changes a number
by itself: what is done here goes the way the engine does it, so the other skills hear of it.

Nothing here reads a word of a language: cards and players are asked for by what they are.  The Chinese in this
module is what the rules say in their log and in their prompts.
"""

from __future__ import annotations

from collections.abc import Generator
from typing import Any

from pokeshark.data.cards import CARD_BY_ID, CARD_KIND_BY_ID, is_kill_kind
from pokeshark.data.marks import PILES
from pokeshark.engine.environment import LOCAL_KINDS, SINGLE_TRICKS, SUBSTITUTE
from pokeshark.engine.actions import ChoiceOption
from pokeshark.engine.skills.base import SKILLS, Skill
from pokeshark.engine.state import Visibility, pile_zones

ARMOUR_CAP = 5
"""The most armour a player may hold (the draft's 护甲: damage takes it before the vigour)."""

IMMEDIATE_TRICKS = ("duel", "dismantle", "steal", "draw_two", "borrow_sword", "barbarians", "arrows", "peach_garden",
                    "harvest", "negate", "fire_attack", "iron_chain")
"""The tricks that are not delayed (恶作: a red basic card as any of them).  火攻 and 铁索连环 are among them since
2026-12-24 (PENDING 125: the 军争 tricks came after the list, and 恶作 could be neither); 兵粮寸断 is delayed and is
not.  A trick of the list that names seats names one, 铁索连环 one or two (the 段 of 恶作 asks its second seat in a
place of its own: the most a place takes is one number for the page, whatever way the 段 went)."""

AIMED_TRICKS = ("duel", "dismantle", "steal", "indulgence", "bingliang", "fire_attack", "iron_chain", "heal_bell")
"""The cards that name whom they are used at, as a card of the hand used as it is (``usable_now``,
``ask_card_targets``: 预知's, 不眠's and 动指's "use it at once"): one seat each here but 铁索连环, which names
one or two (``seats_at_most``; the 军争 kinds since 2026-12-23), and 治愈铃声 (a trick since 2027-01-03, the pack
万象天境: whom it may be used at is the engine's to say).  重铸 is not using the card, and is not offered
where a skill has it used at once: it stays the play phase's own."""


def seats_at_most(kind_id: str) -> int:
    """How many seats a card names at the most where a skill has the player use it at once as it is
    (``ask_card_targets``, and 不眠's 段): 铁索连环 one or two -- the 军争 rules, as the play phase has it
    (``gameplay.is_legal_intent``: 1 <= the seats named <= 2) --, one for every other card that names whom it is
    used at (2026-12-24, the user's word: 使用应该是选择一名/两名角色)."""
    return 2 if kind_id == "iron_chain" else 1

AREAS = ("hand", "equipment", "judgement", "pile")
"""The areas of a player a card can be taken from (``take``): its hand (hidden), its equipment, its judgement area
and the piles over its card."""

AnyGen = Generator[Any, Any, Any]


class SkillKit:
    """Mixed into ``GameEngine`` (through ``SkillRules``).  Written ``self``-less of the skills: a skill is given
    the engine as ``g``."""

    # -- who and what is there -----------------------------------------------------------------------------------

    def alive(self, player_id: str | None) -> bool:
        return player_id is not None and self._player(player_id).alive

    def hp_of(self, player_id: str) -> int:
        return self._player(player_id).hp

    def max_hp_of(self, player_id: str) -> int:
        return self._player(player_id).max_hp

    def name(self, player_id: str | None) -> str:
        """The hero's name as the log writes it (``'无来源'`` for nobody's)."""
        return self._hero_name(self._player(player_id)) if player_id else "无来源"

    def seats(self, start_id: str | None = None, *, others_of: str | None = None) -> tuple[str, ...]:
        """The players alive, in turn order from ``start_id`` (from whose turn it is by default), without
        ``others_of`` where it is said."""
        start = start_id or self.state.current_player_id or self.state.players[0].player_id
        return tuple(player.player_id for player in self._clockwise_order(start)
                     if player.alive and player.player_id != others_of)

    def set_drunk(self, player_id: str) -> None:
        """The 酒 its hero drinks by a skill's hand (颊囊's delayed one, 2026-12-24, the user's word: 酒的持续时间只有
        当回合，效果为当回合伤害+1): the next 杀 of this turn deals one more, and what is left of it goes with the
        turn, as of a 酒 drunk now."""
        self._drunk.add(player_id)

    def spend_jiu(self, player_id: str) -> None:
        """The once-a-play-phase count of the 酒 is spent by what a skill had its hero use (颊囊's delayed one: the
        draft v0.8.3's 该牌按已使用计，次数照常 -- the card is made void as it was committed, and the engine keeps
        its counts after that, 2026-12-24)."""
        self._jiu_used[player_id] = self._play_serial

    def answered_card(self) -> str | None:
        """The card a player is being asked to answer now (the 杀, the trick), where there is one."""
        return self._answer_to

    def whose_turn(self) -> str | None:
        return self.state.current_player_id

    def in_own_turn(self, player_id: str) -> bool:
        return self.state.current_player_id == player_id

    def hand(self, player_id: str) -> tuple[str, ...]:
        """The cards of the player's hand but the one marked 切裂.  A marked card stays with its holder while it
        lives and is offered nowhere, to its holder or to another: so every skill that has a player name, pay,
        throw away, give, show or lose a card of its hand, or count the cards it has to act with, reads it here
        and does not see that one.  ``held`` is the whole hand, where a card is only shown or counted."""
        return self._free_hand(player_id)

    def held(self, player_id: str) -> tuple[str, ...]:
        """Every card of the player's hand, the one marked 切裂 among them."""
        return tuple(self._zone(self._player(player_id).hand_zone_id).card_ids)

    def equipment(self, player_id: str) -> tuple[str, ...]:
        """The cards of the player's equipment area but the one marked 切裂 (as ``hand``)."""
        return self._free_equipment(player_id)

    def armour(self, player_id: str) -> str | None:
        """The card of the player's armour, or None (one marked 切裂 is none: it does nothing)."""
        return next((card_id for card_id in self.equipment(player_id)
                     if self.card_subtype(card_id) == "armor" and not self.is_cut(player_id, card_id)), None)

    def ignores_armour(self, player_id: str) -> bool:
        """Whether the player's 杀 takes no notice of armour: their own 青釭剑, or one lent to them (欺诈)."""
        return (self.weapon(player_id) == "qinggang_sword" or self._lent.get(player_id) == "qinggang_sword")

    def round_number(self) -> int:
        """Which round the game is in: one cycle of the fixed seating, normal turns only (an extra turn does not
        advance it).  A skill counts 每轮限 N 次 by it."""
        return self.state.round_number

    def judgement_cards(self, player_id: str) -> tuple[str, ...]:
        return tuple(self._zone(self._player(player_id).judgment_zone_id).card_ids)

    def used_any_card(self, player_id: str) -> bool:
        """Whether the player used or played a card in the turn going on."""
        return player_id in self._used_any

    def times_played_kill(self, player_id: str) -> int:
        return self._kill_uses.get(player_id, 0)

    def is_kill_target(self, player_id: str, target_id: str, card_id: str | None = None) -> bool:
        """Whether the player may use a 杀 at the target now (how far its reach is, who cannot be named)."""
        return target_id in self.kill_targets(player_id, cost_card_ids=(card_id,) if card_id else ())

    def in_attack_range(self, player_id: str, target_id: str, card_id: str | None = None) -> bool:
        return self.is_kill_target(player_id, target_id, card_id)

    def card_is(self, player_id: str, card_id: str) -> str:
        """What the card is when the player uses it: the kind it has, or what a skill makes every such card of
        its hand (全力: a card that deals damage is a 杀)."""
        kind_id = self.card_kind(card_id)
        if self.hooked("card_is"):
            return str(self.modify("card_is", kind_id, player=player_id, card=card_id))
        return kind_id

    def card_uses_as(self, player_id: str, card_id: str) -> tuple[tuple[str, Skill], ...]:
        """The other kinds the player may use the card as, where a skill of its lets it: each with that skill."""
        found: list[tuple[str, Skill]] = []
        if not self.let_use_as(player_id):
            return ()
        for skill_id in self.skills_of(player_id):
            skill = SKILLS.get(skill_id)
            if skill is None or type(skill).uses_as is Skill.uses_as:
                continue
            for kind_id in skill.uses_as(self, player_id, card_id):
                if kind_id != self.card_kind(card_id) and all(kind_id != had for had, _ in found):
                    found.append((kind_id, skill))
        return tuple(found)

    def usable_now(self, player_id: str, card_id: str, *, as_kind: str | None = None) -> bool:
        """Whether the player could use the card now, in its play phase: a 杀 while it may and someone is in reach,
        a 桃 while it is wounded, a trick while there is whom it may name, what needs no one -- never a card that
        only answers (闪, 无懈可击).  An environment card while it may be set where it would go (a weather and a
        terrain of a name that does not stand, a hazard and an aura at someone), and the tricks of the
        pack while there is what they do (万象天境)."""
        kind_id = as_kind or self.card_is(player_id, card_id)
        player = self._player(player_id)
        if self.is_cut(player_id, card_id):
            return False             # marked 切裂: its holder cannot use it while it lives (the play phase leaves it out too)
        if is_kill_kind(kind_id):
            return self._can_use_kill(player_id) and bool(self.card_targets(player_id, kind_id, card_id))
        if kind_id == "tao":
            return player.hp < player.max_hp
        if kind_id == "jiu":
            return not self._jiu_spent(player_id)             # once a play phase
        if kind_id in AIMED_TRICKS:
            return bool(self.card_targets(player_id, kind_id, card_id))
        if kind_id == "borrow_sword":
            return any(target.player_id != player_id and self._weapon_ids(target.player_id)
                       and self._borrow_sword_targets(target.player_id, player_id) for target in self.live_players())
        if kind_id == "lightning":
            return not self._has_same_delayed(player_id, "lightning")
        if self.environment_on():
            if self.card_category(card_id) == "environment":
                # a hazard and an aura name someone: they may be used while there is whom they may stand over
                # (the play phase's actions are one a target, ``gameplay.environment_targets``); the weather and
                # the terrain name nobody
                if kind_id in LOCAL_KINDS:
                    return bool(self.environment_targets(player_id, kind_id))
                return self._environment_intent_ok(player_id, kind_id, ())
            if kind_id == "rapid_spin":
                return self.environment_cleared_by_spin(player_id)
            if kind_id == "defog":
                return self.environment_defog_clears(player_id)
            if kind_id == "substitute":
                return self.environment_may_substitute(player_id)
        return kind_id in ("draw_two", "barbarians", "arrows", "peach_garden", "harvest") or self.card_category(card_id) == "equipment"

    def ask_card_targets(self, player_id: str, kind: str, title: str, message: str, card_id: str, *,
                         as_kind: str | None = None) -> AnyGen:
        """The player names whom the card is used at, as the card is offered in the play phase (a 杀 while the player
        may use one; a trick where there is whom it may name; no one where the card names none).  None where the card
        cannot be used now at all -- nothing it may name, or a 杀 the player may not use."""
        kind_id = as_kind or self.card_is(player_id, card_id)
        if is_kill_kind(kind_id) or kind_id in AIMED_TRICKS:
            if is_kill_kind(kind_id) and not self._can_use_kill(player_id):
                return None
            seats = self.card_targets(player_id, kind_id, card_id)
            if not seats:
                return None
            return (yield from self.ask_seats(player_id, kind, title, message, seats, least=1, most=seats_at_most(kind_id),
                                               pick="duel" if kind_id == "duel" else "ally" if kind_id == "heal_bell" else "enemy"))
        if kind_id == "borrow_sword":
            wielders = self._borrow_sword_wielders(player_id)
            if not wielders:
                return None
            wielder = yield from self.ask_seats(player_id, kind, title, message, wielders, least=1, most=1, pick="enemy")
            if not wielder:
                return None
            aimed = self._borrow_sword_targets(wielder[0], player_id)
            if not aimed:
                return None
            second = yield from self.ask_seats(player_id, kind + ":aim", title, "其【杀】用于…", aimed, least=1, most=1,
                                               pick="enemy")
            if not second:
                return None
            return (wielder[0], second[0])
        if kind_id in LOCAL_KINDS:
            # a hazard or an aura (万象天境): whom it may be set on
            seats = self.environment_targets(player_id, kind_id) or ()
            if not seats:
                return None
            return (yield from self.ask_seats(player_id, kind, title, message, seats, least=1, most=1,
                                               pick="ally" if CARD_KIND_BY_ID[kind_id].subtype == "aura" else "enemy"))
        if kind_id == "tao" and self._player(player_id).hp >= self._player(player_id).max_hp:
            return None
        return ()

    def card_targets(self, player_id: str, kind_id: str, card_id: str | None = None) -> tuple[str, ...]:
        """Whom the player may name with a card of the kind ``kind_id`` (used as itself or through a skill): a 杀 by
        how far it reaches, a 决斗 by who may be dueled, 过河拆桥 and 顺手牵羊 by who has a card to lose -- and
        never whom a skill says cannot be named by it (浮游)."""
        if is_kill_kind(kind_id):
            seats = self.kill_targets(player_id, cost_card_ids=(card_id,) if card_id else ())
        elif kind_id == "duel":
            seats = tuple(seat for seat in self.seats(others_of=player_id)
                          if not ("kongcheng" in self.skills_of(seat) and not self.held(seat)))
        elif kind_id in ("dismantle", "steal"):
            seats = tuple(seat for seat in self.seats(others_of=player_id)
                          if self._has_interactable_card(seat)
                          and (kind_id != "steal" or "qicai" in self.skills_of(player_id) or self.distance(player_id, seat) == 1)
                          and not (kind_id == "steal" and "qianxun" in self.skills_of(seat)))
        elif kind_id == "indulgence":
            seats = tuple(seat for seat in self.seats(others_of=player_id)
                          if "qianxun" not in self.skills_of(seat) and not self._has_same_delayed(seat, "indulgence"))
        elif kind_id == "bingliang":
            # a seat within the distance of one (the 军争 rules), 奇才 lifting it as it lifts 顺手牵羊's
            seats = tuple(seat for seat in self.seats(others_of=player_id)
                          if "qianxun" not in self.skills_of(seat)
                          and ("qicai" in self.skills_of(player_id) or self.distance(player_id, seat) <= 1)
                          and not self._has_same_delayed(seat, "bingliang"))
        elif kind_id == "fire_attack":
            seats = tuple(seat for seat in self.seats(others_of=player_id) if self.hand(seat))
        elif kind_id == "iron_chain":
            seats = self.seats()
        elif kind_id == "heal_bell" and self.environment_on():
            seats = self.environment_bell_targets(player_id)      # 治愈铃声 (万象天境): whom it would take something off
        elif self.environment_on() and kind_id in LOCAL_KINDS:
            # a hazard or an aura (万象天境): whom the environment may be set on
            return tuple(self.environment_targets(player_id, kind_id) or ())
        else:
            return ()
        if self.hooked("untargetable"):
            seats = tuple(seat for seat in seats if self.so_is("untargetable", source=player_id, target=seat,
                                                               kind=kind_id, card=card_id) is None)
        if kind_id in SINGLE_TRICKS and seats:
            # 替身 (万象天境, 2027-01-03): a trick that names one character alone does not reach the one that has the mark
            seats = tuple(seat for seat in seats if not self.in_state(seat, SUBSTITUTE))
        return seats

    def card_kind(self, card_id: str) -> str:
        return self._definition(card_id).kind_id

    def card_category(self, card_id: str) -> str:
        """``basic``, ``trick``, ``equipment`` or ``environment`` (the fourth kind, the pack 万象天境)."""
        return CARD_BY_ID[self._definition(card_id).definition_id].category.value

    def card_subtype(self, card_id: str) -> str | None:
        return CARD_KIND_BY_ID[self.card_kind(card_id)].subtype

    def card_suit(self, card_id: str) -> str:
        return CARD_BY_ID[self._definition(card_id).definition_id].suit.value

    def card_point(self, card_id: str) -> int:
        return int(CARD_BY_ID[self._definition(card_id).definition_id].point)

    def card_name(self, card_id: str) -> str:
        return self._definition(card_id).name

    def kind_name(self, kind_id: str) -> str:
        """What the data calls a kind of card."""
        return CARD_KIND_BY_ID[kind_id].name

    def card_word(self, card_id: str) -> str:
        """A card as the log names it, as the engine's own lines do: 【杀】（spades:7）-- the suit in the data's word
        and the rank in a bracket of their own, which a page draws as the suit's sign and the rank (``log_parts``)."""
        definition = CARD_BY_ID[self._definition(card_id).definition_id]
        return f"【{self._definition(card_id).name}】（{definition.suit.value}:{definition.rank}）"

    def named(self, card_ids: tuple[str, ...] | list[str]) -> str:
        """Cards as the log names them, one after the other."""
        return "、".join(self.card_word(card_id) for card_id in card_ids)

    def where(self, card_id: str) -> str:
        return self.state.cards[card_id].zone_id

    def in_resolving(self, card_id: str | None) -> bool:
        """Whether the card lies where a card lies while it is being used or judged."""
        return card_id is not None and card_id in self._zone("resolving").card_ids

    def holder_of(self, card_id: str) -> str | None:
        """Whose area the card is in (hand, equipment, judgement or a pile), or None."""
        zone = self.state.zones.get(self.state.cards[card_id].zone_id)
        return zone.owner_id if zone is not None else None

    def cards_of(self, player_id: str, *, kinds: tuple[str, ...] = (), category: str | None = None,
                 color: str | None = None, suit: str | None = None, hand: bool = True, equipment: bool = True) -> tuple[str, ...]:
        """The cards of the player's areas that are what was asked for: of one of the ``kinds``, of a sort
        (``category``), of a colour (``red``, ``black``) or of a suit."""
        found = []
        for card_id in self.areas(player_id, hand=hand, equipment=equipment):
            if kinds and self.card_kind(card_id) not in kinds:
                continue
            if category and self.card_category(card_id) != category:
                continue
            if color and self.color(card_id) != color:
                continue
            if suit and self.card_suit(card_id) != suit:
                continue
            found.append(card_id)
        return tuple(found)

    def basic_cards(self, player_id: str, **asked: Any) -> tuple[str, ...]:
        return self.cards_of(player_id, category="basic", **asked)

    def pile_word(self, pile_id: str) -> str:
        return PILES[pile_id]

    # -- asking --------------------------------------------------------------------------------------------------

    def take(self, taker_id: str, holder_id: str, kind: str, title: str, message: str, *, skill: Skill | None = None,
             areas: tuple[str, ...] = ("hand", "equipment", "judgement"), optional: bool = True,
             word: str = "不取", want: bool = True) -> AnyGen:
        """The taker names a card of the holder's -- one shown (of its equipment, its judgement area, the piles over
        its card: carried by its option, so a page shows it) or one of its hidden hand, taken at random -- and gets
        it.  The card's id, or None where nothing was taken.  What is taken goes to the taker's hand: the one who had
        it loses it, and the skills hear of both."""
        card_id = yield from self.name_card_of(taker_id, holder_id, kind, title, message, areas=areas, optional=optional,
                                               word=word, want=want)
        if card_id is None:
            return None
        if skill is not None:
            self.say(skill, taker_id, f"获得{self.name(holder_id)}的一张牌", (card_id,))
        yield from self.obtain(taker_id, (card_id,))
        return card_id

    def name_card_of(self, chooser_id: str, holder_id: str, kind: str, title: str, message: str, *,
                     areas: tuple[str, ...] = ("hand", "equipment", "judgement"), optional: bool = True,
                     word: str = "不取", want: bool = True) -> AnyGen:
        """As ``take``, but only the choice: the card's id, or None.  ``chooser_id`` need not be the one to get it."""
        holder = self._player(holder_id)
        shown: list[str] = []
        if "equipment" in areas:
            shown += list(self.equipment(holder_id))          # a card marked 切裂 is not there to be taken
        if "judgement" in areas:
            shown += list(self._zone(holder.judgment_zone_id).card_ids)
        if "pile" in areas:
            for zone in pile_zones(self.state, holder):
                shown += [card_id for card_id in zone.card_ids
                          if self.state.cards[card_id].visibility is Visibility.PUBLIC]
        hidden = len(self.hand(holder_id)) if "hand" in areas else 0
        options: list[ChoiceOption] = []
        if optional:
            options.append(ChoiceOption("pass", word, "pass"))
        options += [ChoiceOption(f"take:{card_id}", self._card_label(card_id), "take_public", card_id) for card_id in shown]
        if hidden:
            options.append(ChoiceOption("hidden", "一张隐藏手牌", "take_hidden"))
        if not shown and not hidden:
            return None
        answer = yield from self.ask(chooser_id, kind, title, message, tuple(options), least=0 if optional else 1, most=1,
                                     context={"target_id": holder_id}, ai={"want": want})
        if answer == "hidden" and self.hand(holder_id):
            return self.state.random_stream.choice(self.hand(holder_id))
        return answer.split(":", 1)[1] if isinstance(answer, str) and answer.startswith("take:") else None

    def pindian(self, player_id: str, other_id: str, skill: Skill, title: str, message: str, *, optional: bool = False,
                word: str = "不发动") -> AnyGen:
        """A contest of cards (拼点): each names a card of its hand, both are shown, and the one of more points wins
        (neither where they are equal).  Returns the two cards -- the player's first -- or two Nones where one of
        them had no card to name.  Both cards go where a card used goes.

        ``optional`` (2026-12-20, the cost is the question): the player's card is asked with the way to choose
        nothing first (``word``), and two Nones come back without the other being asked -- no 是否发动 before it,
        and the contest is not said to have begun."""
        mine = self.hand(player_id)
        theirs = self.hand(other_id)
        if not mine or not theirs or not self.alive(player_id) or not self.alive(other_id):
            return None, None
        first = yield from self.ask_cards(player_id, self.prompt_of(skill, player_id, step="pindian"), title, message, mine,
                                          category="pindian", pick="most", optional=optional, word=word,
                                          want=True if optional else None)
        if optional and not first:
            return None, None                          # 不拼点: the other is not asked, and no contest is announced
        self.say(skill, player_id, f"与{self.name(other_id)}拼点")
        second = yield from self.ask_cards(other_id, self.prompt_of(skill, other_id, step="pindian"), title, message, theirs,
                                           category="pindian", pick="most")
        if not first or not second:
            return None, None
        for card_id in (first[0], second[0]):
            yield from self._move_with_loss_triggers(card_id, "resolving", owner_id=None, controller_id=None,
                                                     visibility=Visibility.PUBLIC, how="used")
        won = self.card_point(first[0]) > self.card_point(second[0])
        lost = self.card_point(first[0]) < self.card_point(second[0])
        self._append_log(f"{self.name(player_id)}拼点{self.card_word(first[0])}，{self.name(other_id)}拼点{self.card_word(second[0])}："
                         f"{self.name(player_id) if won else self.name(other_id) if lost else '无人'}胜。", cards=(first[0], second[0]))
        yield from self._present_action("pindian", player_id, card_ids=(first[0], second[0]), target_ids=(other_id,),
                                        label="拼点")
        for card_id in (first[0], second[0]):
            if card_id in self._zone("resolving").card_ids:
                self._discard_card(card_id)
        return first[0], second[0]

    def choose_cards_of(self, chooser_id: str, holder_id: str, kind: str, title: str, message: str, cards: tuple[str, ...],
                        *, category: str = "discard", least: int = 1, most: int | None = None) -> AnyGen:
        """The chooser names cards of the holder's (shown or made known to it); their ids."""
        return (yield from self.ask_cards(chooser_id, kind, title, message, cards, category=category, least=least, most=most))

    # -- doing ---------------------------------------------------------------------------------------------------

    def put(self, skill: Skill, player_id: str, pile_id: str, card_ids: str | tuple[str, ...], *,
            over: str | None = None, private: bool = False) -> AnyGen:
        """Cards of the player's areas are laid over a card as the pile -- its own, or ``over`` another player's
        (迷雾, 流星) -- said to be the skill's doing (to the player alone where what was laid down is not for others)."""
        ids = (card_ids,) if isinstance(card_ids, str) else tuple(card_ids)
        ids = tuple(card_id for card_id in ids if card_id in self.state.cards)
        if not ids:
            return ()
        where = "" if over is None or over == player_id else f"{self.name(over)}的"
        self.say(skill, player_id, f"将{self.named(ids)}置于{where}武将牌上方，称为【{PILES[pile_id]}】", ids, private=private)
        yield from self.to_pile(over if over is not None else player_id, pile_id, ids)
        return ids

    def is_cut(self, player_id: str, card_id: str | None) -> bool:
        return card_id is not None and self.flag(player_id, "cut_card") == card_id

    def cut(self, player_id: str, card_id: str) -> None:
        """A card of the player's areas is marked 切裂 (the flag only: no hero sets the mark since 利刃 went --
        the machinery stays for the 撕裂 that stage 4 brings, which will show the state again)."""
        self.set_flag(player_id, "cut_card", card_id)

    def uncut(self, player_id: str) -> None:
        """The 切裂 mark is gone from the player's card."""
        self.set_flag(player_id, "cut_card", None)

    def end_play_now(self) -> None:
        """The play phase ends where it is (突袭): the discard phase still comes."""
        self._play_ending = True

    def lend_weapon(self, player_id: str, kind_id: str) -> None:
        """For the card being resolved the player has the weapon as if it were its own (欺诈)."""
        self._lent[player_id] = kind_id

    def unlend(self, player_id: str) -> None:
        self._lent.pop(player_id, None)

    def reveal_top(self, count: int, word: str) -> tuple[str, ...]:
        """The top ``count`` cards of the draw pile are shown to all; they lie where a card used lies until a skill
        puts them somewhere.  Fewer, or none, where the game ended."""
        shown = self._draw_cards(count, word, judgment=True)
        if not shown:
            return ()
        for card_id in shown:
            self.state.cards[card_id].visibility = Visibility.PUBLIC
        self._append_log(f"亮出牌堆顶{len(shown)}张牌：{self.named(shown)}。", cards=tuple(shown))
        return tuple(shown)

    def present(self, kind: str, actor_id: str | None, **what: Any) -> AnyGen:
        """What a skill does is shown as what the rules do is (the same cues a page knows)."""
        yield from self._present_action(kind, actor_id, **what)

    def reveal(self, player_id: str, card_id: str) -> AnyGen:
        """A card of the player's hand is shown to all (it lies where a card used lies until it is taken back).
        Showing it does not lose it: it is lost where it goes next, not here."""
        if self.state.cards[card_id].zone_id != self._player(player_id).hand_zone_id:
            return False
        yield from self._move_with_loss_triggers(card_id, "resolving", owner_id=player_id, controller_id=player_id,
                                                 visibility=Visibility.PUBLIC, how="shown")
        self._shown_from_hand[card_id] = player_id
        self._append_log(f"{self.name(player_id)}展示{self.card_word(card_id)}。", cards=(card_id,))
        yield from self._present_action("show", player_id, card_ids=(card_id,), label=f"{self.name(player_id)}展示手牌")
        return True

    def take_back(self, player_id: str, card_id: str) -> None:
        """A card of the player's that was shown goes back to its hand; nothing is asked and nobody hears of it."""
        self._shown_from_hand.pop(card_id, None)
        if card_id in self.state.cards and self._player(player_id).alive:
            self._move(card_id, self._player(player_id).hand_zone_id, owner_id=player_id, controller_id=player_id,
                       visibility=Visibility.OWNER_ONLY)

    def show_hand(self, player_id: str) -> AnyGen:
        """All the player's hand is shown to all, where it stays (a card marked 切裂 among it: it is a card of
        the hand, only one nothing lets go)."""
        hand = self.held(player_id)
        for card_id in hand:
            self.state.cards[card_id].visibility = Visibility.PUBLIC
        self._append_log(f"{self.name(player_id)}展示所有手牌：{self.named(hand)}。", cards=hand)
        yield from self._present_action("show", player_id, card_ids=hand, label=f"{self.name(player_id)}展示手牌")
        for card_id in hand:
            if self.state.cards[card_id].zone_id == self._player(player_id).hand_zone_id:
                self.state.cards[card_id].visibility = Visibility.OWNER_ONLY
        return hand

    def set_hp(self, player_id: str, value: int) -> None:
        """The player's vigour is ``value`` (at the least 1, at the most what it may have)."""
        player = self._player(player_id)
        player.hp = max(1, min(player.max_hp, int(value)))
        self._append_log(f"{self.name(player_id)}的体力变为{player.hp}。")

    def toggle_side(self, player_id: str, key: str) -> str:
        """Which side a 转换技 of the player is on under ``key``: ``yang`` first, ``yin`` after it last switched
        (the draft's 转换技: it switches after each resolution that ran to the end, and not where its condition
        failed -- the skill switches it itself, here).  A toggle that travels with a marker (中毒 with 【毒】)
        moves with it: the skill carries the flag across."""
        return self.flag(player_id, f"toggle:{key}") or "yang"

    def switch_toggle(self, player_id: str, key: str) -> str:
        """The 转换技 under ``key`` is on its other side."""
        side = "yin" if self.toggle_side(player_id, key) == "yang" else "yang"
        self.set_flag(player_id, f"toggle:{key}", side)
        return side

    def charges(self, player_id: str, key: str) -> int:
        """The player's charge points under ``key`` (the draft's 蓄力技: X at the start, never past Y; no
        refill where nothing says so)."""
        return int(self.flag(player_id, f"charge:{key}") or 0)

    def add_charges(self, player_id: str, key: str, count: int, *, cap: int) -> None:
        """The player gains ``count`` charge points, never past ``cap``, never below zero."""
        self.set_flag(player_id, f"charge:{key}", max(0, min(cap, self.charges(player_id, key) + count)))

    def spend_charges(self, player_id: str, key: str, count: int) -> bool:
        """``count`` charge points are spent where the player holds that many (and only then)."""
        if self.charges(player_id, key) < count:
            return False
        self.set_flag(player_id, f"charge:{key}", self.charges(player_id, key) - count)
        return True

    def parameter(self, player_id: str, key: str, default: int = 1) -> int:
        """A grown parameter of the player's skill under ``key`` (机巧's X and Y, 升拳's X, Y, Z): what it has
        grown to, else the default.  Growth lasts for the game (the draft: 声明的参数强化默认永久生效)."""
        return int(self.flag(player_id, f"parameter:{key}", default))

    def grow_parameter(self, player_id: str, key: str, amount: int = 1, *, cap: int | None = None) -> int:
        """The parameter under ``key`` grows by ``amount`` (never past ``cap`` where one is said) and the new
        value is returned."""
        value = self.parameter(player_id, key) + amount
        if cap is not None:
            value = min(cap, value)
        self.set_flag(player_id, f"parameter:{key}", value)
        return value

    def mark_since_end(self, player_id: str, key: str) -> None:
        """``key`` was seen now, stamped with the phase it happened in (厚脂's windows: 自上个结束阶段结束以来).
        The stamp is at least 1: the flags drop empty values, and a scene laid out directly at its play phase has
        not counted a phase yet."""
        self.set_flag(player_id, f"since_end:{key}", max(1, self._phase_serial))

    def since_end(self, player_id: str, key: str) -> bool:
        """Whether ``key`` was seen since the last end phase closed.  Marks from before the game's first end
        phase count: the first window runs from the game's start."""
        seen = self.flag(player_id, f"since_end:{key}")
        return seen is not None and seen > self._last_end_serial

    def armour_points(self, player_id: str) -> int:
        """The player's armour points: the count beside the vigour that damage takes first (at the most five;
        the draft's 护甲 -- not the armour EQUIPMENT, which ``armour`` answers)."""
        return self._player(player_id).armour

    def gain_armour(self, player_id: str, count: int) -> None:
        """The player gains ``count`` armour points, never past five.  Healing vigour does not refill armour."""
        self.set_armour(player_id, self._player(player_id).armour + count)

    def set_armour(self, player_id: str, value: int) -> None:
        """The player's armour points are ``value``, clamped to 0..5 (the draft's 护甲)."""
        player = self._player(player_id)
        player.armour = max(0, min(ARMOUR_CAP, int(value)))
        self._append_log(f"{self.name(player_id)}的护甲变为{player.armour}。")

    def to_draw_pile(self, card_ids: tuple[str, ...], *, bottom: bool = False) -> None:
        """Cards lie on the draw pile again: on top in the order given (the first drawn first), or under it."""
        draw = self._zone("draw_pile")
        for card_id in reversed(card_ids) if not bottom else card_ids:
            if card_id not in self.state.cards:
                continue
            self._move(card_id, draw.zone_id, owner_id=None, controller_id=None, visibility=Visibility.HIDDEN)
            draw.card_ids.remove(card_id)
            if bottom:
                draw.card_ids.append(card_id)
            else:
                draw.card_ids.insert(0, card_id)

    def die(self, player_id: str, killer_id: str | None = None) -> AnyGen:
        """The player dies now (豁命: it dies all the same)."""
        if self._player(player_id).alive:
            yield from self._player_dies(player_id, killer_id)

