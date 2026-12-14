# 技能框架与野之国度的武将

> 阶段 S 的成果，2026-12-11。读者：要加一个技能、要改一个技能的裁定、或者验收的人。设计出自用户的初版（`~/shark.txt`，在写它的那台机器上）：五十个以宝可梦命名的武将，八十四个技能，另有十个由技能授予的子技能。

## 1. 这一层是什么

二十五个标准武将的技能照上游接过来时的写法留在回合引擎里（`gameplay.py`，按技能的标识分支），没有动。新加的五十个武将的技能不写在引擎里，而是各自是一个对象：它说出自己在哪些时刻起作用，引擎走到那个时刻就把说了的技能都叫一遍。引擎因此不必认识任何一个技能。

| 文件 | 管什么 |
|---|---|
| `pokeshark/engine/skills/base.py` | 一个技能是什么：`Skill`、`Event`，时刻的名字（`TIMINGS`）和问题的名字（`QUERIES`），登记（`register`） |
| `pokeshark/engine/skills/rules.py` | `SkillRules`：引擎为技能保管的东西（用过几次、武将牌上方的牌堆、翻面、标记）和为技能做的事（`fire`、`modify`、`so_is`、`damage_gate`、问、摸牌、弃牌、伤害……）。`GameEngine` 继承它 |
| `pokeshark/engine/skills/kit.py` | `SkillKit`：技能问牌、问座位时说的话和做法（`ask_cards`、`ask_seats`、`take`、`pindian`、`put`……） |
| `pokeshark/engine/skills/heroes/<武将>.py` | 一个武将一个文件，它的技能都在里面；这个包里的文件都被导入，所以加一个武将就是加一个文件 |

依赖的方向没有变：`engine/skills/` 只 import 标准库和 `data/`，不认识 Qt、窗口、网络和 JSON。牌桌上只有标准武将时，这些代码路径一处都不走到（没有一个技能在场的时刻，引擎什么也不问）。

规则照旧只认标识：`sha`、`poge`、`qi`。`tests/test_rule_keys.py` 从这一阶段起也扫 `engine/skills/` 和 `engine/skills/heroes/`，拿中文词做比较、做字典的键、切字符串，测试就失败。中文只出现在写给玩家看的句子里（日志、提示）。

## 2. 一个技能是什么

一个技能有两半：

- **数据**（`pokeshark/data/heroes.py`）：标识、名字、说明、种类。标识是 `<武将>.<技能>`，例如 `weavile.yanggong`。
- **规则**（`heroes/<武将>.py`）：`@register` 登记的 `Skill` 子类，`id` 是标识里点后面的短名（`yanggong`）。登记的时候名字和说明从数据里取来。

`tests/test_skills_registry.py` 把两半对在一起：数据里的每个技能都有它的规则，规则只挂在它的武将的文件里，方法名都是 `TIMINGS` 和 `QUERIES` 里的名字。

一个技能对象不分对局、不分座位：它的状态全部在对局里（`PlayerState.flags`），所以同一个技能全游戏只有一个对象。技能按方法分四类：

| 方法 | 是什么 | 例子 |
|---|---|---|
| 触发 `on_<时刻>` | 生成器。时刻到了就被调用，发生了什么在给它的 `Event` 里 | 珍藏：一张牌离开自己的区域 |
| 问题 `mod_<问题>` / `is_<问题>` | 纯函数，不问任何人。`mod_` 拿到一个值，照自己的技能改了交回；`is_` 说一件事是不是这样 | 全力：伤害牌视为【杀】 |
| 主动 `use` | 出牌阶段按了它的按钮之后做的事。要什么用什么提问来要 | 气魄：弃一张【气】 |
| 响应 `as_response` / `respond` | 让自己的主人把一张牌当另一种牌打出去 | 技师：【闪】当【无懈可击】 |

类上的属性说明它是什么：`kind`（`common` 普通技、`locked` 锁定技、`limited` 限定技、`awaken` 觉醒技）、`limit`（出牌阶段里多久一次：`phase`、`turn`、`stage`；不说就是随意）、`ai_value`（电脑认为按下它值多少）、`ai_feature`（电脑把它比作哪种牌）、`offensive`（它害人：谁用了它就是站在哪一边的证据）、`unanswerable`（它用的牌不能被【闪】和【无懈可击】响应）、`order`（同一时刻几个技能都起作用时的先后）。

## 3. 怎样加一个技能

1. **数据**：在 `data/heroes.py` 的 `SKILLS` 里加一条（武将已有的就加在它的 `skill_ids` 里；新武将再加一条 `HeroDefinition`，并放进 `WILD_HEROES` 和 `data/modes.py` 的武将池）。然后 `python tools/make_theme.py` 把名字和说明写进主题。
2. **规则**：在 `engine/skills/heroes/<武将>.py` 里写 `Skill` 的子类，`@register`，`id` 用短名。触发写 `on_…`，问题写 `mod_…` 或 `is_…`，要按钮的写 `use`。
3. **测试**：`tests/test_skill_<武将>.py`，一个武将一个模块（第 9 节）。
4. **语料**：`python tools/corpus.py compare tests/corpus/baseline.jsonl tests/corpus/skills.jsonl --tree .` 应当说标准的那 1,800 局一局不变；野之国度的那份是新技能的对照，改了一个技能的行为就重录它，并在更新日志里写明哪些局会变、为什么。

触发技能，以珍藏为例（长尾怪手）：

```python
@register
class Zhencang(Skill):
    id = "zhencang"

    def on_card_left(self, g, ev) -> AnyGenerator:
        for card_id in ev.cards:
            if ev.how in NOT_A_LOSS or g.holder_of(card_id) == ev.who:
                continue
            taken = yield from g.ask_yes(self, ev.who, "……可以获得之，然后弃置一张牌。")
            if not taken:
                continue
            g.say(self, ev.who, f"获得{g.card_word(card_id)}", (card_id,))
            yield from g.obtain(ev.who, (card_id,))
            lost = yield from g.ask_cards(ev.who, f"{self.id}:discard", self.name, "弃置一张牌。", g.areas(ev.who))
            yield from g.discard_of(ev.who, lost, self)
```

要人决定的事都经 `g.ask_…`（第 6 节）：页面在应答盘里、在名牌上、在手牌下面那一行里答复它，电脑按提示里给它的线索当场答复。技能自己不读输入，也不认识页面。

主动技能，以气魄为例（袋龙，由蓄气授予）：

```python
@register
class Qipo(Skill):
    id = "qipo"

    def ready(self, g, player_id: str) -> bool:              # 现在按得下吗（有牌可付、有目标可选）
        return bool(g.pile(player_id, QI))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        chosen = yield from g.ask_cards(player_id, f"{self.id}:cost", self.name, "弃置一张【气】。", g.pile(player_id, QI),
                                        category="discard", pick="least")
        if not chosen:
            return
        yield from g.discard_of(player_id, chosen, self)
        g.set_flag(player_id, "qipo", g.state.turn_number, until="turn")
        g.say(self, player_id, "本回合使用的【杀】不可被闪避")
```

出牌阶段里它是一个动作 `skill:qipo`，不带牌也不带目标；要用什么、对谁用，都在 `use` 里提问。点了按钮以后想反悔，就在第一个提问里选"不选择"。只有写了 `use` 的技能才有按钮；限定技、觉醒技用掉以后按钮不再出现（页面上写"已用"）。

## 4. 时刻

引擎 `g.fire("<时刻>", …)` 的时候，把桌上所有写了 `on_<时刻>` 的技能按行动顺序各叫一遍（`only=` 说了谁的，就只叫那一个座位的）。每个 (技能, 座位) 在一个时刻只被叫一次。技能可以改的字，引擎在 `fire` 回来的 `Event` 上读。

| 时刻 | 什么时候 | 带着什么 | 技能可以改 |
|---|---|---|---|
| `game_started` | 引擎造好之后，一局一次 | 无 | 只能是普通函数（不能提问：这一刻还没有人在）。开局就该有的东西在这里发（幻影的化身、战姿的盾姿） |
| `turn_started` | 每个回合的开始，`player` 是谁的回合；大家都听得见 | `player` | — |
| `preparation` | 回合开始阶段，判定之前，只叫本人 | — | — |
| `draw_phase` | 摸牌之前，只叫本人 | `count`（要摸几张）、`skip` | `ev.count`、`ev.skip = True`（改为别的） |
| `play_started` / `play_ended` | 出牌阶段的前后（多出一个出牌阶段时再各叫一次），只叫本人 | — | — |
| `discard_phase` | 弃牌之前，只叫本人 | `excess`（要弃几张） | `ev.excess`、`ev.cancel = True`（不弃了） |
| `turn_ended` | 回合结束阶段，大家都听得见 | `player` | — |
| `card_committed` | 一张牌被使用或打出、刚要生效 | `player`、`kind`、`cards`、`targets`、`how`（`use` / `respond`）、`by`（经哪个技能来的，没有就是 None） | `ev.void = True`：这张牌作废（"【X】失效。"），不再结算 |
| `card_targeted` | 一张指名单个目标的牌定了目标：【杀】、决斗、过河拆桥、顺手牵羊、乐不思蜀（群锦囊和借刀杀人不问） | `source`、`target`、`kind`、`cards`、`by` | `ev.target`（改成别人，魔装） |
| `card_dodged` | 【杀】被【闪】躲掉了；南蛮入侵、万箭齐发被答掉了 | `source`、`target`、`kind`、`cards`、`by` | — |
| `card_hit` | 【杀】没被躲掉，伤害之前 | 同上，另有 `bonus` | `ev.bonus`（伤害加几） |
| `card_resolved` | 这张牌结算完了（作废的也算） | `player`、`kind`、`cards`、`targets`、`how`、`by` | — |
| `cards_obtained` | 有人把牌拿进了手牌（摸、技能给的、牌给的、取走的、别人给的），只叫这个人 | `cards`、`how` | — |
| `card_left` | 一张牌离开了某人的手牌区或装备区，只叫这个人 | `cards`、`equip`（是不是装备区里的）、`how`（`used`、`played`、`shown`、`discarded`、`obtained`、`moved`……） | — |
| `before_discard` | 手牌区、装备区里的一张牌要进弃牌堆之前 | `cards`、`holder` | `ev.taken = <座位>`：这个人改拿这张牌（拾荒） |
| `equipped` | 一张装备牌装进了装备栏，只叫本人 | `cards`、`card` | — |
| `before_damage` | 伤害要造成了：第 5 节的问题都问完之后 | `source`、`target`、`amount`、`start`（技能说话之前的点数）、`cards`、`kind`、`damage_kind`、`nature`、`by`、`prevented` | `ev.source`、`ev.target`、`ev.amount`、`ev.nature`、`ev.prevented = True` |
| `dying` | 有人进入濒死，别人被问要不要出【桃】之前，只叫这个人 | `doomed` | `ev.doomed = True`：不问了（豁命） |
| `dealt_damage` | 伤害造成了，只叫造成伤害的人（活着的话） | `source`、`target`、`amount`、`cards`、`kind`、`damage_kind`、`nature`、`by` | — |
| `damaged` | 伤害造成了、濒死救回来了，只叫受伤的人 | 同上 | — |
| `recovered` | 有人回复了体力 | `player` | — |
| `before_judgement` | 判定牌翻开之前，只叫被判定的这个人 | `reason`、`card`（None） | `ev.card`：结算区里的一张牌改作判定牌（花舞），不摸牌堆顶 |
| `judgement_shown` | 判定牌翻开了 | `owner`、`card`、`reason` | `ev.card`：换成结算区里的另一张（替换它） |

几条通例：

- **翻面的回合没有开始。** 武将牌背面朝上的玩家轮到时，只把牌翻回正面、跳过这个回合：`turn_started` 不叫。
- **一个技能听不见它自己做的事。** 技能正在跑的时候，它自己触发的时刻和问题不再问它（`_running`），所以不会自己把自己套进去。
- **同一时刻里刚获得的技能，也听得见这个时刻。** `fire` 把新上桌的技能接在后面叫（蝶舞觉醒后得到的轻羽，当回合就开始问）。但正在跑的那个技能自己仍然听不见。
- **伤害的次序**：问题（`damage_nature` → `damage_amount` → `damage_fixed` → `damage_floor` → `damage_prevented`）→ `before_damage` → 造成伤害 → 濒死 → 造成伤害的人的 `dealt_damage` → 受伤的人的 `damaged`（活着才叫）→ 标准武将原来的技能（奸雄、反馈、刚烈、遗计）。"受到伤害时"的触发都在伤害结算之后。`before_damage` 之后点数不大于 0 的伤害不造成，日志写"被抵消"。

## 5. 问题

问题不问人：答案是一个事实。`mod_` 的方法拿到 `ev.value`，交回自己要的值，几个技能一个接一个地改；`is_` 的方法说是不是，第一个说是的技能连同它的主人被交回。

| 问题 | 引擎在哪里问 | 带着什么 | 例子 |
|---|---|---|---|
| `distance` | 算两名玩家的距离 | `source`、`target` | 迷雾等 |
| `kill_ignores_distance` | 【杀】够不够得着 | `player` | 轻快 |
| `kill_reach` | 攻击范围 | `player`、`card` | — |
| `kill_ignores_distance` 的问询带着牌（`card`，2026-12-15：全力按牌的颜色说话；先前只有 `player`） | — | 全力：黑色【杀】无距离 |
| `kill_limit` | 出牌阶段能用几张【杀】 | `player` | 轻快 |
| `hand_limit` | 弃牌阶段留几张 | `player` | —（现在没有技能改它） |
| `extra_discard` | 弃牌阶段要多弃几张 | `player` | —（现在没有技能改它） |
| `untargetable` | 一张牌能不能指某人为目标 | `source`、`target`、… | 浮游 |
| `unavoidable` | 【杀】能不能用【闪】躲 | `source`、`target`、`kind`、`cards`、`by` | 气魄、佯攻、狙击、专爱、迅星、高音 |
| `card_unanswerable` | 锦囊能不能用【无懈可击】响应 | `source`、`target`、`kind`、`card`、`by` | 技师、专爱 |
| `kill_unanswerable` | 【杀】能不能用【杀】响应（决斗、借刀） | `source`、`target`、`card` | 狙击、专爱、技师 |
| `skip_draw` | 这回合摸不摸牌 | `player` | 远视 |
| `damage_nature` | 伤害是什么性质 | `source`、`target`、`amount`、`start`、`cards`、`kind`、`by` | 点燃：火焰 |
| `damage_amount` | 伤害几点（一个技能一个接一个地改） | 同上，另有 `damage_kind`、`nature` | 全力、灼炎 |
| `damage_fixed` | 最后把点数定下来 | 同上 | — |
| `damage_floor` | 点数的下限 | 同上 | 净体：不低于 `start` |
| `damage_prevented` | 这次伤害要不要防止 | 同上 | — |
| `card_is` | 一张牌在某人手里算哪种牌 | `player`、`card` | 全力：伤害牌视为【杀】 |
| `can_use_card`、`response_count` | **还没有接**：名字留着，引擎没有问它们的地方 | — | — |

锁定技对别人起作用之前，引擎问 `g.applies(skill, owner, target)`：目标有破格（龙头地鼠）时，别人的锁定技对它不生效，说一行，摸一张牌。写一个"对别人起作用的锁定技"时，要在它起作用的地方调 `applies`（全力、高音、压迫、魔装……都这么做）；只对自己起作用的（远视……）不用。`applies` 每问一次就说一行、摸一张牌；技能事后只想知道自己的效果有没有到达（舍身：加成的伤害被无视了，代价也不付），问不加侧效果的 `g.ignored(skill, owner, target)`。

## 6. 技能可以用的词

都在 `rules.py` 和 `kit.py` 里，技能拿到的 `g` 就是引擎。几类：

- **问**：`ask_yes`（发不发动；提示带着技能自己的名字，页面用技能的按钮答）、`ask_cards`（选牌：选项带着牌，页面在应答盘里答）、`ask_seats`（选人：页面在名牌上答）、`ask_one`（几件事里选一件）、`ask`（底下的那一个）。提问的名字是 `<技能>:<一步>`；因为别人的技能而被问的人（自己没有这个技能），名字前面多一个 `ask:`，页面就不会把它当成自己的技能。
- **说**：`say`（"某某发动某技能，……"，`private=True` 只说给本人听）、`note`（一句不是技能的也不是牌的话）。牌在句子里写 `g.card_word(card)`，是引擎自己的记法 `【杀】（spades:7）`，页面把花色和点数换成符号和数字。
- **做**：`draw`、`obtain`、`discard`、`discard_of`、`lose_hp`、`heal`、`damage`、`judge`、`extra_turn`、`extra_play_phase`、`end_turn_now`、`reduce_max_hp`、`die`。都是生成器，`yield from` 它们；它们该触发的时刻照常触发。做完以后看一眼 `g.finished`。
- **看**：`hand`、`equipment`、`armour`、`judgement_cards`、`areas`、`cards_of`、`card_kind`、`card_suit`、`card_point`、`color`、`in_attack_range`、`is_kill_target`、`seats`、`in_own_turn`……
- **问别人的牌**：`take`（从某人那里拿一张：手牌背面的给的是"暗牌"的选项）、`name_card_of`、`pindian`（拼点）、`choose_cards_of`。
- **保管**（下一节）：`flag`、`set_flag`、`gain`、`lose`、`times_used`、`count_use`、`set_state`、`pile`、`to_pile`、`put`、`turn_over`、`cut`。

提问时给电脑的线索放在参数里：`want=`（发不发动值不值）、`pick=`（牌：`least` / `most`；人：`enemy` / `ally` / `self`；`ask_one`：`first`）、`optional=`、`word=`（不选的那个选项写什么）。电脑座位不在的时候（测试、无界面的对局），提示按这些线索当场答复。

提问能选几个：`ask` 不说就是"几个里选一个"，问题只有一个答案；`ask_cards`、`ask_seats` 的 `least`、`most` 说几张、几个人。

## 7. 技能保管的东西

全在 `PlayerState.flags` 里，随对局走，对局复制时跟着复制：

- **`g.flag(player, key)` / `g.set_flag(player, key, value, until=…)`**：技能自己的记号，键用技能的标识。`until` 是到什么时候为止：`turn`、`play`、`phase`、`resolution`（正在结算的这张牌或这个技能）。`g.times_used(player, "<标识>:<事>", "play")` 和 `g.count_use(…)` 数次数，范围是 `game`、`turn`、`play`、`phase`、`stage`。
- **`g.gain(player, "x", until=…)` / `g.lose(player, "x")`**：得到、失去技能。名字可以是野之国度的短名，也可以是标准武将技能的标识。`until=("turn", n)` 是到一个回合结束为止。`quiet=True` 不写日志（幻影悄悄拿走化身的技能）。
- **状态 `g.set_state(player, "<state>", True)` / `g.in_state`**：对某个玩家成立、页面要写出来的一件事。标识在 `data/marks.py` 的 `STATES`：`sand_hide` 沙隐、`fanatic` 专爱、`lightning` 静电、`juji` 狙、`burn` 点燃、`wish` 祈愿、`pouch` 颊囊、`disguised` 幻影。每一个状态都由某个技能带来（`tests/test_skills_registry.py` 守着）；剑姿、盾姿是得到的技能，技能区里写着，不再另设状态。
- **牌堆 `g.pile(player, "<pile>")`、`g.to_pile`、`g.put(skill, player, "<pile>", cards)`**：武将牌上方一个有名字的地方，每个玩家每种一个：`mud` 泥、`qi` 气、`fog` 雾、`star` 星、`feather` 羽、`flower` 花、`sand` 沙、`doom` 厄、`analysis` 析、`snow` 雪。可以背面朝上地放，只有 `seen_by` 看得到是哪张（析：3D龙Z 给别人的暗牌）。`g.with_pile("<pile>")` 列出所有有这个牌堆的活着的人。
- **翻面 `g.turn_over(player)`**：武将牌背面朝上，下一个回合跳过，然后翻回正面。
- **切裂 `g.cut(player, card)` / `g.uncut` / `g.is_cut(player, card)`**：一张牌被标记为切裂：不能使用，是装备的话失效。被标记的牌换了个地方，标记就不在了。利刃（2026-12-15）走后没有技能用它：旗子机制留着（阶段 4 的猫鼬斩撕裂接管时把状态摆回来），`cut`/`uncut` 只打旗。

别人看得到什么由 `engine/observation.py` 说了算：牌堆看得见有几张、背面朝上的不知道是哪张；技能看得见谁得到了、失去了什么，但幻影的化身只对本人显示真身；切裂的牌只有看得到这张牌的人才看得到标记。页面上这些是名牌上的一行小牌（翻面、切裂、状态、牌堆）和技能区里的名字后面的字样（锁定技、限定技、已用、获得），见 `docs/PRESENTER.md`。

## 8. 电脑

- 出牌阶段里主动技能是一个动作，电脑按 `ai_value` 和 `ai_feature`（它像哪种牌：`kill`、`duel`、`peach`、`draw`……）掂量它；写了 `targets` 的技能，一个目标一个动作，电脑自己挑人。
- 提问里的线索（`want`、`pick`、`optional`）是电脑答复的依据。写技能时每一问都要给。
- `data/ai_personalities.py` 里每个武将有一条性格。
- 电脑是照线索玩的，不会把几个技能合起来用（先攒【气】再出手、留一张牌给珍藏……）。语料里量不出它因此更差：野之国度座位的胜率同标准武将的差不多（两份语料里这个座位赢的局数：野之国度的 540 局赢 180，标准的 1,800 局赢 542；输的都比赢的多，是因为一人对两人的模式和五人身份局本来就难赢）。单看一个武将，有的一局没赢，但每个武将只有九局到十八局，样本太小，不下结论。

## 9. 测试

- **`tests/test_skill_<武将>.py`**：一个武将一个模块，只探这个武将的技能。共用的场境和做法在 `tests/skill_case.py`：`scene()` 造一局、`laid()` 造一局指定武将的对局、`harm()` 造成一次伤害、`play()` 走一步并答复途中的提问、`fired()` 看哪个时刻带着什么被叫过、`told()` 看日志里说了什么。
- **期望从打印出来的值里抄。** 先写一个探针（探针不是测试运行），把它打印的结果抄成期望，再写成断言；不要凭推断写期望。
- **`tests/test_skills_registry.py`**：数据和规则对得上（五十个武将、九十四个技能），每个时刻引擎都到过，每个问题引擎都问过（没接的两个除外），一个技能只用自己的名字提问，状态和牌堆都是数据里的、也都由某个技能带来，技能没有自己的状态，每个武将都有测试模块。
- **`tests/test_skills_core.py`**：框架自己的行为（得到的技能什么时候失效、一个时机里新得到的技能听得见、问几个、判定牌怎么换、破格……）。
- **语料**：`tests/corpus/baseline.jsonl` 是标准的 1,800 局，`POKESHARK_CORPUS=all` 时逐局重放比对；`tests/corpus/skills.jsonl` 是野之国度的对局，守着每个技能的现行裁定。
- **测试—修复的预算**（`~/agent_delivery_rules.md` 第 7 节）：一个阶段第一次验证之后最多三轮"汇总失败 → 修 → 再验证"，第一轮验证不算。

## 10. 武将

五十个武将同属一个势力（`Faction.WILD`，"野"），不分性别，体力 3–4。一局从一个武将池里抽：`standard`（二十五个标准武将）、`wild`（这五十个）、`all`（七十五个，只有语料和测试用）。开局设置的"角色"那一行是从哪个池里抽的两个键，宝可梦（`wild`）和三国（`standard`），后面是武将列表；什么都没记着的页面选的是宝可梦（`data/modes.py` 的 `PAGE_POOLS`，第一个是默认的）。

| 武将 | 标识 | 体力 | 技能 |
|---|---|---|---|
| 龙头地鼠 | `excadrill` | 4 | 破格（锁定） |
| 预言鸟 | `xatu` | 4 | 预知 |
| 猫头夜鹰 | `hoothoot` | 4 | 不眠 |
| 摔角鹰人 | `hawlucha` | 3 | 杂耍、轻身 |
| 刺龙王 | `kingdra` | 3 | 狙击、轻快（锁定） |
| 迅捷虫 | `accelgor` | 4 | 专爱 |
| 巨钳螳螂 | `scizor` | 3 | 技师、飞弹（限定） |
| 长尾怪手 | `aipom` | 4 | 珍藏 |
| 重泥挽马 | `mudsdale` | 4 | 耐力、马力（限定） |
| 水晶灯火灵 | `chandelure` | 3 | 穿透 |
| 皮可西 | `clefable` | 3 | 掌声、月光 |
| 勾魂眼 | `sableye` | 3 | 恶作、魔装（锁定） |
| 洛托姆 | `rotom` | 3 | 戏法、鬼火 |
| 月精灵 | `umbreon` | 4 | 欺诈、夜息 |
| 袋龙 | `kangaskhan` | 4 | 蓄气 |
| 雪妖女 | `froslass` | 4 | 雪隐、雹暴（觉醒） |
| 修缮老头 | `conkeldurr` | 4 | 全力（锁定） |
| 3D龙Z | `porygonz` | 3 | 下载、分析 |
| 太阳精灵 | `espeon` | 3 | 远视（锁定）、王牌 |
| 君主蛇 | `serperior` | 4 | 孤僻（锁定） |
| 波克基斯 | `togekiss` | 3 | 天恩、强运 |
| 顿甲 | `donphan` | 4 | 坚硬（限定）、地震（限定） |
| 玛狃拉 | `weavile` | 3 | 佯攻、压迫（锁定） |
| 姆克鹰 | `staraptor` | 4 | 舍身（锁定）、豁命（限定） |
| 炎武王 | `emboar` | 4 | 返拳、双刃 |
| 狩猎凤蝶 | `beautifly` | 4 | 蜕皮、蝶舞（觉醒） |
| 美丽花 | `bellossom` | 4 | 生长、茂盛（觉醒） |
| 宝石海星 | `starmie` | 3 | 迅星（锁定）、发光 |
| 喵喵 | `meowth` | 3 | 拾荒、聚宝 |
| 拉帝亚斯 | `latias` | 4 | 迷雾、净化（限定） |
| 拉帝欧斯 | `latios` | 4 | 流星、星群（限定） |
| 巨金怪 | `metagross` | 4 | 净体（锁定）、硬爪 |
| 烈箭隼 | `talonflame` | 3 | 疾风、猛攻 |
| 恰雷姆 | `medicham` | 4 | 冥想（锁定） |
| 吉利蛋 | `chansey` | 4 | 祈愿、治愈 |
| 沙奈朵 | `gardevoir` | 3 | 特攻、高音（锁定） |
| 花疗环环 | `comfey` | 4 | 妖吻 |
| 劈斩司令 | `kingler` | 4 | 突袭（`mixuan`——`tuxi` 是张辽的） |
| 艾路雷朵 | `gallade` | 4 | 近战（锁定）、英勇 |
| 坚盾剑怪 | `aegislash` | 3 | 战姿、影球 |
| 阿勃梭鲁 | `absol` | 4 | 灾厄 |
| 大狼犬 | `mightyena` | 3 | 战吼、贪婪 |
| 贪心栗鼠 | `pachirisu` | 4 | 颊囊 |
| 烈焰猴 | `infernape` | 4 | 点燃、猛火（觉醒） |
| 雷电兽 | `electivire` | 4 | 避雷、静电、蓄电（觉醒） |
| 沙漠蜻蜓 | `flygon` | 3 | 浮游（锁定）、流沙、沙狱（限定） |
| 索罗亚克 | `zoroark` | 4 | 幻影、大喊（限定） |
| 百变怪 | `ditto` | 3 | 变身、替代 |
| 路卡利欧 | `lucario` | 3 | 波导 |
| 妖火红狐 | `delphox` | 3 | 魔术 |

技能的文字是数据里的，页面上鼠标停在技能名上就看到。另有十个技能不在任何武将的技能表里，由技能授予：

| 技能 | 种类 | 谁给的 |
|---|---|---|
| 气魄 `kangaskhan.qipo`、忍气 `kangaskhan.renqi` | 普通、限定 | 蓄气：两张【气】以上是气魄，否则是忍气 |
| 轻身 `hawlucha.qingshen`、轻快 `kingdra.qingkuai` | 普通、锁定 | 轻羽（到回合结束为止）；忍气给出轻身（长期的）。轻身也是摔角鹰人自己的技能，轻快是刺龙王自己的技能 |
| 冰魄 `froslass.bingpo` | 普通 | 雹暴（每轮限一次；两张牌的代价由自己选） |
| 轻羽 `beautifly.qingyu` | 普通 | 蝶舞 |
| 花舞 `bellossom.huawu` | 普通 | 茂盛 |
| 剑姿 `aegislash.jianzi`、盾姿 `aegislash.dunzi` | 锁定 | 战姿：游戏开始时是盾姿；回合开始阶段可以换成剑姿或盾姿，另一个失去 |
| 影袭 `aegislash.yingxi` | 普通 | 影球：它视为使用的那张【杀】伤了（或杀了）目标，到回合结束 |

## 11. 裁定

用户的初版有几处没说死，或者和这套牌、这个引擎对不上。下面是采用的做法，请过目；要改哪一条，改对应的那个文件。

**通则**

- 五十个武将同属一个势力"野"，不分性别：雌雄双股剑对他们有效，离间、结姻不选他们。
- 一局从一个武将池里抽。引擎的默认是标准的二十五个：没说池的设置、录下来的对局和语料都和以前一样。开局页上是从宝可梦、三国里选（2026-12-11 按用户的话加的），什么都没记着时选宝可梦——用户没有找到新武将，也就没有见到原来选池的那三个键；要改回默认是三国，把 `data/modes.py` 里 `PAGE_POOLS` 的两个池换个次序。引擎和服务器都认 `pool`（对局对象里是 `hero_pool`）。
- 新加的主动技能都是"一个动作、不带牌、不带目标"，要用什么都在技能里提问（写了 `targets` 的技能是一个目标一个动作）。
- "立即结束回合"跳过这个回合剩下的所有阶段，包括回合结束时的技能。
- 额外的回合（忍气）排在这个回合之后。
- 破格无视别人对自己起作用的锁定技（剑姿、盾姿、高音、压迫、魔装、冥想、舍身、近战、迷雾……），每无视一次摸一张牌。耐力的弃泥防伤是它主人的问询，不是锁定技，破格管不着。
- 伤害的次序见第 4 节；"受到伤害时"的触发在伤害之后、活着才触发。
- 飘在武将牌上的"标记"（气、泥、羽……）都是牌：能被获得、弃置，走完离开区域的那些时刻。
- 护甲（2026-12-14，设计稿 v0.6.3 的护甲）：体力旁边的独立计数，至多 5；伤害先扣护甲、剩下的扣体力。
  护甲完全吸收也仍是这次伤害——战报、`dealt_damage`/`damaged` 照走，只是体力不动（稿子 5.2 节的暂定约定，
  实现按暂定稿）。直接失去体力不扣护甲，回复体力不回填护甲。引擎的词：`g.armour_points(who)` 问（`armour` 还是防具装备的旧查询，勿混）；
  `g.gain_armour(who, n)`、`g.set_armour(who, v)` 夹在 0..5，各写一行"谁的护甲变为 N。"；伤害管线自己在
  有护甲时把战报写成"……护甲抵挡 N 点，体力降至 M。"。武将的初始护甲在 `data/heroes.py` 的 `_hero(..., armour=)`，
  现在还没有人不是 0。
- 轮与每轮限次（2026-12-14，设计稿 1.1）：轮是按固定座次走完一圈普通回合；额外回合单独计数，不推进轮。
  引擎按"普通回合轮到存活座位里排最靠前的那个"推进轮数——有人阵亡时界线照样落在这圈回到排首的那一刻。
  技能的 `limit = "round"`（`limit_times = N`，默认 1）由簿记按轮数封住（`rules._scope_key("round")`）；
  "每轮限两次、同一回合限一次"这类附加限制仍是技能自己的事（在 `ready` 里问 `times_used(..., "turn")`）。
  `g.round_number()` 问。还没有技能按轮限次。
- 转换技的阴阳（2026-12-14，设计稿 1.1）：`g.toggle_side(who, key)` 问（先是阳），`g.switch_toggle(who, key)`
  翻面——技能在自己的一次发动完整结算后才翻，条件不满足不翻（稿子的约定）。随标记走的转换状态（稿子：
  中毒的转换状态随【毒】转移）由技能把旗子随标记带过去。页面上的阴阳显示随各转换技进场的标记一起做
  （现阶段还没有转换技进池）。
- 蓄力点、参数成长与"自上个结束阶段结束以来"（2026-12-14，设计稿 1.6）：蓄力技的点是
  `g.charges(who, key)` 问、`g.add_charges(who, key, n, cap=Y)` 加（夹在 0..Y）、
  `g.spend_charges(who, key, n)` 花（够才花，够不够答真伪）；无特别说明不自动恢复，是技能自己的事。
  技能的参数成长（机巧的 X/Y、升拳的 X/Y/Z——声明的强化默认永久生效）是 `g.parameter(who, key, default)`
  问、`g.grow_parameter(who, key, n, cap=)` 长。"自上个结束阶段结束以来"（厚脂的窗口；首次检查以游戏开始
  为起点）：技能在事情发生时 `g.mark_since_end(who, key)`，到点上 `g.since_end(who, key)` 问——结束阶段
  一合上，旧的记号就出了窗口。都还没有技能在用。
- **每一张被弃置的牌都在战报里**（2026-12-13，用户的第七份清单）：`g.discard(...)` 写一行"谁弃置：【X】、【Y】。"（按失去的人各一行，牌从暗处来也一样——弃置是公开的）；技能自己说话的（`g.discard_of(..., skill=self)`）照旧写"发动【技能】，弃置【X】……"，不再另写一行。牌从弃置前所在的地方数主人；被技能半路拿走的牌（拾荒）不算弃置，不写。
- 展示不是失去（2026-12-13）：被展示的手牌在它下一次经失去的路径离开（弃置、被获得、压成武将牌上的牌）时才算失去，失去的触发在那一刻立即结算，先于被打断的效果继续（插入结算，`docs/RULES_CORE.md` 第 5 节第 8 条）；收回展示的牌不算失去。所以特攻弃置展示的最后一张手牌，远视当场摸两张牌，然后【杀】才继续判定八卦阵。

**各个技能**

- 珍藏：牌因为获得、弃置、移动而离开才算"失去"；使用、打出、展示后拿回不算。
- 魔装：只改指名单个目标的牌的目标，借刀杀人和群锦囊不改。
- 颊囊：这套牌里没有【酒】，只对【桃】和【无中生有】；"合适时机"定为自己下个回合的开始，那时回复一点体力，延迟的牌也在那时生效。
- 耐力（2026-12-15，设计稿 v0.6.3）：防伤是"将受到伤害时"的问询（`before_damage`），弃恰好等于伤害值的【泥】防止整一次——泥不够就不问；被问到而不发动，泥留着。置为【泥】的只可以是手牌（先摸的那张也在内）。交接在准备阶段结束（引擎只有一个 `preparation` 停点：马力 `order=-1` 在先，其余技能之后才是交接）。交给别人的【泥】进对方的泥堆，别人没有技能用它。
- 马力：只指名别的玩家；和耐力的交接在同一停点发生时，马力在先。
- 忍气：发动时先把体力回到 1，再进行额外的回合；气魄"本回合【杀】不可闪避"的效果在气魄随【气】失去以后仍然留到回合结束。
- 轻身：多出来的出牌阶段只在装备于出牌阶段失去时才有。
- 狙击（2026-12-15，设计稿 v0.6.3）：【狙】是目标身上的状态，牌上写着；谁的狙击贴的归谁（`juji_given` 记着），只有自己贴的自己花得掉。花它的是指名单个目标的伤害牌（`card_targeted` 只为【杀】和决斗问：南蛮入侵、万箭齐发贴得出【狙】，却没有逐个目标的时机，花不掉）。出牌阶段结束时清掉自己贴着的（花掉的、没花的都算清）。
- 净体：下限按技能说话之前的点数算。
- 变身：只能复制规则认识的技能（二十五个标准武将的不行），不能复制觉醒技；新复制的一份替掉上一次复制的。
- 替代：对【杀】、决斗、过河拆桥、顺手牵羊、乐不思蜀起作用。
- 花舞：替换判定牌时，把那张【花】本身当作判定牌；弃牌阶段发动是取消弃牌阶段，并视为使用了一张【五谷丰登】。
- 穿透："下一名角色"是目标顺时针的下一位。
- 冥想（2026-12-14，设计稿 v0.6.3）：姿态用状态显示（`data/marks.py` 的 `gongshi`/`shoushi`，初始攻势在
  `game_started` 摆上）；每回合首次造成**或**受到伤害（任一）后切换一次；守势的"首次将受到的伤害-1"在
  减的那一下就把槽位花掉——减到 0（不产生受伤时机的）也不再花第二下；翻面从此与它无关（姿态与翻面独立，
  稿子 1.4）。主动切换拆成数据里的第二个技能"切换姿态"（`limit="phase"`，弃一张牌），页面才有键可点；
  稿子里它是一条技能的两个部分。
- 电脑不开"切换姿态"（`ai_value` 0）：姿态由冥想自动切换就够了。
- 佯攻：目标先被问要不要出【闪】，然后才亮牌。假牌且被躲掉：当作真牌，有效，不计次数；假牌且没被躲掉：失败，计次数；真牌：按【杀】结算。
- 突袭（2026-12-15，设计稿 v0.6.3）：出牌阶段限一次（`times_used`/`count_use`，`scope="play"`），在【杀】定目标时问（`card_targeted`）；选对方两张牌、自己密选一至两张、对方密选一至两张，先后问，互看不见。对方弃自己选的；共同 0 → 问"伤害+1 / 不可被响应 / 不用"；共同 1 → 自己选而对方没选的牌过来（`g.obtain`）；共同 2 → 这张杀造成 0 点（"被抵消"），并**立即结束出牌阶段**——引擎的 `_play_ending` 旗（`g.end_play_now()`），弃牌阶段照常，"结束回合"（`_turn_ending`）才会跳过它。旗子里记着这张牌（`mixuan_kill`，until="play"，下一张牌的 commit 清掉——与狙击同一模式），伤害与不可响应的问询按它说话。
- 目标手里和装备区不足两张牌时，突袭不问。
- 欺诈（2026-12-15，设计稿 v0.6.3）：借武器照旧；新增"改为伤害+1"的分支——目标的攻击范围或手牌数大于自己时可改（两者都比，是"或"；比较在指定那一刻，自己的【杀】已离手不在手牌里）。两样都可时一次问三选（借武器 / 伤害+1 / 不用）；+1 走 `qizha_raise` 旗（记这张牌，until="play"，下一张牌的 commit 清掉——与狙击同一模式），闪躲了就什么都没有。它不是锁定技，破格管不着。
- 夜息：结束阶段问（`turn_ended`）；"本回合未造成伤害"由 `on_dealt_damage` 打的旗（until="turn"）说；体力满不问（没有什么可回复）。
- 祈愿（2026-12-15，设计稿 v0.6.3）：代价从"红色基本牌"放宽到**任意红色牌**（手牌与装备区）；"每人一枚"——已持有【愿】的角色不出现在目标里；结算在目标的**回合开始时**（`turn_started`，比准备阶段早一步——引擎的 preparation 只叫本人，别人的技能听不见）：授予时记下体力（旗 `qiyuan` 记着授予者与体力），到时看累计减少是否到 2——到则回 1 血摸 1，不到则摸 2。
- 治愈：**救援选项**——濒死救援的问询里，技能以 `rescue_option`/`rescue_apply`（base 的能力方法，与 `as_response`/`respond` 同族）给出一个选项（"治愈：移除其【愿】，回复1点体力"），引擎把它摆在急救、桃的旁边，选了就由技能施行。只有持有【愿】且本轮没用过（`times_used`，`scope="round"`）才给。它回的是 1 点：从 -2 的濒死救不回来，和其他救援一样按点数算。
- 雪隐（2026-12-15，设计稿 v0.6.3）：【雪】是武将牌上方一张一张的牌（PILES 的 `snow`），整副手牌置为【雪】后逐张花：非火焰伤害问一次、弃一张、伤害-1（`before_damage` 里把点数改小，减到 0 就"被抵消"）；回合外每张【雪】单独当【杀】或【闪】（`as_response` 逐张给出）；准备阶段黑色【雪】回到手牌、其余弃掉。雪衣状态没有了。失去【雪隐】（雹暴觉醒）后剩下的【雪】留在牌上，没有技能再用它们。
- 冰魄：不再锁定——"你可弃置两张牌防止之"是问询，破格没有可无视的东西；每轮限一次用 `times_used`/`count_use`（`scope="round"`）；两张牌从手牌和装备区里选。
- 掌声（2026-12-15，设计稿 v0.6.3）：类别是牌自己的基本/锦囊/装备（`card_category`，按被指定那一刻的牌算）。限制贴在使用者身上（flag `zhangsheng_category`，until="turn"），引擎列出一手牌能怎么用时问预留的 `can_use_card`（`modify`：没有技能应它时一切照旧，所以没有皮可西的局一个字不变）；管"使用"，不管打出与装备了的生效。每回合限一次按 `times_used`/`count_use`（`scope="turn"`）。它不是锁定技，破格管不着。
- 月光：出牌阶段限一次（`limit="phase"`）；"获得判定牌"是 `g.obtain` 把判定牌从牌堆拿进手牌；红色的一下既回血也摸牌。
- 幻影：化身是发牌时排在最后一张的那个武将；别人在日志和观察里看到的是化身；第一次受到伤害以后，每名其他玩家在自己的回合开始时被问一次，猜错或者都放弃就结束。
- 预知：看到牌的目标可以马上把这张牌用掉。
- 分析：被弃置的暗牌仍然触发持有者的"牌离开"。
- 流星："类型"指基本牌、锦囊牌、装备牌，所以【桃】和【杀】是同一类型。
- 影袭：影球视为使用的那张【杀】伤了目标（或者杀了它）才得到。一个技能听不见自己做的事，所以不是等"造成伤害"的时刻，而是那张【杀】结算完以后比较目标的体力。
- 拾荒：一张牌只问一次；先答的人拿走，后面的人不再被问。
- 轻羽：蝶舞觉醒时得到它，同一个回合开始时刻它就被问到。
- 避雷：不问自己造成的雷属性伤害（静电、蓄电的）：取消自己的伤害再回复一点体力不是这张牌的意思。别的雷属性伤害即将生效时都问，不论目标是准；"转移之"转给目标以外的角色，可以转到自己身上。
- 技师、专爱这类"不可被响应"的牌，经桃园结义、南蛮入侵、万箭齐发、五谷丰登也问不到无懈可击，同单目标的锦囊一样。
- 专爱管不到延时锦囊的判定：乐不思蜀使用的时候不再开无懈的窗口（2026-12-12，`RULES_CORE.md` 第 5 节第 7 条），判定之前照常问，那时专爱的效果已经随出牌阶段结束。
- 全力（2026-12-15，设计稿 v0.6.3）：黑色【杀】无距离（`kill_ignores_distance` 的问询带上了牌，先前只有 `player`——既有技能不看它，逐局不变）；每回合首张红色【杀】伤害+1（首张按**使用**记——`card_committed` 打的旗，被闪躲了也算用过）；出牌阶段多一张【杀】（`kill_limit` +1）。非延时伤害锦囊当【杀】用的部分照旧（`card_is`）。
- 欺诈借来的青釭剑同自己装着的一样无视防具（仁王盾、八卦阵）；仁王盾看的是【杀】最后的目标。
- 预知：置到牌堆顶的不止一张时，按点名的次序放，最后点名的在最上面。
