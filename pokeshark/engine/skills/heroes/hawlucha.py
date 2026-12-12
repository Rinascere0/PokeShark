"""摔角鹰人 (hawlucha)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register
from pokeshark.engine.state import GamePhase


@register
class Zashua(Skill):
    """杂耍: 你可将区域内任一张牌当【杀】使用或打出，且使用时可为此【杀】增加至多两个额外的目标。若此牌是
    你装备区内最后一张牌，此【杀】伤害+1。"""

    id = "zashua"
    ai_value = 85
    ai_feature = "kill"
    offensive = True

    def as_response(self, g, player_id: str, kind: str) -> tuple[tuple[str, str], ...]:
        if kind not in ("sha", "shan"):
            return ()
        return tuple((card_id, f"当【{g.kind_name(kind)}】打出") for card_id in g.areas(player_id)
                     if g.card_kind(card_id) != kind)

    def targets(self, g, player_id: str) -> tuple[str, ...]:
        mine = g.areas(player_id)
        if not mine or not g._can_use_kill(player_id):
            return ()
        return tuple(seat for seat in g.seats(others_of=player_id)
                     if any(g.is_kill_target(player_id, seat, card_id) for card_id in mine))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        usable = tuple(card_id for card_id in g.areas(player_id) if g.is_kill_target(player_id, target_id, card_id))
        chosen = yield from g.ask_cards(player_id, f"{self.id}:card", self.name,
                                        f"将一张牌当【杀】对{g.name(target_id)}使用。", usable, category="use", pick="least")
        if not chosen:
            return
        card_id = chosen[0]
        more = yield from g.ask_seats(player_id, f"{self.id}:extra", self.name, "可为此【杀】增加至多两个额外的目标。",
                                      tuple(seat for seat in g.seats(others_of=player_id) if seat != target_id
                                            and g.is_kill_target(player_id, seat, card_id)),
                                      most=2, optional=True)
        last = card_id in g.equipment(player_id) and len(g.equipment(player_id)) == 1
        g.set_flag(player_id, "zashua_last", last)
        g.say(self, player_id, f"将{g.card_word(card_id)}当【杀】对{g.name(target_id)}使用", (card_id,))
        yield from g.use_as(player_id, "sha", card_id, (target_id, *more), skill=self)
        g.set_flag(player_id, "zashua_last", None)

    def mod_damage_amount(self, g, ev) -> int:
        if ev.source != ev.who or ev.by != self.id or not g.flag(ev.who, "zashua_last"):
            return ev.value
        g.say(self, ev.who, "此牌是装备区内最后一张牌，伤害+1")
        g.set_flag(ev.who, "zashua_last", None)
        return int(ev.value) + 1


@register
class Qingshen(Skill):
    """轻身: 当你失去装备区最后一张牌时，若于你回合内，你于该阶段结束后，可以执行一个额外的出牌阶段；
    若于你回合外，你可以立即摸两张牌。"""

    id = "qingshen"

    def on_card_left(self, g, ev) -> AnyGenerator:
        if not ev.equip or g.equipment(ev.who) or ev.how == "shown":
            return
        if g.in_own_turn(ev.who):
            if g.state.phase is not GamePhase.PLAY:
                return          # an extra play phase follows the play phase; there is none to follow here
            if (yield from g.ask_yes(self, ev.who, "失去了装备区最后一张牌；该阶段结束后可以执行一个额外的出牌阶段。")):
                g.say(self, ev.who, "该阶段结束后执行一个额外的出牌阶段")
                g.extra_play_phase(ev.who)
            return
        if (yield from g.ask_yes(self, ev.who, "失去了装备区最后一张牌；可以摸两张牌。")):
            g.say(self, ev.who, "摸两张牌")
            yield from g.draw(ev.who, 2, self.name)
