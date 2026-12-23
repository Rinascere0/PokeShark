"""玛狃拉 (weavile)."""

from __future__ import annotations

from pokeshark.data.cards import is_kill_kind
from pokeshark.engine.skills import AnyGenerator, Skill, Slot, register


@register
class Yanggong(Skill):
    """佯攻: 出牌阶段，你可将一张牌背面朝上声明为【杀】并使用，目标可选择是否打出【闪】响应之，然后你明置
    之。若此【杀】为假，且目标响应，则此【杀】变为真并仍然有效，且不计入使用次数；反之，此牌失效，且计入
    使用次数。若此【杀】为真，则按【杀】结算之。每阶段限一次。"""

    id = "yanggong"
    opens = True                             # the button opens it; its 段 asks for the card, then the seats
    limit = "play"
    offensive = True
    ai_value = 70
    ai_feature = "kill"

    def targets(self, g, player_id: str) -> tuple[str, ...]:
        if not g.hand(player_id) or not g._can_use_kill(player_id):
            return ()
        return g.card_targets(player_id, "sha")

    def ai_want(self, view) -> bool:
        own = next(player for player in view.players if player.player_id == view.viewer_id)
        return own.hand_count >= 3

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        """The card first and the seat after it, as the text says, in one 段 for the person (2026-12-21, the user's
        rule: 遵从技能的顺序逻辑); a computer names the seat with the button and is asked for the card."""
        if target_id is not None and not g.alive(target_id):
            return
        card, seats = yield from g.ask_segment(
            self, player_id,
            Slot.cards(g.prompt_of(self, player_id, step="card"), self.name,
                       lambda before, named: f"将一张牌背面朝上声明为【杀】对{g.name(named[0])}使用。" if named
                       else "将一张牌背面朝上声明为【杀】使用。",
                       g.hand(player_id), category="use", pick="least"),
            Slot.seats(f"{self.id}:seat", self.name, "选择此【杀】的目标。", lambda before, named: g.card_targets(player_id, "sha"),
                       holds=True),
            seats=(target_id,) if target_id else ())
        if not card or not seats:
            return
        target_id = seats[0]
        card_id = card[0]
        g.say(self, player_id, f"将一张牌背面朝上声明为【杀】对{g.name(target_id)}使用")
        yield from g.present("play", player_id, target_ids=(target_id,), label=f"{g.name(player_id)}背面朝上声明使用【杀】")
        dodged = yield from g._ask_flash(target_id, player_id, None)
        if g.finished:
            return
        yield from g.reveal(player_id, card_id)
        real = is_kill_kind(g.card_kind(card_id))
        g.set_flag(player_id, "yanggong", True)
        if real and not dodged:
            yield from g.use_card(player_id, card_id, (target_id,), skill=self)       # 按杀结算
        elif not real and dodged:
            g.say(self, player_id, "此【杀】为假且目标响应了：变为真并仍然有效，不计入使用次数")
            yield from g.use_card(player_id, card_id, (target_id,), as_kind="sha", skill=self)
            g._kill_uses[player_id] = max(0, g._kill_uses.get(player_id, 0) - 1)
        elif real:
            g.say(self, player_id, "此【杀】为真：已被【闪】抵消，计入使用次数")      # the 闪 that was played stands
            g._kill_uses[player_id] = g._kill_uses.get(player_id, 0) + 1
            g._played_kill_this_turn.add(player_id)
            if g.in_resolving(card_id):
                g._discard_card(card_id)
        else:
            g.say(self, player_id, "此【杀】为假且目标未响应：此牌失效，且计入使用次数")
            g._kill_uses[player_id] = g._kill_uses.get(player_id, 0) + 1
            g._played_kill_this_turn.add(player_id)
            if g.in_resolving(card_id):
                g._discard_card(card_id)
        g.set_flag(player_id, "yanggong", None)

    def is_unavoidable(self, g, ev) -> bool:
        return ev.source == ev.who and ev.by == self.id and bool(g.flag(ev.who, "yanggong"))


@register
class Yapo(Skill):
    """压迫: 锁定技，其他角色每回复一点体力时，须弃置一张牌。"""

    id = "yapo"
    kind = "locked"

    def on_recovered(self, g, ev) -> AnyGenerator:
        if ev.player == ev.who or not g.alive(ev.who) or not g.applies(self, ev.who, ev.player):
            return
        mine = g.areas(ev.player)
        if not mine:
            return
        lost = yield from g.ask_cards(ev.player, g.prompt_of(self, ev.player, step="discard"), self.name,
                                      f"{g.name(ev.who)}发动压迫；须弃置一张牌。", mine, category="discard", pick="least")
        g.say(self, ev.who, f"{g.name(ev.player)}弃置{g.named(lost)}", lost)
        yield from g.discard_of(ev.player, lost)
