"""勾魂眼 (sableye)."""

from __future__ import annotations

from pokeshark.data.cards import CARD_KIND_BY_ID
from pokeshark.engine.skills import AnyGenerator, Skill, register
from pokeshark.engine.skills.kit import IMMEDIATE_TRICKS


@register
class Ezuo(Skill):
    """恶作: 在合理的时机，你可将一张红色基本牌当任意非延时锦囊使用或打出。若有其他角色被此牌造成伤害，
    这些角色可依次选择视为对你使用一张【杀】。每阶段限一次。"""

    id = "ezuo"
    limit = "play"
    offensive = True
    ai_value = 70

    def ready(self, g, player_id: str) -> bool:
        return bool(g.cards_of(player_id, category="basic", color="red"))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        reds = g.cards_of(player_id, category="basic", color="red")
        chosen = yield from g.ask_cards(player_id, g.prompt_of(self, player_id, step="card"), self.name,
                                        "将一张红色基本牌当非延时锦囊使用。", reds, category="use", pick="least")
        if not chosen:
            return
        card_id = chosen[0]
        kind = yield from g.ask_one(player_id, g.prompt_of(self, player_id, step="kind"), self.name, "当哪种锦囊牌使用？",
                                    tuple((item, f"当【{CARD_KIND_BY_ID[item].name}】使用", item)
                                          for item in IMMEDIATE_TRICKS if item != "negate"), pick="duel")
        targets = yield from g.ask_card_targets(player_id, g.prompt_of(self, player_id, step="target"), self.name,
                                                f"将{g.card_word(card_id)}当【{CARD_KIND_BY_ID[kind].name}】用于…", card_id,
                                                as_kind=kind)
        if targets is None:
            return
        g.set_flag(player_id, "ezuo_card", card_id, until="turn")
        g.set_flag(player_id, "ezuo_hurt", (), until="turn")
        yield from g.use_card(player_id, card_id, targets, as_kind=kind, skill=self)
        hurt, card_id = g.flag(player_id, "ezuo_hurt") or (), g.flag(player_id, "ezuo_card")
        g.set_flag(player_id, "ezuo_card", None)
        g.set_flag(player_id, "ezuo_hurt", None)
        for seat in dict.fromkeys(hurt):
            if g.alive(seat) and g.alive(player_id) and (yield from g.ask_yes(
                    self, seat, f"被{g.card_word(card_id)}造成伤害；可以视为对{g.name(player_id)}使用一张【杀】。", as_other=True)):
                yield from g.use_as(seat, "sha", (), (player_id,), skill=self, said=False)

    def on_dealt_damage(self, g, ev) -> None:
        aimed = g.flag(ev.who, "ezuo_card")
        if (ev.source == ev.who and aimed and ev.cards and ev.cards[0] == aimed and ev.target != ev.who
                and ev.target not in (g.flag(ev.who, "ezuo_hurt") or ())):
            g.set_flag(ev.who, "ezuo_hurt", [*(g.flag(ev.who, "ezuo_hurt") or ()), ev.target], until="turn")

    def as_response(self, g, player_id: str, kind: str) -> tuple[tuple[str, str], ...]:
        if kind != "negate" or g.times_used(player_id, self.id, "play"):
            return ()
        return tuple((card_id, "当【无懈可击】打出") for card_id in g.areas(player_id)
                     if g.card_category(card_id) == "basic" and g.color(card_id) == "red")

    def respond(self, g, player_id: str, kind: str, card_id: str) -> AnyGenerator:
        g.count_use(player_id, self.id, "play")
        return card_id
        yield  # noqa: RUF029


@register
class Mozhuang(Skill):
    """魔装: 锁定技，当你成为任意非延时锦囊的目标时，将目标转移为使用者。"""

    id = "mozhuang"
    kind = "locked"

    def on_card_targeted(self, g, ev) -> None:
        if (ev.target != ev.who or ev.source in (None, ev.who)
                or ev.kind not in ("duel", "dismantle", "steal", "indulgence")):
            return
        if not g.applies(self, ev.who, ev.source):
            return
        g.say(self, ev.who, f"将目标转移为{g.name(ev.source)}")
        ev.target = ev.source
