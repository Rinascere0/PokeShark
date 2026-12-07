# Notice

## Licence of this repository

The code written for PokeShark is licensed under the Apache License, Version 2.0: the file `LICENSE` at the
root of the repository.  It covers `pokeshark/table.py`, `pokeshark/scripted.py`, `pokeshark/selfplay.py`,
`tools/corpus.py`, the tests written for PokeShark, the documentation and the other files of the repository.

The files named in the next section are not PokeShark's: they come from pixel-sanguosha and stay under its
MIT licence, in their original form and as changed here.  The changes made here to those files are part of
this repository and are covered by the Apache License as well.  Both licences are permissive and go together;
keep both notices when you redistribute.

This file is the NOTICE file of the repository in the sense of section 4(d) of the Apache License.

## pixel-sanguosha

The rules in `pokeshark/engine/`, the data in `pokeshark/data/` (`cards.py`, `heroes.py`, `modes.py`,
`ai_personalities.py`) and the tests carried over into `tests/` (`test_stage1_gameplay.py`,
`test_stage2_rules.py`, `test_stage3_ai.py`, `test_hard_ai_board.py`, `test_core_contracts.py`,
`test_turn_and_weapon_regressions.py`, `test_static_data.py`) come from
[pixel-sanguosha](https://github.com/Zody-4/pixel-sanguosha) by ZDY, at commit `9caf964`, under the MIT
licence below.

What is not here from that project: its pictures, music, sounds and fonts (none of them), and its
application code (the window, the pages, the tutorial).  Its own notice limits the MIT licence to what its
maintainer may licence — the source code, the tests, the build tools and its original documentation — and
does not put its pictures, music, recordings or fonts under it; the licence of those is not verified, and
none of them is here.
What was changed in what was taken is written down in `docs/RULES_CORE.md`: the package was renamed, files
and fields nobody used were removed, the rules were made to read identifiers instead of Chinese names, and
three defects of the turn flow were fixed.

```
MIT License

Copyright (c) 2026 ZDY

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## sanguosha-zhongduanban

[sanguosha-zhongduanban](https://github.com/nevergoodstudy-hub/sanguosha-zhongduanban) was read as a
reference for content and design (the 军争 card set, games of two to eight players, how skills are
described).  No code of it is in this repository.

## Names

This project is not affiliated with 三国杀 (Sanguosha) or its publisher.  The game's names, the names of
its cards and heroes and its artwork belong to their owners; what is licensed here is the code.
