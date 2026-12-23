"""皮可西 (clefable)."""

from __future__ import annotations

from pokeshark.engine.segments import Slot
from pokeshark.engine.skills import AnyGenerator, Skill, register

CATEGORY_WORDS = {"basic": "基本牌", "trick": "锦囊牌", "equipment": "装备牌", "environment": "环境牌"}
"""Only ever said to the players, never compared."""


@register
class Zhangsheng(Skill):
    """掌声: 每回合限一次，当你成为一张牌的目标时，你可令其使用者本回合只能使用与此牌类别相同的牌。"""

    id = "zhangsheng"

    def on_card_targeted(self, g, ev) -> AnyGenerator:
        if (ev.target != ev.who or ev.source in (None, ev.who) or not ev.cards
                or g.times_used(ev.who, self.id, "turn")):
            return
        category = g.card_category(ev.cards[0])
        if not (yield from g.ask_yes(self, ev.who,
                                     f"{g.name(ev.source)}指定了你为目标；可以令其本回合只能使用{CATEGORY_WORDS[category]}。")):
            return
        g.count_use(ev.who, self.id, "turn")
        g.set_flag(ev.source, "zhangsheng_category", category, until="turn")
        g.say(self, ev.who, f"{g.name(ev.source)}本回合只能使用{CATEGORY_WORDS[category]}")

    def mod_can_use_card(self, g, ev) -> Any:
        """The engine asks of every hand card the player may use: one that is not of the clapping category stays
        closed (the flag 掌声 laid on the user says which category it is)."""
        locked = g.flag(ev.player, "zhangsheng_category")
        if locked and ev.category != locked:
            return False
        return ev.value


@register
class Yueguang(Skill):
    """月光: 出牌阶段限一次，你可弃置一张牌并判定：若为红色，令一名角色回复1点体力并摸一张牌；若为黑色，
    令一名角色获得判定牌。"""

    id = "yueguang"
    limit = "phase"

    def ready(self, g, player_id: str) -> bool:
        return bool(g.areas(player_id))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        areas = g.areas(player_id)
        if not areas:
            return
        card = yield from g.ask_cards(player_id, f"{self.id}:pay", self.name, "弃置一张牌并判定。", areas,
                                      category="discard", pick="least")
        if not card:
            return
        g.say(self, player_id, "弃置一张牌并判定", (card[0],))
        yield from g.discard_of(player_id, (card[0],), skill=self)
        if g.finished:
            return
        shown = yield from g.judge(player_id, self.name)
        if shown is None or g.finished:
            return
        seats = g.seats(others_of=player_id)
        if g.color(shown) == "red":
            chosen = yield from self._moon_target(g, player_id, f"{self.id}:heal",
                                                  "判定牌为红色：令一名角色回复1点体力并摸一张牌。", seats)
            seat = chosen[0]
            if g.alive(seat):
                g.say(self, player_id, f"令{g.name(seat)}回复1点体力并摸一张牌")
                yield from g.heal(seat, 1)
                if not g.finished:
                    yield from g.draw(seat, 1, self.name)
        else:
            chosen = yield from self._moon_target(g, player_id, f"{self.id}:give",
                                                  "判定牌为黑色：令一名角色获得判定牌。", seats)
            seat = chosen[0]
            if g.alive(seat):
                g.say(self, player_id, f"令{g.name(seat)}获得判定牌", (shown,))
                yield from g.obtain(seat, shown, self.name)

    def _moon_target(self, g, player_id: str, kind: str, message: str, seats: tuple[str, ...]) -> AnyGenerator:
        """Whom the judged card works on, as one 段 of its own (2026-12-22, the user's rule: the choice after the
        judgement is the 段 the 分水岭 leaves, asked 点名牌 → 确定; the judge itself has happened, so the 段 has no
        取消).  A computer seat is asked the seat as it always was."""
        (chosen,) = yield from g.ask_segment(
            self, player_id,
            Slot.seats(kind, self.name, message, seats, least=1, most=1, pick="ally"),
            cancel=False,
        )
        return chosen
