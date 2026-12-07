# 规则核心和对局对象

> 阶段 E 的成果，2026-12-07。读者：要动规则、数据或对局对象的人，和验收的人。动这几样之前先读第 7 节（语料）和第 8 节（测试）。

## 1. 这一层是什么

一个人对电脑的卡牌游戏（三国杀的标准玩法：25 个武将、108 张牌、三种模式、三个难度），分成四层：

| 层 | 在哪里 | 管什么 |
|---|---|---|
| 数据 | `pokeshark/data/` | 牌、武将和技能、模式：只有编号和数值；`words.py` 是默认主题（三国杀）给两种编号配的词 |
| 引擎 | `pokeshark/engine/` | 规则本身：回合怎么走、一张牌怎么结算、每个座位看得到什么、电脑怎么出牌 |
| 对局 | `pokeshark/table.py` | `Table`：把引擎的每一次停下变成带编号的请求，整批校验答复，按座位裁视图，记下可以重放的一局 |
| 使用方 | `pokeshark/selfplay.py`（现在）、`ui/` 和 `server.py`（阶段 P、W） | 界面和服务器只和 `Table` 说话 |

依赖只朝下：`engine/` 只 import 标准库和 `data/`，不认识 Qt、窗口、网络、JSON；`table.py` 只认识 `engine/`。

## 2. 规则从哪里来

引擎和数据取自 [pixel-sanguosha](https://github.com/Zody-4/pixel-sanguosha)（MIT，作者 ZDY）的提交 `9caf964`，许可见根目录的 `NOTICE.md`。它的素材（图片、音乐、字体）一张都没有带进来；它的应用代码（窗口、页面、教学）也没有。另一个参考项目 sanguosha-zhongduanban 只读了内容和设计，没有取代码。

取它，是因为它的引擎是一段协程：走到要人决定的地方就把控制权交出来，电脑座位就地答复；随机数是对局自己的、按种子的流；每个座位的观察是裁过的（别人手牌只见张数，身份只见自己的、公开的和阵亡的）。和 Pokemon Battle Env 的对局引擎是同一种做法。

## 3. 引擎

- **`GameEngine`（`gameplay.py`）**：`start()` 之后，每推一步（`submit_action`、`answer_prompt`、`resume_display`、`continue_spectator`）它走到下一个停下来的地方：等人出牌（出牌阶段）、等一个答复（`pending_request`）、一个展示停顿（`display_waiting`）、等阵亡的玩家决定是否观战（`spectator_waiting`），或者终局。
- **规则按编号分支**：牌是 `sha`、`shan`，武将是 `guanyu`，技能是 `kurou`，身份是 `lord`。引擎里的中文只是它打印出来的字。换主题时改 `data/` 里的名字，规则不受影响。`tests/test_rule_keys.py` 守着这一条：引擎里拿中文词做比较、做字典的键、切字符串，测试就失败。
- **引擎知道的事都从对局里来**：随机数是 `state.random_stream`（SplitMix64，按种子），没有模块级的 `random`，没有时钟。同一个种子、同一串答复，就是同一局。
- **引擎只留最后 400 行日志**（上游的做法）。要看全份的（对局对象、语料工具）自己留。

## 4. 对局对象 `Table`

```python
table = Table(TableSetup(mode="five_player_identity", difficulty="hard", hero="guanyu",
                         identity="rebel", seed=20261207))     # hero、identity、seed 留空就抽，记在记录里
transition = table.start()
while transition.request is not None:
    answer = ...                                              # 人答，或 table.computer_answer()
    transition = table.step(transition.request.id, answer)
transition.result                                             # Result(outcome, result, end_reason, turns)
```

- **四种请求**，编号一局里只增：

  | 种类 | 谁答 | 答复 |
  |---|---|---|
  | `play` | 出牌阶段轮到的人 | `{"type": "action", "id": <请求里的动作>}` 或 `{"type": "end"}` |
  | `prompt` | 被问到的座位 | `{"type": "choice", "ids": [<请求里的选项>]}` |
  | `present` | 没有座位（一次展示停顿） | `{"type": "presented"}` |
  | `spectate` | 阵亡的玩家 | `{"type": "next"}`（再看一回合）、`{"type": "skip"}`（直接看到结束）、`{"type": "leave"}` |

  任何一种请求都可以答 `{"type": "resign"}`。停顿当中的认输：先把停顿走到下一个请求（停顿不碰规则状态），再对那个请求认输，记录里记的也是那个请求。

- **先整批查，再推进**。不是当前的请求（`stale_request`）、不是该答的座位（`other_seat`）、选项不在请求里（`not_offered`）、数量不对（`bad_count`）、答复的形状不对（`bad_answer`）、这类请求不收这种答复（`not_allowed`）：一律 `Refused`，对局、随机数、日志一个字都没动。迟到的、重复的答复因此推不动对局，网页那一端不用自己防。
- **停顿归界面**。`Table(..., presentation=True, pace=...)` 才有 `present` 请求；它带着要展示的事件和时长：`pace(kind)` 按事件的种类给毫秒数（1× 下的），不给钩子就是 0，界面按自己的速度档去等。开展示停顿的一局和不开的相同，有测试。
- **按座位裁的视图**。`table.view(seat)` 是这个座位现在看得到的：各座位的体力、手牌张数、公开的装备和判定区、牌堆数、弃牌堆；手牌只有自己的给整张；没公开的身份是 `null`；请求只出现在该答的座位的视图里（`present` 的请求谁的视图里都有）。`table.events(seat, after)` 是这个座位能看的事件流（公开的，加上只说给它听的）。
- **记录就是重放的依据**。`table.record` 是版本号、种子、设置和每一串决定过什么的答复（停顿的确认不记）；`Table.replay(record)` 用同样的种子和答复再打一遍，对不上就 `ValueError`。只记了一半的记录能把对局带回到当时停下的地方。
- **`Table.computer_answer()`**：电脑替该答的座位给的答复，只从这个请求提供的选项里挑。命令行用它，阶段 P 的页面可以用它做"交给电脑"。
- **一条强测试守着信息边界**（`tests/test_information_boundary.py`）：两局一模一样的对局，在其中一局里只改别的座位的暗牌、牌堆的顺序和没公开的身份，每个座位的视图和事件流必须一个字都不变。

## 5. 对上游改了什么

`NOTICE.md` 说了来源和许可；这里是改动本身。

1. **包名**：`xssgkpz.core` → `pokeshark.engine`，`xssgkpz.data` → `pokeshark.data`。
2. **删掉没人用的**：`engine/deck.py`，`CardKindDefinition.effect_key` 和 `CardDefinition.effect_key`，`ObservationView.legal_action_ids`（从不填），`data.heroes.HERO_BY_NAME`，`stage1_match.py` 里没用的两个 import。
3. **规则按编号分支**（搬进来之后第一次改）：`gameplay.py` 里 38 处 `.name ==`/`!=`、3 处 `.name in {…}`、14 处裸的 `name ==`、1 处 `name in {…}`、3 处 `display_name in {…}`（一共 59 处）改成比 `kind_id`；新增 `CARD_KIND_BY_ID`；性别比 `Gender.MALE`；伤害的种类和要人出杀的缘由改成 `DamageKind`、`KillReason` 两个枚举（`engine/kinds.py`），打印的词在 `data/words.py`；`_choose_target_card` 直接收提示的键，不再从中文标题里推；电脑给牌估价不再看选项的文字（那条路从来走不到）；摸牌时放不放声音由一个 `judgment` 参数说，不再看缘由的结尾是不是"判定"。改完语料 1,800 局逐局相同。
4. **三处缺陷**（第 6 节）。
5. **测试**：搬进来的用例里写中文名的调用处改成枚举（8 处），新增第 8 节里的那些模块。

## 6. 修掉的上游缺陷

三处都在"人这一边"的流程上，是上游没有测到的地方。每一处都有不改它就失败的测试，也都事先写明了语料里哪些局会不同。

1. **人死在自己的出牌阶段，引擎停住。** 五人身份局里，玩家在自己的回合里阵亡而局势还没结束（苦肉到 1 点体力没人救、决斗输了、刚烈……）之后，引擎既没有请求、也没有挂起的协程，`continue_spectator()` 也不动：一张死桌子。现在这个座位的回合照常结束，下一个座位的回合开始——电脑座位在自己回合里阵亡时本来就是这样处理的。只有人坐的座位走这条路，语料 1,800 局逐局相同。
2. **主公的号召先看别人的暗手牌。** 护驾、激将是主公号召同阵营的角色出一张牌。上游只在同阵营有人手里拿着那张牌时才把选项给主公：选项在不在，就告诉了主公一件它不该知道的事。现在号召按主公自己的条件给（有这个技能、模式允许、这一出牌阶段没有号召落空过），没有人能应就静悄悄地过去；出牌阶段里没人应的号召，这一阶段不再给。语料里主公是曹操或刘备的五人局有 63 局，其中 53 局不同：结局没有一局改变，4 局的长短变了（多 2 到 22 回合），34 局的动作变了，15 局只是多了日志或电脑的决策记录。
3. **玩家阵亡以后，回合不再往下走。** 上游在"要不要继续观战"这个停顿之前没有把回合交给下一位：观战一回合一回合地看，刚才出牌的那个座位就把后面的回合全占了；电脑自己打完的一局里，那个座位多出一回合（在干净的上游代码上核对过）。现在先交回合，再问要不要观战。这一处改变电脑自己的对局：语料里 275 局不同，264 局的结局或长短变了（人这一边 14 局由胜转败、19 局由败转胜——阵亡之后那一截本来就不是真正的对局），6 局只是动作变了，5 局只是日志或决策记录。

## 7. 等价检查：语料

规则要改的时候，"没有改变对局"不能靠读代码保证。语料是电脑自己和自己打的 1,800 局（3 个模式 × 3 个难度 × 200 个种子），每局记一个摘要（sha256）：终局的状态、引擎说过的每一行日志、公开的动作、电脑每一步的决策。改之前录一份，改之后录一份，逐局比。

```
python tools/corpus.py record --tree . --out before.jsonl          # 半分钟
# ……改规则……
python tools/corpus.py record --tree . --out after.jsonl
python tools/corpus.py compare before.jsonl after.jsonl
python tools/corpus.py compare before.jsonl after.jsonl --tree . --allow-lord caocao,liubei --allow-human-died
```

比对之前先写下允许哪些局不同、为什么。`compare` 的两个 `--allow-*` 就是为第 6 节的两类声明的差异准备的：主公是谁的五人局、人这一边阵亡之后还接着打的局。

仓库里带一份基线 `tests/corpus/baseline.jsonl`（阶段 E 结束时的 1,800 局）。`tests/test_corpus.py` 平时重放其中 27 局（每个模式和难度 3 个种子，不到一秒），设了环境变量 `POKESHARK_CORPUS=all` 才重放全部（半分钟）。

阶段 E 的结果（都是 2026-12-07 在同一台机器上录的；记录在仓库外的 `~/workspace/pbe_shark/corpus/`）：

| 录音 | 和上游比 | 整份的 sha256 |
|---|---|---|
| 上游 `9caf964`（录了两遍，逐字节相同） | — | `73f078ac3afdd7d3f2f116ce400a4b29416401ed33b3108d5f9ca32fe22ff50b` |
| 搬进来、改编号、修第一处缺陷之后（三份录音相同） | 1,800 局逐局相同 | `73f078ac…`（同上） |
| 再修第二处（号召） | 1,747 局相同，53 局不同，全在声明的范围里 | `ceea450440f390be65934b8a7e095c4254075f5bf2ef30822ce473d9aac41555` |
| 再修第三处（阵亡后的回合）：仓库里的基线 | 1,485 局相同，315 局不同，全在声明的范围里（290 局是人阵亡之后还接着打的，56 局主公是曹操或刘备，31 局两者都是） | `b8d7e83515ac2b71a4af40e9b55e64494c917bf0a834a032bb1d1d0903ba63b9` |

每一份里 AI 的决策问题都是 0，没有一局打到回合上限，最长 170 回合。

另一个方向的核对：`Table.computer_answer()` 坐在人的座位上打，和引擎自己打满所有座位，逐行日志相同（`tests/test_table_vs_engine.py` 比其中 27 局；探针比过 900 局，全同）。第三处缺陷就是这样找出来的。

## 8. 测试

`python -m unittest discover -s tests -t .`：252 个用例，约 5 秒，默认 251 个通过、1 个跳过（重放全部语料的那个，要设 `POKESHARK_CORPUS=all` 才跑）。带全部语料的最后一遍：2026-12-07 17:10，Linux、Python 3.12.3，252 个全过，35.1 秒（一台负载很重的共享机器）。

| 模块 | 数量 | 守什么 |
|---|---|---|
| `test_stage1_gameplay.py`、`test_stage2_rules.py`、`test_stage3_ai.py`、`test_hard_ai_board.py`、`test_core_contracts.py`、`test_turn_and_weapon_regressions.py`、`test_static_data.py` | 208 | 上游的规则测试（206 个，文件名和用例名照旧），加上 `test_static_data.py` 里新增的 2 个 |
| `test_engine_human_death.py` | 4 | 第 6 节第 1 处 |
| `test_lord_calls.py` | 8 | 第 6 节第 2 处 |
| `test_engine_spectating.py` | 2 | 第 6 节第 3 处 |
| `test_table.py` | 17 | 对局对象：编号只增、被拒的答复不动状态和随机数、停顿开不开展示结果相同、记录重放相同、只记一半的记录能回到当时、视图只给该给的、认输和离开 |
| `test_information_boundary.py` | 1 | 信息边界的强测试 |
| `test_table_vs_engine.py` | 1 | 对局对象是引擎忠实的驱动 |
| `test_rule_keys.py` | 4 | 引擎不拿中文词当键；装备的规则点名的是装备牌 |
| `test_corpus.py` | 3 | 语料的抽样；全部（设了环境变量才跑） |
| `test_selfplay.py` | 4 | 命令行 |

上游的 243 个用例在 Linux、Python 3.12.3 上跑过一遍：全部通过，20.7 秒（在仓库外的隔离环境里，装了 pygame-ce）。其中 37 个没有搬：依赖窗口的 29 个（四个 pygame 文件里的 23 个，混在别的文件里的 6 个），存盘的 4 个（留给阶段 P），`deck.py` 的 1 个，素材、设置、追踪表的 3 个静态数据用例。

写好了、没有进测试集的一条：**规则比较的每一个编号都是数据里声明的**。它连败三轮，按预算停在第三轮。它查出来的不是测试写错了，是电脑里有几处编号引擎从来不发出（[PENDING_ISSUES.md](PENDING_ISSUES.md) 第 1 条）。测试留在这一轮的证据目录里（`~/workspace/pbe_shark/tmp/test_rule_keys_with_identifier_test.py`），修不修那两处、测试怎么进，由用户定。

这一轮的测试—修改轮次，按预算从头数：对局对象的用例 3 轮（第 1 轮里一处是真缺陷：停顿当中认输的一局重放不了）；人阵亡的用例 2 轮（第 1 轮是测试的假设错了）；阵亡后观战的用例 1 轮；命令行的用例 2 轮；上面那一条 3 轮，停下。

## 9. 决策用时

电脑每一步决策要多久，决定桌面端要不要为它另起线程。在阶段 E 最后的代码上量的（`python tools/corpus.py bench --tree . --games 20`：五人身份局、全部由电脑打、每个档位 20 局）：

| 档位 | 一次决策的用时：中位数 / p95 / 最长 | 20 局的决策次数 | 20 局一共 | 一局大约 |
|---|---|---|---|---|
| `simple` | 0.03 / 0.07 / 0.26 毫秒 | 4,070 | 0.5 秒 | 25 毫秒 |
| `medium` | 0.03 / 0.11 / 0.36 毫秒 | 3,074 | 0.4 秒 | 20 毫秒 |
| `hard` | 0.03 / 0.17 / 0.80 毫秒 | 2,634 | 0.4 秒 | 20 毫秒 |

量的时候机器的负载是 29（共享的机器，平时也很忙），所以这是偏保守的数字。上游 `9caf964` 在同一台机器上、负载 50 的时候量过：中位数 0.03 到 0.04 毫秒，p95 不超过 0.18 毫秒，最长 0.75 毫秒，和这里一致。记录在仓库外的 `~/workspace/pbe_shark/logs/bench_pokeshark.txt` 和 `bench_upstream.txt`。

所以桌面端不需要为电脑的决策另起线程：它一次决策的工夫比一帧短得多。

## 10. 留给后面阶段的

待修清单在 [PENDING_ISSUES.md](PENDING_ISSUES.md)。和后面的阶段直接相关的：

- 引擎打印的字还是写死的中文（`gameplay.py` 里 240 行、433 个中文字符串：日志、选项和提示的文字）。规则不靠它们分支，但它们是界面上要给人看的字。T 阶段做主题时要把它们挪进主题包，或者改成"编号 + 参数"由展示器渲染。
- 引擎只坐一个人（`"P1"`）。请求、答复、视图已经按座位做了；热座和联机要等引擎按座位发问。
- 没有窗口、没有网页、没有接入大厅：阶段 P 和 W。
