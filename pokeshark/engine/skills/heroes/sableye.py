"""勾魂眼 (sableye)."""

from __future__ import annotations

from pokeshark.data.cards import CARD_KIND_BY_ID
from pokeshark.engine.skills import AnyGenerator, Skill, Slot, register
from pokeshark.engine.skills.kit import IMMEDIATE_TRICKS

NAMED = ("duel", "dismantle", "steal", "indulgence", "borrow_sword", "fire_attack", "iron_chain")
"""The tricks of 恶作 that name somebody when they are used (the others name nobody: the place of their targets
is not on that way of the 段).  火攻 and 铁索连环 are among them since 2026-12-24 (PENDING 125: the 军争 tricks were
not among what the skill could be): 火攻 names one seat, 铁索连环 one and may name one more (``whom_else``).  The same
day the chain came to name its seats (the user's word: 铁索应该有目标), so 魔装 turns it where it names the hero alone
where it names the hero alone."""


@register
class Ezuo(Skill):
    """恶作: 每回合限一次，你可将一张红色基本牌当任意非延时锦囊使用或打出。此牌结算后，因此受伤的其他
    角色可依次视为对你使用【杀】。"""

    id = "ezuo"
    limit = "turn"
    opens = True                             # the button opens it; its 段 asks for the card, the trick, whom, the aim
    offensive = True
    ai_value = 70

    def ready(self, g, player_id: str) -> bool:
        return bool(g.cards_of(player_id, category="basic", color="red"))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        """The card, which trick, and whom, as the text says (2026-12-21, the user's rule: 遵从技能的顺序逻辑):
        for the person all in one 段 -- 点「恶作」, the card, the trick, whom it names, 确定 -- and 取消 before
        that and nothing was used.  A trick that names nobody goes without the seats, and one whose targets are
        empty is not offered; 借刀杀人 names the wielder and then whom its 【杀】 is for (two places, the second's
        by the first)."""
        reds = g.cards_of(player_id, category="basic", color="red")
        if not reds:
            return

        def whom(before, named):
            if not before or len(before) < 2 or not before[1]:
                return None
            card_id, kind = before[0][0], before[1][0]
            if kind == "borrow_sword":
                return g._borrow_sword_wielders(player_id)
            if kind in NAMED:
                return g.card_targets(player_id, kind, card_id)
            return None                            # a trick that names nobody: the place is not on that way

        def whom_else(before, named):
            """铁索连环 names one seat or two (the rules: 1 <= the seats it names <= 2): a second may be named
            beside the first -- the 段's last place, on that way alone (2026-12-24)."""
            if len(before) > 2 and before[2] and before[1][0] == "iron_chain":
                return tuple(seat for seat in g.card_targets(player_id, "iron_chain", before[0][0])
                             if seat != before[2][0])
            return None

        places = yield from g.ask_segment(
            self, player_id,
            Slot.cards(f"{self.id}:card", self.name, "将一张红色基本牌当非延时锦囊使用。", reds, category="use", pick="least"),
            Slot.one(f"{self.id}:kind", self.name, "当哪种锦囊牌使用？",
                     tuple((item, f"当【{CARD_KIND_BY_ID[item].name}】使用", item)
                           for item in IMMEDIATE_TRICKS if item != "negate"), pick="duel"),
            Slot.seats(f"{self.id}:target", self.name,
                       lambda before, named: f"将{g.card_word(before[0][0])}当【{CARD_KIND_BY_ID[before[1][0]].name}】用于…"
                       if before and len(before) > 1 and before[1] else "将其用于…",
                       whom, pick=lambda before, seats: "duel" if before and len(before) > 1 and before[1]
                       and before[1][0] == "duel" else "enemy"),
            Slot.seats(f"{self.id}:target:aim", self.name, "其【杀】用于…",
                       lambda before, named: g._borrow_sword_targets(before[2][0], player_id)
                       if len(before) > 2 and before[2] and before[1][0] == "borrow_sword" else None, pick="enemy",
                       prefix="aim:"),
            # 铁索连环's second seat (可不选): asked after the first, on that way of the 段 alone
            Slot.seats(f"{self.id}:target:more", self.name, "再指名一名角色（可不选）。", whom_else, least=0, most=1,
                       pick="enemy", prefix="more:"),
        )
        card_id = places[0][0] if places and places[0] else None
        kind = places[1][0] if places and len(places) > 1 and places[1] else None
        targets = places[2] if places and len(places) > 2 else ()
        if kind == "borrow_sword":
            # the trick names two seats, as the card does: who holds the weapon, then whom its 【杀】 is for (the second
            # place, by the first).  Both go with the card -- until 2026-12-22 only the wielder did, and the engine
            # came apart settling the trick (``IndexError``, one cue after the page had sent the whole 段: seen in a
            # real game on the page; PENDING 72 is this crash of the flow before 段)
            targets = (*targets, *(places[3] if len(places) > 3 else ()))
            if len(targets) < 2:
                return
        if kind == "iron_chain" and len(places) > 4:
            targets = (*targets, *places[4])       # the second seat of 铁索连环, where one was named
        if card_id is None or kind is None:
            return
        if kind in NAMED and not targets:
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
        if kind != "negate" or g.times_used(player_id, self.id, "turn"):
            return ()
        return tuple((card_id, "当【无懈可击】打出") for card_id in g.areas(player_id)
                     if g.card_category(card_id) == "basic" and g.color(card_id) == "red")

    def respond(self, g, player_id: str, kind: str, card_id: str) -> AnyGenerator:
        g.count_use(player_id, self.id, "turn")
        return card_id
        yield  # noqa: RUF029


@register
class Mozhuang(Skill):
    """魔装: 每回合限一次，成为其他角色单目标非延时锦囊的目标时，你可弃置一张同色手牌，将目标改为使用者；
    若其不合法，则取消此牌对你的效果。"""

    id = "mozhuang"

    def on_card_targeted(self, g, ev) -> AnyGenerator:
        if (ev.target != ev.who or ev.source in (None, ev.who)
                or g.times_used(ev.who, self.id, "turn") or not ev.cards or not g.alive(ev.source)):
            return
        if ev.kind == "iron_chain":
            # the chain names its seats since 2026-12-24 (the user's word: 铁索应该有目标); only where it names the
            # hero alone is it a 单目标非延时锦囊 -- one that names two is not turned
            if len(getattr(ev, "targets", ()) or (ev.target,)) != 1:
                return
        elif ev.kind not in ("duel", "dismantle", "steal", "indulgence", "bingliang", "fire_attack"):
            return
        same = g.cards_of(ev.who, color=g.color(ev.cards[0]), hand=True, equipment=False)
        if not same:
            return
        given = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="cost"), self.name,
                                       f"成为{g.name(ev.source)}【{g.kind_name(ev.kind)}】的目标；可以弃置一张同色手牌，将目标改为其。", same,
                                       category="discard", pick="least", optional=True, word="不发动", want=True)
        if not given:
            return
        g.count_use(ev.who, self.id, "turn")
        yield from g.discard_of(ev.who, given, self)
        g.say(self, ev.who, f"将目标转移为{g.name(ev.source)}")
        ev.target = ev.source          # where the user is no legal target the card fizzles: it no longer names the hero
