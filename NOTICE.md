# Notice

## Licence

Everything in this repository is under the MIT licence: the file `LICENSE` at the root carries it, with the
copyright notice of PokeShark.  What was taken from pixel-sanguosha keeps that project's own notices, which
follow: its MIT notice for the rules and the tests, its CC-BY-4.0 attribution for the portraits of the theme.  The
font of the theme is under the SIL Open Font License.  The faces of the cards are the three packs given to the project,
whose licences their READMEs do not name ("The faces of the cards", below), and so are the table and the back of a
card, two pictures of a UI kit ("The UI kit", below), and so are the two kits of the battle's show, their atlases, their textures
and their sounds ("The battle FX kit" and "The second battle FX kit", below).  Keep these notices when you redistribute.

## pixel-sanguosha

The rules in `pokeshark/engine/`, the data in `pokeshark/data/` (`cards.py`, `heroes.py`, `modes.py`,
`ai_personalities.py`) and the tests carried over into `tests/` (`test_stage1_gameplay.py`,
`test_stage2_rules.py`, `test_stage3_ai.py`, `test_hard_ai_board.py`, `test_core_contracts.py`,
`test_turn_and_weapon_regressions.py`, `test_static_data.py`) come from
[pixel-sanguosha](https://github.com/Zody-4/pixel-sanguosha) by ZDY, at commit `9caf964`, under the MIT
licence below; they keep its copyright notice, in their original form and as changed here.

What is not here from that project: its music, sounds, recordings and fonts (none of them), and its
application code (the window, the pages, the tutorial).  Its own notice limits the MIT licence to what its
maintainer may licence — the source code, the tests, the build tools and its original documentation — and
does not put its pictures, music, recordings or fonts under it.

### The pictures of the theme (CC-BY-4.0)

The portraits of the heroes of the default theme, in `pokeshark/themes/sanguosha/art/hero/`, come from the same
project and the same commit, at the paths `tools/make_art.py` names.  (Until 2026-12-20 fourteen pictures of cards in
`card/` came from there too, and so did the table (`table.jpg`), the back of a card and the frames of the keys
(`key.png`, `key_gold.png`): the cards are the faces of the cards now, the table and the back are the UI kit's and the
keys are drawn by the stylesheet, and no picture but the portraits is taken from that project any more.)  They are
not under the MIT licence: they are
declared CC-BY-4.0 and redistributable, file by file, in that project's manifest of its assets
(`docs/release/runtime-assets.json`), and they keep that licence here.  The attribution it requires:

> The portraits of the heroes of the theme of PokeShark (`pokeshark/themes/sanguosha/art/hero/`) are by
> **ZDY / 像素三国卡牌战；AI生成及项目组装** ([pixel-sanguosha](https://github.com/Zody-4/pixel-sanguosha),
> commit `9caf964`), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

What was changed: the portraits are cut to the head and the shoulders and shrunk to 232 x 320; the PNG files are
reduced to 256 colours where that makes them smaller.  The pages scale and crop them further as they draw.  `tools/make_art.py` makes them and, with
`--check`, says whether what is here is what the manifest declares (by the hash it notes).

The licence is the author's declaration in that manifest.  The manifest's own words are that it records
where the evidence stands and does not promise that what AI made has nothing similar to it and no
third-party rights problem ("本说明记录证据边界，不承诺 AI 输出不存在相似性或第三方权利问题").
Nothing here says the author endorses PokeShark or its use of the pictures.

The pictures of that project whose licence is pending in its manifest -- the fronts of its cards, the
identity cards -- are not here: the manifest does not put them under any licence.

What was changed in what was taken under MIT is written down in `docs/RULES_CORE.md`: the package was
renamed, files and fields nobody used were removed, the rules were made to read identifiers instead of Chinese names, and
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

## The faces of the cards

The 61 pictures in `pokeshark/themes/sanguosha/art/card/` are the whole front of a card each -- its frame, its
title and its illustration -- one for every kind of card the rules have: the 32 the standard game came with, the
eleven of the 军争 deck (火杀, 雷杀, 酒, 火攻, 铁索连环, 兵粮寸断, 古锭刀, 朱雀羽扇, 白银狮子, 藤甲, 骅骝; until 2026-12-22 the rules
had none of them), the sixteen of the environment pack 万象天境 (2026-12-25: the four weathers, the four
terrains, the four hazards and the four auras), and the two tricks that clear the environments (清除浓雾 and
高速旋转, 2026-12-27).  They are three deliveries the maintainer of this project gave: 43
pictures on 2026-12-20 ("PokeShark 复古奇幻卡牌素材包"), 16 on 2026-12-25 ("PokeShark_Environment"), and the last
two on 2026-12-27, given as two loose files (`defog.png`, `rapid_spin.png`), 504 x 704
pixels a picture, 63:88, each as a pack of its own and not taken from the pictures of any other project: none of
them is one of pixel-sanguosha's, and the fourteen that were taken from it until 2026-12-20 are no longer here.
They are here as they were given, byte for byte: `art/faces.json` notes the hash of each file, and
`tools/make_faces.py --check` compares.  The suit and the rank at the top left of a card and the number in the
seal at the bottom right of a weapon or a mount are not in the pictures: the program draws them.

The packs' READMEs name neither an author nor a licence, so this notice names none for these files.  Which
licence they are under is for their owner to say; until it is written here, they are not under the MIT licence
of the code nor under the CC-BY-4.0 of the portraits of the theme.

## The UI kit 翡翠秘境

`pokeshark/themes/sanguosha/art/table.png` (1920 x 1080: what lies under the page) and `art/card_back.png` (504 x 704)
are two pictures of a UI kit that the maintainer of this project gave on 2026-12-20 ("PokeShark UI Kit": the theme
翡翠秘境 -- its colours, a demo page and its pictures).  The kit's 43 pictures of cards are the pack of the section
above, file for file; its two portraits are placeholders and are not here.  The two pictures are here as they were
given, byte for byte: `art/faces.json` notes the hash of each (under `ui`) and `tools/make_faces.py --check`
compares.  The colours of the kit are the tokens of the two pages (`TOKENS` of `pokeshark/ui/theme.py`, `--sk-*` of
`pokeshark/web/shark.css`), and its demo page is the model for what a key, a panel and a phase look like.

The kit's README names neither an author nor a licence, so this notice names none for these two files.  Which licence
they are under is for their owner to say; until it is written here, they are not under the MIT licence of the code nor
under the CC-BY-4.0 of the portraits of the theme.

## The battle FX kit PokeShark_BattleFX

`pokeshark/themes/sanguosha/art/fx/` holds a design kit that the maintainer of this project gave on 2026-12-29 ("PokeShark
BattleFX": the specification of the battle's show, `POKESHARK_BATTLE_FX_SPEC.md`, and its `assets/`): 29 atlases of animated
effects (`atlases/`, 1024 x 768 each, twelve frames of 256 x 256), 8 transparent textures of weathers and terrains
(`textures/`, 512 x 512), 12 short sounds (`sfx/`, mono 44.1 kHz of 16 bits) and the manifest that says of each effect how
it is played (`manifest.json`).  The 50 files are here as they were given, byte for byte, under the names they had; the
manifest is read into the set-up's form a page is given (`presenter.find_fx`), never fetched as a file.

The kit's README names neither an author nor a licence -- it says only that everything in it is original and made by
program, with nothing from a third party -- so this notice names none for these files.  Which licence they are under is
for their owner to say; until it is written here, they are not under the MIT licence of the code nor under the CC-BY-4.0
of the portraits of the theme.

## The second battle FX kit PokeShark_BattleFX_R2

`pokeshark/themes/sanguosha/art/fx/r2/` holds the second kit of the battle's show, which the maintainer of this project gave
on 2026-12-29 ("PokeShark BattleFX R2": the specification of the second round, `PokeShark_R2_实施规范.md`, and its `assets/`):
15 atlases of animated effects (`atlases/`, 1024 x 768 each, twelve frames of 256 x 256: nine that loop, five played once and the
twelve shapes of a snowflake), 7 transparent textures of weathers, terrains and the chain (`textures/`, from 512 x 96 to 1024 x
1024), 7 sounds (`sfx/`: three short ones and four loops of 8 s, mono 44.1 kHz of 16 bits), the catalog that says of each how it
is played (`catalog.json`) and a list of the atlases (`manifest.json`).  The 31 files are here as they were given, byte for byte,
under the names they had; the catalog is read into the set-up's form a page is given (`presenter.find_fx`), never fetched as a
file.  The kit's own drawing tools and its previews are not in this repository.

The kit's README names neither an author nor a licence -- it says only that everything in it is original, drawn by program and
synthesized as sound -- so this notice names none for these files.  Which licence they are under is for their owner to say; until
it is written here, they are not under the MIT licence of the code nor under the CC-BY-4.0 of the portraits of the theme.

## sanguosha-zhongduanban

[sanguosha-zhongduanban](https://github.com/nevergoodstudy-hub/sanguosha-zhongduanban) was read as a
reference for content and design (the 军争 card set, games of two to eight players, how skills are
described).  No code of it is in this repository.

## Resource Han Rounded

`pokeshark/themes/sanguosha/art/display.ttf` is part of the Bold weight of
[Resource Han Rounded CN](https://github.com/CyanoHao/Resource-Han-Rounded) by Cyano Hao (release 0.990,
the file `ResourceHanRoundedCN-Bold.ttf`), a rounded font derived from Source Han Sans: the 269 letters of
the names of the cards, of the seventy-five heroes (the twenty-five of the standard game and, since 2026-12-11,
the fifty of the wild kingdom) and of the words of the keys, with ASCII -- 361 characters in all --, renamed
"PokeShark Display" by `tools/make_font.py`.  It is under the SIL Open Font License 1.1 and keeps it: it is not under
the MIT licence of the rest of this repository.  Its copyright and its licence are in the file (as a font
shows them) and beside it, in `display-LICENSE.txt`.  It is not sold by itself.

## Names

This project is not affiliated with 三国杀 (Sanguosha) or its publisher.  The game's names and the names of
its cards and heroes belong to their owners, and the artwork of the game itself is not here; the pictures
of the theme are what the sections above say of them.  What is licensed here as its own is the code.
