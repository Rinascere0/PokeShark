"""The environments of the pack 万象天境 (C01): the fourth kind of card, in four subtypes (the user's design draft,
v0.8.3, rules 1.8 and 7; 2026-12-23).

Mixed into ``GameEngine`` (before ``SkillRules``).  A game laid out without the pack (``state.card_packs`` empty: every
recorded game, the corpus, the tests of the engine) has no environment area and runs none of this: the engine counts
three kinds of cards as it always did, and nothing here is asked.

What there is:

- two slots over the whole table, the weather and the terrain, and two over each character, its hazard and its aura;
  one environment in a slot, of another name it covers the one that stood (the old card goes where a spent card goes,
  the old state is cleared), of the same name it is not set at all;
- a weather, a terrain and an aura last until the end of the normal turn of its anchor that follows the one it was set
  in -- the setter's for the two of the table, the target's for an aura --, a hazard until the end of the target's
  second: the turn it was set in does not count, an extra turn does not advance it, and a normal turn skipped because
  the card lay turned over does (``_environment_turn_end``);
- the weather, the terrain, a hazard and an aura act in the preparation of a character or at the end of its turn
  (``_environment_preparation``, ``_environment_end``): each of them settles for a character once under one placement
  (``Environment.settled``), and a condition that is not met spends nothing;
- what the table is like is asked of the engine where it matters: 黏黏网 widens the distance, 精神场地 prevents what a
  character deals outside its own turn (``environment_prevents``, asked at the door of ``damage_gate``), 薄雾场地 takes
  one off the first blow of more than one
  each turn (``environment_cuts``), 黑雾 keeps a character's own skills from raising what it deals or lowering what it
  takes (``environment_keeps``), 白雾 lets a character call off a move another's skill makes its cards leave
  (``_environment_mist_keeps``), and 神秘守护 keeps the hazards of others off it and may throw a delayed trick out
  before it is judged (``_environment_safeguard``);
- 高速旋转 and 清除浓雾 are tricks that clear environments, 过河拆桥 may name one environment of a character's area
  (the area ``environment`` of ``_interactable_areas``), and 顺手牵羊 may not.

What a skill has to hand: ``environment_on``, ``environment_kind``, ``set_environment`` (a virtual weather, terrain,
hazard or aura: no card) and ``remove_environment`` -- a skill that sets one is not using an environment card, and it
does not judge, draw or obtain anything.
"""

from __future__ import annotations

from collections.abc import Generator
from dataclasses import dataclass, field
from typing import Any

from pokeshark.data.cards import CARD_KIND_BY_ID, CardCategory
from pokeshark.data.heroes import HERO_BY_ID
from pokeshark.engine.actions import ChoiceOption
from pokeshark.engine.state import GamePhase, PlayerState, Visibility, ZoneKind, ZoneState

AnyGenerator = Generator[Any, Any, Any]

GLOBAL = ("weather", "terrain")
"""The subtypes that stand over the whole table: one slot each."""
LOCAL = ("hazard", "aura")
"""The subtypes that stand over one character: one slot of each over each."""
TURNS = {"weather": 1, "terrain": 1, "aura": 1, "hazard": 2}

VIRTUAL_WEATHERS = {
    "sunny": "晴天",
    "rainy": "雨天",
}
"""The weathers a skill sets without a card (the pack L00, 2026-12-23): 固拉多's 日照 sets 晴天, 盖欧卡's 降雨 sets
雨天.  They carry the table effect of the card of the same weather (晴天 of 大晴天, 雨天 of 求雨 -- the draft's
大地 reads the 晴天回复效果), stand in the weather slot as any weather, and need no pack of cards: the draft's 1.8
heads the environments that come by CARD, and the two legends carry their own."""


def environment_name(kind_id: str) -> str:
    """The name of an environment of ``kind_id``: a card kind's own, or the virtual weather's."""
    if kind_id in VIRTUAL_WEATHERS:
        return VIRTUAL_WEATHERS[kind_id]
    return CARD_KIND_BY_ID[kind_id].name
"""How many normal turns of its anchor an environment lasts: the next one after it was set, or the second (a hazard)."""
SLOT_WORDS = {"weather": "天气", "terrain": "场地", "hazard": "钉子", "aura": "光环"}
"""What the slots are called in what the rules say."""
ENVIRONMENT_KINDS = frozenset(kind.kind_id for kind in CARD_KIND_BY_ID.values()
                              if kind.category is CardCategory.ENVIRONMENT)
LOCAL_KINDS = frozenset(kind.kind_id for kind in CARD_KIND_BY_ID.values() if kind.subtype in LOCAL)
"""The kinds of card that name a character: the hazards and the auras."""


@dataclass(slots=True)
class Environment:
    """What stands in one slot."""

    kind_id: str
    subtype: str
    setter_id: str
    """Who set it: its skill it is, and when it dies the weather and the terrain it set go."""
    target_id: str | None
    """Whom it stands over (None: the whole table)."""
    card_id: str | None
    """The card that is set, lying in the slot's zone; None where a skill set the environment without a card."""
    remaining: int
    """The normal turns of its anchor that have still to end before it is gone."""
    placed_turn: int
    """The turn it was set in: that turn does not count for its anchor, and 治愈铃声 waits for a later preparation."""
    serial: int
    """Which placement it is (the draft's ``installed_event_id``): once a character has settled under one placement it
    does not again, and a placement that covers another is a new one."""
    settled: set[str] = field(default_factory=set)
    """The characters whose preparation or end of turn it has already settled for, under this placement -- of the
    weather and the terrain (the draft: each character settles those at most once); a hazard settles at every preparation
    or end of turn of the one it stands over, for as long as it stands."""

    @property
    def name(self) -> str:
        return environment_name(self.kind_id)

    @property
    def anchor(self) -> str:
        """Whose turns its time is counted by."""
        return self.target_id if self.target_id is not None else self.setter_id


class EnvironmentRules:
    """Mixed into ``GameEngine``.  Written ``self``-less, as the engine's own methods are."""

    # -- what stands ---------------------------------------------------------------------------------------------

    def _init_environments(self) -> None:
        self._environments: dict[str, Environment] = {}
        """What stands, by slot: ``weather``, ``terrain``, ``P1.hazard``, ``AI2.aura``.  Empty where the pack is off and
        until something is set, and every question below is answered ``no`` at once then."""
        self._environment_serial = 0
        self._environment_turn_is_extra = False
        self._environment_misty_done: set[str] = set()
        """Who has had the 薄雾场地 taken off a blow this turn."""
        self._environment_mist_done: set[str] = set()
        """Who has called a move off under 白雾 this turn."""
        self._environment_dealt: set[str] = set()
        """Who has dealt damage in the turn going on (青草场地)."""
        self._environment_uses: dict[tuple[int, str], int] = {}
        """How many cards each player used in the play phase going on, by the phase (电气场地)."""
        if self.state.card_packs:
            for slot in self._environment_slots():
                self.state.zones[slot] = ZoneState(slot, ZoneKind.ENVIRONMENT, None if slot in GLOBAL else slot.split(".", 1)[0])

    def _environment_slots(self) -> tuple[str, ...]:
        return (*GLOBAL, *(f"{player.player_id}.{subtype}" for player in self.state.players for subtype in LOCAL))

    def environment_on(self) -> bool:
        """Whether the rules of the environments are on: the pack of environments (万象天境) in the deck, or a
        virtual weather standing (the pack L00's 日照/降雨 need no pack)."""
        return bool(self.state.card_packs) or bool(self._environments)

    @staticmethod
    def environment_slot(subtype: str, target_id: str | None) -> str:
        return subtype if subtype in GLOBAL else f"{target_id}.{subtype}"

    def environment_of(self, target_id: str | None, subtype: str) -> Environment | None:
        """What stands over ``target_id`` (None: over the whole table) in the slot of the subtype; None where nothing does."""
        slot = subtype if subtype in GLOBAL else f"{target_id}.{subtype}"
        return self._environments.get(slot)

    def environment_kind(self, target_id: str | None, subtype: str) -> str | None:
        """The kind of what stands there, or None."""
        found = self.environment_of(target_id, subtype)
        return found.kind_id if found is not None else None

    def environments_view(self) -> tuple[tuple[str, str, str | None, str, str | None, int], ...]:
        """What stands, for a view (the computer's, a page's): each as its slot, its kind, its card where it is one, who
        set it, whom it stands over and how many turns of its anchor are left, in the order of the slots."""
        return tuple((slot, environment.kind_id, environment.card_id, environment.setter_id, environment.target_id,
                      environment.remaining) for slot, environment in self.environments_standing())

    def _skill_target_most(self, skill, player_id: str) -> int:
        """How many seats a use of the skill names in all (``Skill.most_targets``): one where 黏黏网 is over the
        player, for a skill that would name more (the draft: 其出牌阶段不能通过技能增加【杀】的目标数)."""
        most = max(1, skill.most_targets(self, player_id))
        return 1 if most > 1 and self._environment_widens(player_id) else most

    def _environment_intent_ok(self, actor_id: str, kind_id: str, targets: tuple[str, ...]) -> bool:
        """Whether an environment card is used as it may be: the weather and the terrain at nobody, a hazard and an
        aura at one character it may be set on."""
        seats = self.environment_targets(actor_id, kind_id)
        if seats is None:
            return False
        if CARD_KIND_BY_ID[kind_id].subtype in GLOBAL:
            return not targets
        return len(targets) == 1 and targets[0] in seats

    def environments_standing(self) -> tuple[tuple[str, Environment], ...]:
        """Everything that stands, by slot: the weather, the terrain, then each character's hazard and aura in seat order."""
        if not self._environments:
            return ()
        order = {slot: at for at, slot in enumerate(self._environment_slots())}
        return tuple(sorted(self._environments.items(), key=lambda item: order.get(item[0], len(order))))

    # -- setting and clearing ---------------------------------------------------------------------------------------

    def set_environment(self, kind_id: str, setter_id: str, target_id: str | None = None, *,
                        card_id: str | None = None) -> bool:
        """The environment of the kind is set over ``target_id`` (None: the whole table) by ``setter_id`` -- the card
        ``card_id``, which goes to the slot's zone, or none where a skill sets it.  What stood in the slot of another
        name is gone first, whole (the draft: the old one leaves before the new one is there).  Of the same name it is
        not set: False, and nothing has moved."""
        kind = CARD_KIND_BY_ID.get(kind_id)
        if kind is None:
            if kind_id not in VIRTUAL_WEATHERS:
                raise ValueError(f"unknown kind of environment: {kind_id}")
            subtype, name = "weather", VIRTUAL_WEATHERS[kind_id]
            card_id = None                       # a virtual weather takes no card: it is said, not moved
        else:
            subtype, name = kind.subtype, kind.name
        slot = self.environment_slot(subtype, target_id)
        old = self._environments.get(slot)
        if old is not None:
            if old.kind_id == kind_id:
                return False
            self._environment_leaves(old, f"被【{name}】覆盖")
        self._environment_serial += 1
        environment = Environment(kind_id, subtype, setter_id, target_id, card_id, TURNS[subtype],
                                  self.state.turn_number, self._environment_serial)
        self.state.zones.setdefault(slot, ZoneState(slot, ZoneKind.ENVIRONMENT, target_id))
        self._environments[slot] = environment
        if card_id is not None:
            self._move(card_id, slot, owner_id=target_id, controller_id=target_id, visibility=Visibility.PUBLIC)
        if target_id is None:
            where = f"全场的{SLOT_WORDS[subtype]}槽"
        else:
            where = f"{self._hero_name(self._player(target_id))}的{SLOT_WORDS[subtype]}槽"
        self._append_log(f"【{name}】置于{where}（{self._hero_name(self._player(setter_id))}放置，"
                         f"{self._environment_lasts(environment)}）。")
        return True

    @staticmethod
    def _environment_lasts(environment: Environment) -> str:
        """How long it lasts, as the line that sets it says: by the turns of its anchor, the one it is set in left out."""
        whose = "设置者" if environment.target_id is None else "目标"
        return f"持续至{whose}放置后的{'第二个' if environment.remaining > 1 else '下个'}普通回合结束"

    def _environment_leaves(self, environment: Environment, why: str) -> None:
        """The environment is gone: its card, where there is one, goes where a spent card goes (nobody loses a card of
        its areas by it, so nothing is asked and no skill hears of it), and the line says why."""
        slot = self.environment_slot(environment.subtype, environment.target_id)
        if self._environments.get(slot) is environment:
            del self._environments[slot]
        card = self.state.cards.get(environment.card_id) if environment.card_id is not None else None
        if card is not None and card.zone_id == slot:
            self._discard_card(card.card_id)
        self._append_log(f"【{environment.name}】{why}{'，进入弃牌堆。' if card is not None else '，环境状态清除。'}")

    def remove_environment(self, target_id: str | None, subtype: str, why: str = "被移除") -> bool:
        """What stands in the slot is removed (a skill's doing: the draft's 移除虚拟环境只清空状态).  False where
        nothing stood there."""
        environment = self.environment_of(target_id, subtype)
        if environment is None:
            return False
        self._environment_leaves(environment, why)
        return True

    # -- the turns -------------------------------------------------------------------------------------------------

    def _environment_turn_begins(self) -> None:
        """A turn begins (a normal one or an extra one): what each character may do once a turn may be done again."""
        self._environment_turn_is_extra = self._next_turn_extra
        self._environment_misty_done.clear()
        self._environment_mist_done.clear()
        self._environment_dealt.clear()

    def _environment_turn_skipped(self, player: PlayerState) -> None:
        """The turn of ``player`` was skipped, its card lying turned over: a normal turn that passes all the same, and
        what lasts by turns is a turn shorter (the draft: 翻面跳过的普通回合仍推进期限).  An extra one skipped advances
        nothing, as an extra one played does not."""
        if self._next_turn_extra:
            return
        self._environment_turn_ends(player.player_id, self.state.turn_number + 1)

    def _environment_turn_ends(self, player_id: str, turn: int | None = None) -> None:
        """The normal turn of ``player_id`` ends: what is counted by its turns is one turn nearer its end, unless it
        was set in this very turn.  ``turn``: the number of the turn that ends, where it is not the one going on (a
        skipped turn never began)."""
        if not self._environments or self._environment_turn_is_extra:
            return
        now = self.state.turn_number if turn is None else turn
        for environment in tuple(self._environments.values()):
            if environment.anchor != player_id or environment.placed_turn == now:
                continue
            environment.remaining -= 1
            if environment.remaining <= 0:
                self._environment_leaves(environment, "到期")

    def _environment_player_dies(self, player_id: str) -> None:
        """The weather and the terrain the player set go with it; so does what stood over it (the draft: 局部环境随目标
        死亡清除，不随施加者死亡清除)."""
        if not self._environments:
            return
        name = f"随{self._hero_name(self._player(player_id))}阵亡清除"
        for environment in tuple(self._environments.values()):
            if environment.target_id == player_id or (environment.target_id is None and environment.setter_id == player_id):
                self._environment_leaves(environment, name)

    # -- the phases ------------------------------------------------------------------------------------------------

    def _environment_preparation(self, player: PlayerState) -> AnyGenerator:
        """In the preparation of ``player``, after the skills of the preparation: the weather, then 治愈铃声, then the
        hazard (the draft: 准备阶段天气设置技能先于天气效果，治愈铃声先于钉子结算)."""
        if not self._environments:
            return
        player_id = player.player_id
        weather = self._environments.get("weather")
        if weather is not None and player_id not in weather.settled:
            yield from self._weather_in_preparation(weather, player)
            if self.finished or not player.alive:
                return
        aura = self.environment_of(player_id, "aura")
        if aura is not None and aura.kind_id == "heal_bell" and aura.placed_turn != self.state.turn_number:
            yield from self._heal_bell_rings(player, aura)
            if self.finished or not player.alive:
                return
        hazard = self.environment_of(player_id, "hazard")
        if hazard is not None:
            yield from self._hazard_in_preparation(hazard, player)

    def _legendary_holder(self, seat_id: str, skill_id: str) -> str | None:
        """The seat whose legendary skill of the pack L00 may act for ``seat_id`` now: another character of the same
        region that leads and has not used it this round (the pack L00's windows hard-wired here read this)."""
        holder = next((item.player_id for item in self.live_players()
                       if skill_id in self.skills_of(item.player_id)), None)
        if holder is None or holder == seat_id or not self.leads(holder) or self.times_used(holder, skill_id, "round"):
            return None
        mine = HERO_BY_ID[self._player(holder).hero_id].region
        theirs = HERO_BY_ID[self._player(seat_id).hero_id].region
        if mine is None or mine is not theirs:
            return None
        return holder

    def _weather_in_preparation(self, weather: Environment, player: PlayerState) -> AnyGenerator:
        """求雨, 沙暴 and 雪景 read the table as it is now: the hands and the vigour of every character alive, the least
        and the most among them ties included (the draft: 最高、最低均允许并列)."""
        player_id = player.player_id
        name = self._hero_name(player)
        living = self.live_players()
        if weather.kind_id in ("rain_dance", "rainy"):
            mine = len(self._zone(player.hand_zone_id).card_ids)
            if mine == min(len(self._zone(other.hand_zone_id).card_ids) for other in living):
                weather.settled.add(player_id)
                yield from self._environment_draw(player, 1, weather.name, f"求雨：{name}的手牌数为全场最少，摸一张牌。")
                holder = self._legendary_holder(player_id, "wangyang")
                if holder is not None:
                    answer = yield from self._ask(
                        player_id, "environment_wangyang", "汪洋",
                        f"可额外摸一张牌，然后交给{self._hero_name(self._player(holder))}一张牌。",
                        (ChoiceOption("yes", "额外摸一张牌", "yes"), ChoiceOption("pass", "不发动", "pass")))
                    if answer == "yes" and not self.finished and player.alive:
                        self.count_use(holder, "wangyang", "round")
                        self._append_log(f"汪洋：{self._hero_name(self._player(holder))}发动，{name}额外摸一张牌。")
                        yield from self._environment_draw(player, 1, "汪洋", f"汪洋：{name}额外摸一张牌。")
                        hand = self._free_hand(player_id)
                        if hand:
                            give = yield from self._ask(
                                player_id, "environment_wangyang_give", "汪洋",
                                f"须交给{self._hero_name(self._player(holder))}一张手牌。",
                                tuple(ChoiceOption(f"give:{card_id}", self._card_label(card_id), "discard", card_id)
                                      for card_id in hand))
                            if isinstance(give, str) and give.startswith("give:"):
                                card_id = give.removeprefix("give:")
                                yield from self.obtain(holder, (card_id,))
        elif weather.kind_id == "sandstorm":
            vigour = [other.hp for other in living]
            if player.hp == max(vigour) and max(vigour) > min(vigour):
                weather.settled.add(player_id)
                self._append_log(f"沙暴：{name}的体力值为全场最高且高于全场最低体力值，失去1点体力。")
                yield from self.lose_hp(player_id, 1)
        elif weather.kind_id == "snowscape":
            if player.hp < player.max_hp and player.hp == min(other.hp for other in living) and player.armour == 0:
                weather.settled.add(player_id)
                self._append_log(f"雪景：{name}已受伤、体力值为全场最少且没有护甲，获得1点护甲。")
                self.gain_armour(player_id, 1)

    def _hazard_in_preparation(self, hazard: Environment, player: PlayerState) -> AnyGenerator:
        player_id = player.player_id
        name = self._hero_name(player)
        if hazard.kind_id == "spikes":
            if self._zone(player.equipment_zone_id).card_ids:
                return
            self._append_log(f"撒菱：{name}的装备区没有牌，失去1点体力。")
            yield from self.lose_hp(player_id, 1)
        elif hazard.kind_id == "stealth_rock":
            if len(self._zone(player.equipment_zone_id).card_ids) < 2:
                return
            worn = self._free_equipment(player_id)
            answer = "lose"
            if worn:
                answer = yield from self._ask(
                    player_id, "environment_stealth_rock", "隐形岩",
                    "你的装备区至少有两张牌：须弃置一张装备牌，否则失去1点体力。",
                    (ChoiceOption("lose", "失去1点体力", "pass"),
                     *(ChoiceOption(f"discard:{card_id}", self._card_label(card_id), "discard", card_id) for card_id in worn)),
                )
            if isinstance(answer, str) and answer.startswith("discard:"):
                card_id = answer.removeprefix("discard:")
                yield from self._discard_with_loss_triggers(card_id)
                self._append_log(f"隐形岩：{name}弃置装备区的【{self._definition(card_id).name}】。", cards=(card_id,))
            else:
                self._append_log(f"隐形岩：{name}失去1点体力。")
                yield from self.lose_hp(player_id, 1)

    def _heal_bell_rings(self, player: PlayerState, aura: Environment) -> AnyGenerator:
        """治愈铃声 at the preparation of its target after the one it was set in: the target's hazard and this aura
        are gone, then it draws a card where it is whole, else it recovers one."""
        player_id = player.player_id
        name = self._hero_name(player)
        self.remove_environment(player_id, "hazard", "被【治愈铃声】移除")
        self._environment_leaves(aura, "发动后移除")
        if player.hp < player.max_hp:
            self._append_log(f"治愈铃声：{name}回复1点体力。")
            yield from self.heal(player_id, 1)
        else:
            yield from self._environment_draw(player, 1, aura.name, f"治愈铃声：{name}未受伤，摸一张牌。")

    def _environment_end(self, player: PlayerState) -> AnyGenerator:
        """At the end of the turn of ``player``, after the skills of the end and before the environments are counted
        (the draft: 阶段结束效果先于环境到期): 大晴天, then 青草场地, then 毒菱."""
        if not self._environments:
            return
        player_id = player.player_id
        name = self._hero_name(player)
        weather = self._environments.get("weather")
        if (weather is not None and weather.kind_id in ("sunny_day", "sunny") and player_id not in weather.settled
                and player.hp < player.max_hp and len(self._zone(player.hand_zone_id).card_ids) >= player.hp):
            hand = self._free_hand(player_id)
            if hand:
                holder = self._legendary_holder(player_id, "dadi")
                answer = yield from self._ask(
                    player_id, "environment_sunny", "大晴天",
                    "你已受伤且手牌数不小于体力值：可弃置一张手牌并回复1点体力。",
                    (ChoiceOption("pass", "不弃置", "pass"),
                     *(ChoiceOption(f"discard:{card_id}", self._card_label(card_id), "discard", card_id) for card_id in hand),
                     *((
                         ChoiceOption("dadi", f"不弃置手牌，回复1点体力（{self._hero_name(self._player(holder))}的大地）", "heal"),)
                       if holder is not None else ()),
                    ),
                )
                if isinstance(answer, str) and answer.startswith("discard:"):
                    weather.settled.add(player_id)
                    card_id = answer.removeprefix("discard:")
                    yield from self._discard_with_loss_triggers(card_id)
                    self._append_log(f"大晴天：{name}弃置一张手牌并回复1点体力。", cards=(card_id,))
                    if not self.finished and player.alive:
                        yield from self.heal(player_id, 1)
                elif answer == "dadi" and holder is not None:
                    # 大地 (the pack L00): the cost is waived, the heal stays
                    weather.settled.add(player_id)
                    self.count_use(holder, "dadi", "round")
                    self._append_log(f"大地：{self._hero_name(self._player(holder))}发动，{name}不弃置手牌回复1点体力。")
                    if not self.finished and player.alive:
                        yield from self.heal(player_id, 1)
        if self.finished or not player.alive:
            return
        terrain = self._environments.get("terrain")
        if (terrain is not None and terrain.kind_id == "grassy_terrain" and player_id not in terrain.settled
                and player_id not in self._environment_dealt):
            choices = [ChoiceOption("pass", "不发动", "pass"), ChoiceOption("draw", "摸一张牌", "draw")]
            if player.hp < player.max_hp:
                choices.append(ChoiceOption("heal", "回复1点体力", "heal"))
            answer = yield from self._ask(player_id, "environment_grassy", "青草场地",
                                          "你本回合未造成伤害：可以选择摸一张牌或回复1点体力。", tuple(choices))
            if answer == "draw":
                terrain.settled.add(player_id)
                yield from self._environment_draw(player, 1, terrain.name, f"青草场地：{name}摸一张牌。")
            elif answer == "heal":
                terrain.settled.add(player_id)
                self._append_log(f"青草场地：{name}回复1点体力。")
                yield from self.heal(player_id, 1)
        if self.finished or not player.alive:
            return
        hazard = self.environment_of(player_id, "hazard")
        if (hazard is not None and hazard.kind_id == "toxic_spikes"
                and len(self._zone(player.hand_zone_id).card_ids) >= player.hp):
            hand = self._free_hand(player_id)
            if not hand:
                self._append_log(f"毒菱：{name}没有可弃置的手牌，失去1点体力。")
                yield from self.lose_hp(player_id, 1)
                return
            answer = yield from self._ask(
                player_id, "environment_toxic", "毒菱", "你的手牌数不小于体力值：须弃置一张手牌。",
                tuple(ChoiceOption(f"discard:{card_id}", self._card_label(card_id), "discard", card_id) for card_id in hand),
            )
            if isinstance(answer, str) and answer.startswith("discard:"):
                card_id = answer.removeprefix("discard:")
                yield from self._discard_with_loss_triggers(card_id)
                self._append_log(f"毒菱：{name}弃置一张手牌。", cards=(card_id,))

    def _environment_draw(self, player: PlayerState, count: int, name: str, line: str) -> AnyGenerator:
        """A character draws by an environment: the line is told to it alone, as any draw is, and the skills hear that
        cards were obtained."""
        player_id = player.player_id
        drawn = self._draw_cards(count, name)
        if not drawn:
            return
        for card_id in drawn:
            self._move(card_id, player.hand_zone_id, owner_id=player_id, controller_id=player_id,
                       visibility=Visibility.OWNER_ONLY)
        self._append_log(line, private_to=(player_id,))
        yield from self.fire("cards_obtained", only=player_id, cards=tuple(drawn), how="environment")

    # -- using cards -----------------------------------------------------------------------------------------------

    def environment_targets(self, source_id: str, kind_id: str) -> tuple[str, ...] | None:
        """Whom an environment of the kind may be set on now by ``source_id``: the characters alive of the slot it
        would take, without those where the same name stands, and (a hazard) without those 神秘守护 keeps the hazards of
        others off.  ``()`` for a weather or a terrain, which name nobody -- and None where one of the same name stands
        there already (the draft: 已有同名环境时不可重复设置或使用)."""
        kind = CARD_KIND_BY_ID[kind_id]
        subtype = kind.subtype
        if subtype in GLOBAL:
            return () if self.environment_kind(None, subtype) != kind_id else None
        found = []
        for player in self.live_players():
            standing = self.environment_of(player.player_id, subtype)
            if standing is not None and standing.kind_id == kind_id:
                continue
            if (subtype == "hazard" and player.player_id != source_id
                    and self.environment_kind(player.player_id, "aura") == "safeguard"):
                continue
            found.append(player.player_id)
        return tuple(found)

    def environment_cleared_by_spin(self, player_id: str) -> bool:
        """Whether 高速旋转 may be used: there is a hazard over the player (the draft: 须有钉子才能使用)."""
        return self.environment_of(player_id, "hazard") is not None

    def environment_clears_defog(self, player_id: str) -> tuple[bool, tuple[str, ...]]:
        """What 清除浓雾 may clear: whether there is a terrain, and who has a local environment (the draft: 须有可移除
        目标)."""
        anyone = tuple(other.player_id for other in self.live_players()
                       if self.environment_of(other.player_id, "hazard") is not None
                       or self.environment_of(other.player_id, "aura") is not None)
        return "terrain" in self._environments, anyone

    def _environment_use(self, actor: PlayerState, card_id: str, kind_id: str, target_id: str | None) -> AnyGenerator:
        """An environment card that was used: the card is set in its slot."""
        self.set_environment(kind_id, actor.player_id, target_id, card_id=card_id)
        if self._environments:
            yield from self.settle()

    def _environment_spin(self, actor: PlayerState) -> AnyGenerator:
        """高速旋转: the hazard over the player is gone, then it draws a card."""
        if self.remove_environment(actor.player_id, "hazard", "被【高速旋转】移除"):
            yield from self._environment_draw(actor, 1, "高速旋转", f"高速旋转：{self._hero_name(actor)}摸一张牌。")

    def _environment_defog(self, actor: PlayerState, target_id: str | None) -> AnyGenerator:
        """清除浓雾: the terrain, or every local environment of the character named."""
        if target_id is None:
            self.remove_environment(None, "terrain", "被【清除浓雾】移除")
            return
        name = self._hero_name(self._player(target_id))
        gone = []
        for subtype in LOCAL:
            kind_id = self.environment_kind(target_id, subtype)
            if kind_id is not None and self.remove_environment(target_id, subtype, "被【清除浓雾】移除"):
                gone.append(CARD_KIND_BY_ID[kind_id].name)
        if gone:
            self._append_log(f"清除浓雾：{name}的{'、'.join(f'【{word}】' for word in gone)}被移除。")

    def _environment_card_resolved(self, player_id: str, display_kind: str) -> AnyGenerator:
        """A card was used and settled (``_use_resolving_card``).  电气场地: the third card a character uses in its
        own play phase draws one -- each play phase of its own, an extra one too."""
        terrain = self._environments.get("terrain")
        if terrain is None or terrain.kind_id != "electric_terrain":
            return
        if player_id != self.state.current_player_id or self.state.phase is not GamePhase.PLAY:
            return
        key = (self._play_serial, player_id)
        used = self._environment_uses.get(key, 0) + 1
        self._environment_uses[key] = used
        if used == 3:
            yield from self._environment_draw(self._player(player_id), 1, terrain.name,
                                              f"电气场地：{self._hero_name(self._player(player_id))}使用第三张牌，摸一张牌。")

    def environment_prevents(self, source_id: str | None, target_id: str) -> bool:
        """精神场地: what a character deals outside its own turn is prevented outright (2026-12-26, the user's word:
        当一名角色于其回合外造成伤害时，防止之 -- the ban on using a damage card out of the turn gives way to this).
        Asked at the door of ``damage_gate``, before any skill has a say.  What no seat dealt -- the 闪电's judgement --
        is nobody's to prevent; what the turn's own seat deals stands.  What another's turn brings out of a seat -- the
        杀 a 决斗 is answered with, the one 借刀杀人 forces out -- is dealt out of that seat's turn, and is prevented."""
        if not self._environments or source_id is None:
            return False
        terrain = self._environments.get("terrain")
        if terrain is None or terrain.kind_id != "psychic_terrain":
            return False
        if source_id == self.state.current_player_id:
            return False
        self._append_log(f"精神场地：{self._hero_name(self._player(source_id))}于自己的回合外造成的伤害被防止。")
        return True

    # -- what is asked of the table -------------------------------------------------------------------------------

    def _environment_widens(self, player_id: str) -> bool:
        """黏黏网 over the character: it is one further from everyone."""
        return self.environment_kind(player_id, "hazard") == "sticky_web"

    def environment_cuts(self, source_id: str | None, target_id: str, amount: int, card_id: str | None,
                         damage_kind) -> int:
        """``amount`` as the environments would have it, asked where damage is dealt after the skills said how much
        and before the least it may be (``rules.damage_gate``): 薄雾场地 takes one off the first blow of more than one
        each character takes in a turn.  Asked of the skills' floor after it, so 净体 holds of it too (the draft: 净体
        额外抵抗环境减伤).  Says nothing: the line is ``environment_cut_told``'s, written once that floor is asked."""
        if not self._environments or amount <= 1 or target_id in self._environment_misty_done:
            return amount
        terrain = self._environments.get("terrain")
        if terrain is None or terrain.kind_id != "misty_terrain":
            return amount
        self._environment_misty_done.add(target_id)
        return amount - 1

    def environment_cut_told(self, target_id: str, before: int, after_cut: int, after_floor: int) -> None:
        """The line of what ``environment_cuts`` took off (``before`` the blow, ``after_cut`` what the environments left,
        ``after_floor`` what the skills' least made of it): a cut a skill held back -- 净体's, the damage it deals being
        what it was -- is said to have been resisted, not to have happened."""
        if after_cut >= before:
            return
        name = self._hero_name(self._player(target_id))
        if after_floor > after_cut:
            self._append_log(f"薄雾场地：{name}本回合首次将受到的大于1点的伤害−1，环境的减伤被抵抗。")
        else:
            self._append_log(f"薄雾场地：{name}本回合首次将受到的大于1点的伤害−1。")

    def environment_keeps(self, timing: str, event, before: Any) -> Any:
        """What a skill's answer is kept at by the environments (``rules.modify`` for the two amounts of damage, with
        ``timing`` ``"mod_damage_amount"`` or ``"mod_damage_fixed"``; ``rules.fire`` for ``before_damage``): under 黑雾
        a character's own skill raises nothing it deals and lowers nothing it takes -- what another's skill does, what
        is prevented or held to a least, and the hurt it brings on itself, stand (the draft: 黑雾仅禁止自身技能的指定
        方向数值修正)."""
        now = getattr(event, "amount") if timing == "before_damage" else event.value
        if not self._environments or now == before:
            return now
        target, source = getattr(event, "target", None), getattr(event, "source", None)
        if event.who == target and now < before and self.environment_kind(target, "aura") == "haze":
            self._append_log(f"黑雾：{self._hero_name(self._player(event.who))}不能通过自身技能减少其受到的伤害。")
            return before
        if event.who == source and now > before and self.environment_kind(source, "aura") == "haze":
            self._append_log(f"黑雾：{self._hero_name(self._player(event.who))}不能通过自身技能增加其造成的伤害。")
            return before
        return now

    def _environment_mist_keeps(self, card_id: str, how: str | None) -> Generator[Any, Any, bool]:
        """白雾 over the holder of the card: a skill of another character's is about to make a card of its areas
        leave, and it may call the move off -- once a turn.  True where it was called off and the card stays.  A card
        that is only shown is not one leaving (the draft: 白雾只保护常规区域)."""
        if not self._environments or how == "shown":
            return False
        card = self.state.cards.get(card_id)
        zone = self.state.zones.get(card.zone_id) if card is not None else None
        if zone is None or zone.kind not in {ZoneKind.HAND, ZoneKind.EQUIPMENT, ZoneKind.JUDGMENT}:
            return False
        holder = zone.owner_id
        if (holder is None or holder in self._environment_mist_done
                or self.environment_kind(holder, "aura") != "mist"):
            return False
        if not self._skill_owners or self._skill_owners[-1] == holder:
            return False
        answer = yield from self._ask(
            holder, "environment_mist", "白雾",
            f"其他角色的技能将令你区域内的【{self._definition(card_id).name}】离开：可以取消此次移动（每回合限一次）。",
            (ChoiceOption("cancel", "取消此次移动", "yes"), ChoiceOption("pass", "不取消", "pass")),
            context={"card_id": card_id},
        )
        if answer != "cancel":
            return False
        self._environment_mist_done.add(holder)
        self._append_log(f"白雾：{self._hero_name(self._player(holder))}取消此次移动。")
        return True

    def _environment_safeguard(self, player: PlayerState, delayed_id: str) -> Generator[Any, Any, bool]:
        """神秘守护 over the character, before a delayed trick of its judgement area is judged: it may throw the card
        out, and the aura goes with it.  True where it did."""
        player_id = player.player_id
        aura = self.environment_of(player_id, "aura")
        if aura is None or aura.kind_id != "safeguard":
            return False
        card = self._definition(delayed_id).name
        answer = yield from self._ask(
            player_id, "environment_safeguard", "神秘守护",
            f"判定前：可弃置判定区的【{card}】并移除此光环。",
            (ChoiceOption("clear", f"弃置【{card}】并移除此光环", "yes"), ChoiceOption("pass", "不发动", "pass")),
            # what the card is judged as (a diamond card 国色 lent as a 乐不思蜀 is one): the computer reads the trick
            # by its kind, never off the sentence
            context={"card_id": delayed_id, "kind": self._delayed_kind(delayed_id)},
        )
        if answer != "clear":
            return False
        self._discard_card(delayed_id)
        self._append_log(f"神秘守护：{self._hero_name(player)}弃置判定区的【{card}】。")
        self._environment_leaves(aura, "发动后移除")
        return True

    # -- moved ----------------------------------------------------------------------------------------------------

    def environments_movable(self) -> tuple[tuple[str, str, str], ...]:
        """The local environments that stand, each as its slot, its kind and whom it stands over (忍蛙's 变幻 moves one)."""
        return tuple((slot, environment.kind_id, environment.target_id)
                     for slot, environment in self.environments_standing() if environment.subtype in LOCAL)

    def environment_move_targets(self, slot_id: str) -> tuple[str, ...]:
        """Whom the local environment in the slot may be moved to by the skill running: another character alive, where
        the same name does not stand -- and, for a hazard, not one 神秘守护 keeps the hazards of others off."""
        environment = self._environments.get(slot_id)
        if environment is None:
            return ()
        mover = self._skill_owners[-1] if self._skill_owners else None
        found = []
        for player in self.live_players():
            if player.player_id == environment.target_id:
                continue
            standing = self.environment_of(player.player_id, environment.subtype)
            if standing is not None and standing.kind_id == environment.kind_id:
                continue
            if (environment.subtype == "hazard" and mover is not None and mover != player.player_id
                    and self.environment_kind(player.player_id, "aura") == "safeguard"):
                continue
            found.append(player.player_id)
        return tuple(found)

    def move_environment(self, slot_id: str, target_id: str) -> bool:
        """The local environment in ``slot_id`` stands over ``target_id`` from now (忍蛙's 变幻; the draft's 环境移动):
        who set it, its card and what has settled under it are as they were, and it is counted by the new target's
        turns, as many as it had left.  What stood in the new slot of another name is gone first.  False where it
        may not be moved there."""
        environment = self._environments.get(slot_id)
        if (environment is None or environment.subtype not in LOCAL or target_id not in self.environment_move_targets(slot_id)):
            return False
        del self._environments[slot_id]
        new_slot = f"{target_id}.{environment.subtype}"
        standing = self._environments.get(new_slot)
        if standing is not None:
            self._environment_leaves(standing, f"被【{environment.name}】覆盖")
        holder = environment.target_id
        environment.target_id = target_id
        if environment.kind_id == "heal_bell":
            environment.placed_turn = self.state.turn_number       # it waits for its new target's next preparation
        self.state.zones.setdefault(new_slot, ZoneState(new_slot, ZoneKind.ENVIRONMENT, target_id))
        self._environments[new_slot] = environment
        card = self.state.cards.get(environment.card_id) if environment.card_id is not None else None
        if card is not None:
            self._move(card.card_id, new_slot, owner_id=target_id, controller_id=target_id, visibility=Visibility.PUBLIC)
        self._append_log(f"【{environment.name}】从{self._hero_name(self._player(holder))}处移至{self._hero_name(self._player(target_id))}处"
                         f"（{self._environment_lasts(environment)}）。")
        return True

    def _environment_dismantled(self, target_id: str, card_id: str) -> None:
        """过河拆桥 names a card of a character's environment area: the environment it is goes with it."""
        for subtype in LOCAL:
            environment = self.environment_of(target_id, subtype)
            if environment is not None and environment.card_id == card_id:
                self._environment_leaves(environment, f"被过河拆桥从{self._hero_name(self._player(target_id))}的区域移除")
                return
