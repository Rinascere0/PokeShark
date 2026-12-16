# PokeShark 的文档

文档用中文写；代码、注释和提交说明用英文。根目录只有 `README.md`（英文）、`CLAUDE.md` 和 `NOTICE.md`，其余的文档都在这里。

| 文档 | 什么时候读 |
|---|---|
| [RULES_CORE.md](RULES_CORE.md) | 规则核心和对局对象：从哪里来、改了上游的什么、怎么验证（语料、测试、决策用时）。动规则、动数据、动对局对象之前读 |
| [HERO_DESIGN.md](HERO_DESIGN.md) | 宝可梦武将的设计稿（当前候选测试稿）：每名武将的技能正文是唯一当前推荐文本，另有通用规则、评分与测试建议。设计或改一名武将、对一段技能正文有疑问时读 |
| [SKILLS.md](SKILLS.md) | 技能框架和野之国度的武将：一个技能怎么写、引擎在哪些时刻叫它、问它什么、为它保管什么，每个技能的裁定。加一个技能、改一个裁定、动 `engine/skills/` 之前读 |
| [PRESENTER.md](PRESENTER.md) | 展示模型、节奏、主题、记录和页面（桌面的和网页的）：页面看到的是什么、怎么走。动展示模型、主题、节奏、页面或者网页一端之前读 |
| [CHANGELOG.md](CHANGELOG.md) | 每一个改动点，按 PR 分组 |
| [PENDING_ISSUES.md](PENDING_ISSUES.md) | 待修清单：已知的问题、留给后面阶段的事。它是记录，不是执行队列 |

整个项目的方案（桌面端、网页端、接入大厅、主题）在 Pokemon Battle Env 仓库的 `docs/plans/POKESHARK.md`。本仓库自己的方案在 [plans/](plans/)：[HERO_UPDATE_V063.md](plans/HERO_UPDATE_V063.md)（设计稿 v0.6.3 落地的差距分析与分阶段计划），[AI_OPTIMIZATION.md](plans/AI_OPTIMIZATION.md)（内置 AI 的优化：量出来的起点、分阶段的改法和每一步的验收；动 `engine/ai.py` 之前读）。

仓库根目录的 `NOTICE.md` 说明规则从哪里来、许可是什么。
