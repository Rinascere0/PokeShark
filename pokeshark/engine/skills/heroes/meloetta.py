"""美洛耶塔 (meloetta): 舞步 converts a card by its toggle side; 节拍 settles a card once more."""

from __future__ import annotations

from pokeshark.data.cards import is_kill_kind
from pokeshark.engine.segments import Declined, Slot
from pokeshark.engine.skills import AnyGenerator, Skill, register

RE_RESOLVABLE = ("sha", "duel", "dismantle", "steal", "barbarians", "arrows", "tao", "fire_attack", "iron_chain")
"""The kinds whose settlement can be run once more against one seat (节拍).  借刀杀人 names two seats and the
delayed tricks settle at their judgement: neither is among them.  The 桃 joined on 2026-12-17 (the user's word:
舞步杀后使用桃没有结算两次桃) -- its settlement heals its user, so the extra one heals again.  The 火攻 joined on
2026-12-24 (PENDING 125): its seat shows a card once more, and the user may throw one of that suit away for the
damage again.  铁索连环 joined on 2026-12-24 (the user's word: 发动): settled a second time it unties what the
first settlement tied -- which is what settling the card once more does."""

BASIC_KINDS = ("sha", "sha_fire", "sha_thunder", "shan", "tao")
TRICK_KINDS = ("duel", "dismantle", "steal", "indulgence", "bingliang", "borrow_sword", "lightning",
               "draw_two", "barbarians", "arrows", "peach_garden", "harvest", "negate", "fire_attack", "iron_chain")
"""The kinds of a use with no card of its own (视为使用): the game's basic kinds -- the 火杀 and the 雷杀 are 【杀】
since 2026-12-24 (PENDING 125: a use is resolved under the card's own kind, and neither was counted) -- and its
tricks, 兵粮寸断, 火攻 and 铁索连环 among them."""


def is_resolvable(kind_id: str) -> bool:
    """Whether a card used as ``kind_id`` may be settled once more (节拍): a 杀 of any of its kinds, or one of
    ``RE_RESOLVABLE``.  A 火杀 and a 雷杀 are settled again as the fire and the thunder they are (the rules read it
    off the kind)."""
    return is_kill_kind(kind_id) or kind_id in RE_RESOLVABLE


def _category(g, ev) -> str | None:
    """What category the use was of: what the card was used AS, not what it is (2026-12-17, the user's word:
    the 杀 of 舞步 is a basic use whatever card stood for it, so a 桃 after it is the second basic)."""
    if ev.kind in BASIC_KINDS:
        return "basic"
    if ev.kind in TRICK_KINDS:
        return "trick"
    return None


@register
class Wubu(Skill):
    """舞步: 转换技，阳：出牌阶段限一次，你可将一张非基本牌当【杀】使用；阴：出牌阶段限一次，
    你可将一张基本牌当【决斗】使用。

    The draft's 阳 offers 【酒】或【杀】: the game had no 【酒】 then, and the side offered the 杀 alone
    (a ruling of 2026-12-15, stage 4); the 军争篇 brought the drink (2026-12-23), and the draft's two
    conversions both stand again (2027-01-01, PENDING 135: the user's word to finish the pending list).
    The drink's once-a-play-phase limit is the engine's own (the conversion is gated like a natural one).
    The side switches where a conversion was used."""

    id = "wubu"
    offensive = True

    def uses_as(self, g, player_id: str, card_id: str) -> tuple[str, ...]:
        side = g.toggle_side(player_id, self.id)
        category = g.card_category(card_id)
        if side == "yang" and category != "basic" and not g.times_used(player_id, "wubu:yang", "play"):
            return ("jiu", "sha")
        if side == "yin" and category == "basic" and not g.times_used(player_id, "wubu:yin", "play"):
            return ("duel",)
        return ()

    def on_card_committed(self, g, ev) -> None:
        if ev.player != ev.who or ev.by != self.id or not ev.cards:
            return
        if ev.kind == "sha":
            g.count_use(ev.who, "wubu:yang", "play")
        else:
            g.count_use(ev.who, "wubu:yin", "play")
        side = g.switch_toggle(ev.who, self.id)
        g.say(self, ev.who, f"舞步转为{'阳' if side == 'yang' else '阴'}")


@register
class Jiepai(Skill):
    """节拍: 每回合限一次，当你第二次使用某一类别的基本牌或锦囊牌时，你可令此牌对其中一名目标额外结算一次。

    The count reads what the card was used as (舞步's 杀 is a basic use), and the 桃 may be the card settled
    once more: its target is its user, so the extra settlement heals again (2026-12-17, the user's word)."""

    id = "jiepai"
    offensive = True

    def on_card_resolved(self, g, ev) -> AnyGenerator:
        # the extra settlement follows the card's own (the draft: 结算后); a card voided as it was committed
        # never resolves, so it neither counts nor triggers
        if ev.player != ev.who or ev.how != "use" or not ev.targets or g.finished or not g.alive(ev.who):
            return
        category = _category(g, ev)
        if category not in ("basic", "trick"):
            return
        g.count_use(ev.who, f"jiepai:{category}", "turn")
        if (g.times_used(ev.who, f"jiepai:{category}", "turn") != 2 or not is_resolvable(ev.kind)
                or g.times_used(ev.who, "jiepai:go", "turn")):
            return
        if ev.kind == "tao":
            # the 桃's target is its user (the extra settlement heals again): nothing is left to choose -- yes or no
            if not (yield from g.ask_yes(self, ev.who, "是否发动【节拍】：第二次使用这一类别的牌；可令此桃对目标额外结算一次。")):
                return
            seat = (ev.who,)
        else:
            seat = yield from self._re_seat(g, ev)
            if not seat:
                return                                  # 不发动: the turn's extra settlement is not spent
        g.count_use(ev.who, "jiepai:go", "turn")
        if seat:
            g.say(self, ev.who, f"节拍：对{g.name(seat[0])}额外结算一次")
            yield from g.re_resolve(ev.kind, ev.who, seat[0], cards=ev.cards, skill=self)

    def _re_seat(self, g, ev) -> AnyGenerator:
        """Whom the second card of the turn's category settles on again, as one 段 of its own (2026-12-22, the
        user's rule: the choices between two effects are asked in one question, 点名牌 → 确定): the 桃 names its
        user and is asked yes or no, this one is a seat of its own.  A computer seat is asked the seat as it
        always was (its way to choose nothing among its options in the place's ``asked``)."""
        try:
            (seat,) = yield from g.ask_segment(
                self, ev.who,
                Slot.seats(g.prompt_of(self, ev.who, step="target"), self.name,
                           "是否发动【节拍】：第二次使用这一类别的牌；可令此牌对其中一名目标额外结算一次。", ev.targets, least=1,
                           most=1, pick="enemy", asked={"optional": True, "want": True}),
            )
        except Declined:
            return ()
        return seat
