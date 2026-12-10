"""The look of the page: its colours, its font and its stylesheet.

Dark, to sit beside the lobby of Pokemon Battle Env.  The stylesheet is set on the page control itself and never
on the application, so that the look of whatever hosts the page does not change.
"""

from __future__ import annotations

import re

TOKENS = {
    "background": "#12181f",      # the page
    "surface": "#1a222e",         # panels
    "card": "#243040",            # buttons, chips
    "border": "#34435a",
    "accent": "#e2b23a",          # the chosen card, the seat whose turn it is
    "accent_dim": "#8a7232",
    "text": "#e9edf4",
    "muted": "#9aa7b9",
    "disabled": "#62708a",
    "danger": "#e06c74",
    "success": "#5fc494",
    "hover": "#2c3a4d",
    "pressed": "#1f2a39",
    "selected": "#30466b",
    "primary": "#3558d6",
    "primary_hover": "#4568e8",
    "primary_pressed": "#2f4cb8",
    "paper": "#f5eedc",           # a card's face
    "ink": "#22262e",             # what is printed on it
    "red_suit": "#c0392b",
    "black_suit": "#23272e",
    "table": "#1b2733",           # the felt of the table
    "private": "#e2b23a",         # a line of the log only I was told
    "turn": "#7f8da3",            # the number of a turn in the log
    "tooltip": "#0d121b",
}

FONT = ('"Microsoft YaHei UI", "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", "Noto Sans SC", '
        '"Source Han Sans SC", "WenQuanYi Micro Hei", sans-serif')

STYLE = """
QWidget { color: @text@; font-family: __FONT__; font-size: 13px; }
QLabel { background: transparent; }
QLabel#Title { font-size: 16px; font-weight: 600; }
QLabel#Subtitle { color: @muted@; font-size: 13px; }
QLabel#Headline { font-size: 34px; font-weight: 700; }
QLabel#Verdict { font-size: 16px; color: @muted@; }
QLabel#Context { color: @text@; font-size: 13px; }
QLabel#Hint { color: @muted@; font-size: 12px; }
QLabel#Note { color: @danger@; font-size: 13px; }
QFrame#Panel { background: @surface@; border: 1px solid @border@; border-radius: 10px; }
QFrame#Overlay { background-color: rgba(18, 24, 31, 214); }
QPushButton { background: @card@; color: @text@; border: 1px solid @border@; border-radius: 6px;
              padding: 5px 14px; min-height: 19px; }
QPushButton:hover { background: @hover@; border-color: #55688a; }
QPushButton:pressed { background: @pressed@; }
QPushButton:disabled { color: @disabled@; border-color: #2a3547; background: #1c2532; }
QPushButton:checked { background: @selected@; border-color: @accent@; color: #ffffff; }
QPushButton:focus { border-color: @accent@; }
QPushButton#Primary { background: @primary@; border-color: @primary@; color: #ffffff; font-weight: 600;
                      padding: 7px 26px; }
QPushButton#Primary:hover { background: @primary_hover@; }
QPushButton#Primary:pressed { background: @primary_pressed@; }
QPushButton#Primary:disabled { background: #2a3347; border-color: #2a3347; color: @disabled@; }
QPushButton#Danger { color: @danger@; border-color: #7a3f45; }
QPushButton#Danger:hover { background: #3a2329; border-color: @danger@; }
QPushButton#Danger:checked, QPushButton#Danger[arming="true"] { background: @danger@; color: #ffffff;
                                                                border-color: @danger@; }
QPushButton#Speed { padding: 4px 9px; min-width: 30px; }
QPushButton#Pass { color: @muted@; }
QPushButton#Skill { color: @accent@; border-color: @accent_dim@; padding: 4px 6px; }
QPushButton#Skill:hover { background: @hover@; border-color: @accent@; }
QPushButton#Skill:disabled { color: @disabled@; border-color: @border@; background: transparent; }
QPushButton#Skill:checked { background: @selected@; border-color: @accent@; color: #ffffff; }
QLabel#SkillTag { color: @muted@; background: @card@; border: 1px solid @border@; border-radius: 6px; font-size: 12px; }
QPushButton#Option { padding: 4px 10px; text-align: left; }
QComboBox { background: @card@; color: @text@; border: 1px solid @border@; border-radius: 6px; padding: 4px 10px;
            min-height: 22px; }
QComboBox:hover { border-color: #55688a; }
QComboBox:disabled { color: @disabled@; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView { background: @surface@; color: @text@; border: 1px solid @border@;
                              selection-background-color: @selected@; selection-color: #ffffff; outline: 0; }
QLineEdit { background: @card@; color: @text@; border: 1px solid @border@; border-radius: 6px; padding: 4px 10px;
            min-height: 20px; }
QLineEdit:disabled { color: @disabled@; }
QTextBrowser#Log { background: @surface@; border: 1px solid @border@; border-radius: 10px; padding: 4px 6px;
                   font-size: 12px; }
QScrollBar:vertical { background: transparent; width: 8px; margin: 2px; }
QScrollBar::handle:vertical { background: #3b475c; border-radius: 4px; min-height: 24px; }
QScrollBar::handle:vertical:hover { background: #4c5c76; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QToolTip { background: @tooltip@; color: @text@; border: 1px solid #465571; padding: 5px 7px; font-size: 12px; }
"""


def paint(text: str) -> str:
    """``@name@`` in ``text`` becomes the colour ``name`` of the tokens."""
    return re.sub(r"@([a-z_]+)@", lambda found: TOKENS[found.group(1)], text)


def stylesheet() -> str:
    """The stylesheet of the page control."""
    return paint(STYLE).replace("__FONT__", FONT)
