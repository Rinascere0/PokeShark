# 展示模型、节奏、主题和页面

阶段 P 加的一层：在对局对象（`Table`，见 [RULES_CORE.md](RULES_CORE.md) 第 4 节）之上、页面之下。桌面页面和网页画的是同一个模型，所以这一层不依赖 Qt，给出的都是 JSON 能带的数据。

动展示模型、主题、节奏、页面或者网页一端之前读。

## 1. 这一层是什么

| 文件 | 内容 |
|---|---|
| `pokeshark/presenter.py` | 展示模型：`game_view()` 把对局对象此刻的样子做成一个字典；还有开局表单、牌、武将、技能、结局各自的看法 |
| `pokeshark/pacing.py` | 节奏：每一种动作停多久，速度是 1×、2×、4× |
| `pokeshark/themes/sanguosha.json` | 默认主题：页面上每一个词和每一种颜色 |
| `tools/make_theme.py` | 从数据写出这个主题文件 |
| `pokeshark/records.py` | 打完的局怎么记 |
| `pokeshark/ui/` | 桌面页面：一个控件 `SharkPage` |
| `run.py` | 把这个控件放进一个窗口 |
| `tests/shark_views/` | 模型的七个样例，`tests/sample_views.py` 生成 |

哪一层能看什么：

```
对局对象 Table：编号、按座位裁过的视图和事件、带编号的请求
      │  只被 presenter 读
展示模型：一个字典，词都来自主题，规则自己说的句子原样带着
      │  谁都读它：桌面页面、以后的网页端、测试
```

页面只和 `Table` 与展示模型打交道：出牌、应答都还是交给对局对象的答复。规则不认识时钟，也不认识任何一种语言的词。

## 2. 主题

- 主题包是一个 JSON 文件。现在只有一个：`sanguosha.json`（"标准：三国杀"）。
- `tools/make_theme.py` 生成它。牌、武将、技能、势力、模式、难度的名字从 `pokeshark/data/` 里读；其余的是写在这个工具里的：颜色、身份和阵营的说法、阶段、开局页的模式说明、结局的大字和小字（认输、中途离开、回合上限各有各的话）、装备格的名字、花色的名字。
- `Theme.load(name)`：没有这个主题包，或者它缺一张牌、一个武将、一个技能的词，就报 `ValueError`。
- `Theme.word(group, key, default)`：一个组里的值是一个词（`"phases"`）或者带 `name` 的字典（`"roles"`）都行；没有的词回答 `default`，不报错。
- 改了数据或者改了这个工具之后：`python tools/make_theme.py`，再 `python -m tests.sample_views --write`。`python tools/make_theme.py --check` 说文件和数据是不是一致的；测试也比。

## 3. 展示模型

`presenter.game_view(table, theme, *, seat=HUMAN, after=0)` 给出一个字典。`after` 是上一次拿到的模型的 `seq`：`log` 和 `sounds` 里只有那之后新说的；一次只画一个模型时给 0，战报是整份。

| 键 | 内容 |
|---|---|
| `view` | 模型的版本。页面先比它 |
| `me` | 这个模型是给哪个座位的 |
| `mode`、`mode_name`、`difficulty`、`difficulty_name`、`identities`、`seed` | 模式和难度；`identities`：这个模式有没有暗身份；`seed`：这一局的种子（留空抽出来的那个也算，结局页写它） |
| `turn`、`phase`、`phase_name`、`current`、`current_name` | 第几回合、什么阶段、轮到谁 |
| `seats` | 每个座位一条：`id`、`index`、`order`（从我看起第几个出牌，我是 0）、`me`、`control`、`hero`、`hp`、`max_hp`、`alive`、`role`、`role_name`（不知道的身份是 None）、`role_colour`、`hand`（几张）、`equips`（`card_view`，按装备格排好）、`judge`、`marks`、`distance`、`current` |
| `hand` | 我的手牌，按花色和点数排好。每张是 `card_view` 加 `usable`（出牌阶段能不能拿它做一件事）、`n_actions`（能做几件）、`option`（应答里它对应哪个选项） |
| `table` | `deck`（牌堆还剩几张）、`discard_count`、`discard_top` |
| `stage` | 舞台正展示的动作：`kind`、`text`、`actor`、`cards`、`targets`、`damage`、`name` |
| `request` | 对局对象此刻在等什么：`id`、`kind`、`seat`、`prompt`、`title`、`message`、`min`、`max`、`ms`、`options`（各带 `card`）、`actions`（各带 `card`、`skill_name`、`skill_text`、`targets`、`target_names`、`cost`、`choice`）。对局结束了是 None |
| `log` | 新说的战报行：`seq`、`turn`、`text`、`private`（只对我说的） |
| `sounds` | 新出的音效的名字 |
| `result` | 结局（`result_view`）：`outcome`、`result`、`end_reason`、`turns`，加 `outcome_name`（胜、负、平、未分胜负）、`title`（大字）、`text`（小字：为什么结束，或者哪一边赢了）；没结束是 None |
| `seq` | 读到了第几个事件，下次当 `after` 给 |

- **词从主题来，句子从规则来。** 牌、武将、技能、势力、身份、模式、阶段、结局的名字取自主题；战报、请求的标题和说明、选项和动作的文字是规则自己说的，原样带过去（T 阶段再把它们挪进主题）。
- **舞台**留着上一个展示过的动作：一个没有自己的牌的动作（比如一个应答的结果）来了，牌还站在那儿；一个什么都不特别展示的停顿不改变它。
- **一个座位不知道的身份，`role_name` 是 None**；没有身份的模式里，别人显示的是阵营（电脑、对手），我自己不用写。
- 四个判断：`waits_for_person(model)`（在等这个人点：出牌或者应答），`is_pause(model)`，`spectating(model)`，`is_over(model)`。
- 另有 `setup_form(theme)`（开局页的选项）、`card_view`、`hero_view`、`skill_view`、`result_view`，和 `dump(model)`（样例文件的写法）。数据里没有的一张牌（`card:nowhere`）带着它的编号过去，名字就是编号，不丢。

## 4. 节奏

- 一局"展示着"打的时候，对局对象在每一个要给人看的动作上停一下，发一个 `present` 请求，带着这个动作的种类和该停多久（`ms`）。多久是 `Table` 的 `pace` 钩子说的：`pacing.Pacer` 就是这个钩子，按种类和速度回答。
- `pacing.HOLD_MS`：每一种动作在 1× 下停多久（出牌 950、应答 700、结果 420、装备 700、掉体力 650、无懈 800、判定 900、改判定 700、救人 750、其余 160 毫秒）；不认识的种类停 600。2× 是一半，4× 是四分之一。
- 不展示的一局（`presentation=False`，命令行和语料用的）一个停顿也没有。停顿不改变对局：同一个种子，1×、4×、不展示，指纹和记录都一样（有测试）。
- 速度在对局中间可以换：下一个停顿按新的速度停。
- `pacing.SPECTATE_MS`（1100）：阵亡后观战时，页面在每个停顿上停多久再自己往下走。`pacing.AUTO_MS`（450）：托管的时候，页面等多久再让电脑替玩家答。

## 5. 样例

- `tests/shark_views/` 里是模型的七个样例：`setup`（开局表单）、`opening`（一局的第一个停顿）、`play`（我的出牌阶段）、`prompt`（被【杀】了，要出【闪】）、`discard`（弃牌阶段）、`spectate`（阵亡后观战）、`result`（这一局的结局）。
- 都来自种子 20261207 起的五人身份局（中等，武将和身份抽），取的是第一个符合条件的地方。`tests/sample_views.py` 写着每个样例的条件。
- `python -m tests.sample_views` 说文件和代码给的是不是一样的（不一样时退出码是 1），加 `--write` 重写。展示模型、主题或者规则改了，样例就会变：把原因写进更新日志，再重写。
- 页面可以用 `SharkPage.present(model)` 画一个样例，后面没有对局；桌面页面的测试这么量它。网页端拿同一份样例逐项比（第 8 节）。

## 6. 记录

- 打完的局（认输算打完）记在数据目录的 `records.jsonl` 里，一局一行。一行是对局对象的记录（种子、设置、决定过事情的答复，`Table.replay()` 能重放），加 `written`（什么时候写的）和 `where`（`standalone`：自己的窗口；`lobby`：大厅里）。
- 没打完就离开的局不记。
- 开局页读这个文件，显示记了几局、胜、负、平、未打完各几局。自己的窗口里数据目录是仓库根目录下的 `saves/`；在大厅里由大厅给（`saves/pokeshark/`）。

## 7. 桌面页面

- **一个控件**：`SharkPage`（`pokeshark/ui/page.py`）。自己的窗口（`run.py`，1240×820）和以后大厅的一页放的是同一个控件。`embedded=True` 时不写自己的标题（那一页的页头写了），多一个"返回大厅"，点它发 `leave` 信号；`close` 之前调 `shutdown()`。
- **开局**（`setup_panel.py`）：模式、难度、武将、身份、种子，开始按钮。上次选的和速度由 `QSettings` 记着（组织名 PokeShark，应用名 settings；独立运行和在大厅里用的是同一份）；也可以给一个字典。
- **牌桌**：上面一行（`panels.py`：模式、回合、我是谁，托管，速度，认输，离开），座位（`seat.py`），中间的舞台和牌堆（`table_view.py`），我的手牌（`hand.py`、`card.py`），右边的战报，下面一行（`action_bar.py`：在等什么，答它的按钮）。
- **怎么走**：一个 `QTimer`，都在窗口的线程上。停顿到了 `request["ms"]` 就答"看过了"；观战的停顿到了 `SPECTATE_MS` 自己往下走；托管的时候等到 `AUTO_MS` 让电脑替玩家答。每一步都是对局对象的一次调用。
- **出牌阶段**：点一张手牌，下面一行给出能拿它做的每一件事；不用点手牌的技能（制衡这类）是下面的按钮。**应答**：一个答案的应答点它的按钮，或者点手牌里能答的那张；要几个答案的应答先选，再点"确定"。
- **认输和离开都要点两次**：第一次点下去按钮变成"确认认输""确认离开"，三秒内再点一次才算。
- **阵亡以后**自动观战，下面一行有"直接看结局"。
- **结局**盖在牌桌上（`panels.py`）：大字、小字、打了多少回合和种子，"再来一局"（同样的设置，另换一个种子）和"返回开局"。
- **大小**：最小 900×560，再小由宿主滚动（大厅窗口 1366×768 时，主区域去掉页头是 1062×584，正好放得下；窗口最小时 1024×640 是 720×456，出滚动条）。座位的摆法看牌桌的宽窄：四个角放得下就放四个角；放不下就左右各一列；更窄时座位变窄（只留一行装备）；舞台不到 300 像素宽时，牌堆挪到舞台下面的一条里，句子、牌、目标从上到下各占整行。
- 页面自己的字（按钮、提示、"观战"这些）现在写在 `ui/` 的代码里，T 阶段再挪进主题。

## 8. 网页一端

对局在服务器上，页面只是一个座位的屏幕。网页画的是同一个展示模型，桌面的操作它都有。

- **三份代码**：
  - `pokeshark/server.py` 的 `SharkLink`：页面和服务器之间的消息只此一份处理。收页面的消息、检查、交给对局对象、把模型发给页面。它不碰套接字，发消息靠交给它的一个函数，所以独立运行的小服务器、大厅的服务器和测试用的是同一份。
  - `serve.py`（仓库根目录）：只用标准库的小服务器，独立运行时给出整页——三个文件（`index.html`、`shark.js`、`shark.css`）和一条 WebSocket（`/ws`）。`python serve.py` 之后打开它打出来的地址。
  - `pokeshark/web/shark.js` 分三段：`PokeShark.read()` 和 `readForm()` 是纯函数，说页面显示什么；`Client` 决定点一下、到了点答什么（只靠交给它的 `send` 和时钟）；其余把读数画进元素、连 WebSocket。`shark.css` 管排法和颜色（就是 `ui/theme.py` 的那一些）。独立运行时 `index.html` 里带着 `data-ws` 的那个 `<script>` 自己把页面挂到 `#shark` 上；大厅用 `PokeShark.mount(element, {ws, embedded, leave})`。
- **消息**都是 JSON，带版本号 `v`：
  - 服务器 → 页面：`form`（开局页要的选项、主题的名字、战绩）、`table`（一局的一个模型，`log` 是自上一个模型以来的新行）、`refused`（哪一条、为什么）、`status`（一句话；对局走不通时后面紧跟 `form`，页面回到开局页，那句话留在红字上）。
  - 页面 → 服务器：`open`（模式、难度、武将、身份、种子）、`answer`（请求的编号和答复：`presented`、`next`、`skip`、`action`、`choice`、`end`、`resign`，或者 `{"type": "auto"}` 让电脑替玩家答）、`leave`。
  - 服务器对页面一概不信任：开局的形状在链接里查，是不是数据里有的交给对局对象；请求按编号答；答复对不对就是对局对象自己的检查。一条连接一局，同时开的牌局有上限。
- **停顿由页面掐**：模型里带着 `request.ms`（服务器按 1× 算的），页面除以自己的速度，等完了发 `presented`。托管的时候页面发 `auto`，服务器替这个座位答。每一个请求页面只答一次；这个请求被拒绝了，才可以再答。
- **和桌面不一样的地方**（有意的）：
  - 停顿进行中换速度：桌面按原来的毫秒数重新计时，网页按新速度重新计时。
  - 座位的提示在网页上是纯文本（`title`），桌面是加粗了武将名和技能名的富文本。
  - 手机上（不到 960×560）是一栏，横过来是两块；舞台上的牌小一号；座位的牌子（装备、判定区）放不下就换行，桌面是只留一行、多余的写成"+n"。
  - 上次选的和速度记在浏览器的 `localStorage` 里（`pokeshark.settings.*`），桌面记在 `QSettings`。
- **对账**：`tests/test_shark_client_js.py` 在 node 里跑前两段，拿七个样例和几个现做的模型，桌面页面（离屏画）走同样的步骤，比每一个字、每一个提示、能不能点、答了什么。座位、舞台、牌堆的字是自己画的，没有标签可读：测试把 `QPainter.drawText` 换成先记下字再画的子类，问画的人本身。
- **挂在大厅的网页上**（2026-12-09）：大厅（Pokemon Battle Env 的 `web/lobby.js`）在自己的主区域里给这个游戏一个元素，`PokeShark.mount(element, {ws, embedded: true, leave})` 把页面挂在它上面，服务器是那边的 `main/web_server.py`（`/shark/ws` 交给这里的 `SharkLink`，`/shark/` 给这两个页面文件，战绩记在那边的 `saves/pokeshark`，`where` 记作 `lobby`）。大厅头一回点到游戏的那一行才加载这两个文件。大小由这里的 `shark.css` 说了算（`.sk.sk-embedded`）：桌面上同那一页一样高、最矮 560，最窄 900，小了由大厅的页滚动；手机上是一栏，高度随内容。大厅的样式表不进这个页面（那边的 `lobby.css` 撤回了它对按钮的重置），所以它在大厅里和自己单独运行时画得一样。
- 画元素的那一段没有进测试集，在无头浏览器里看（`CLAUDE.md` 写了尺寸）；见待修清单。

## 9. 测试

- `tests/test_shark_presenter.py`：主题和数据一致、节奏不改变对局、展示模型在一个固定的五人局的每一个停顿上读出来是什么样、样例和代码一致。
- `tests/test_shark_server.py`、`tests/test_shark_serve.py`：链接的消息逻辑（假通道）、小服务器（真套接字）。
- `tests/test_shark_client_js.py`：网页脚本的前两段在 node 里：读数和桌面逐项相同（要 PyQt5）、点一下和到了点答什么、经真的链接托管打完一局。
- `tests/test_shark_ui.py`：页面离屏画出来是什么样（大厅主区域的几种大小）、点一下做什么、一局在托管下打到结束并被记下来、页面自己的 `QSettings` 写得进读得回、建页面和打一局时没有哪个控件被当成独立的窗口显示。没有 PyQt5 时整个模块跳过。
- 这一层的数字里，跟字体有关的（一个标签多高、一个按钮多宽、装备占几行）换一台机器就会差几个像素，所以测试比的是样式表定下来的和相互之间的位置关系。
