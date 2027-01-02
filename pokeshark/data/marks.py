"""What a skill of the wild kingdom leaves on the table, and the states a hero can be in: identifiers here, the
words of the standard theme beside them.  The rules read the identifiers; a page takes the words from the theme
(``tools/make_theme.py`` writes them there).

A pile is a named place over a hero's card where cards are put one by one (泥, 气, 雾, ...): a zone of its own for
every hero and pile.  A state is something true of a hero that a page shows beside the piles (沙隐: 沙漠蜻蜓 is
hidden in the sand).
"""

from __future__ import annotations


PILES = {
    "mud": "泥",
    "qi": "气",
    "fog": "雾",
    "star": "星",
    "feather": "羽",
    "flower": "花",
    "sand": "沙",
    "doom": "厄",
    "analysis": "析",
    "snow": "雪",
    "life": "生",
}
"""The piles, by the id the rules know them by.  ``analysis`` is the card 3D龙Z lays face down over another hero's
card (分析), which the user's text calls only 武将牌上方的牌.  ``snow`` is the hand 雪妖女 lays over its card as
the 【雪】 of 雪隐: one card each, spent one at a time.  ``life`` is the 【生】 of 哲尔尼亚斯 (the pack L00); the
“梦” of 捷克罗姆's 理想 is a count, not a pile -- the state ``dream`` carries its word for a page."""


STATES = {
    "sand_hide": "沙隐",
    "fanatic": "专爱",
    "lightning": "静电",
    "juji": "狙",
    "burn": "点燃",
    "wish": "祈愿",
    "pouch": "颊囊",
    "disguised": "幻影",
    "gongshi": "攻势",
    "shoushi": "守势",
    "scare": "吓",
    "du": "毒",
    "zhong": "种",
    "lin": "鳞",
    "chi": "齿",
    "chained": "连环",
    "dream": "梦",
    "substitute": "替身",
}
"""The states a hero (or, for 切裂, a card) can be shown in: the id, and the word a page writes."""
