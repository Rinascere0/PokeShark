"""Private, deterministic AI personality tendencies: the 25 standard heroes, the 72 of the wild kingdom's six packs, and the 13 of 七域传说.

The tendency of a hero of the wild kingdom is read off what its skills do (aggression: attacks; control: takes and
discards; support: heals and gives; stockpiling: draws and keeps; caution: defends and keeps its own).  It is a
first choice, to be tuned once the heroes have been played."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Personality(StrEnum):
    AGGRESSION = "aggression"
    CAUTION = "caution"
    CONTROL = "control"
    SUPPORT = "support"
    STOCKPILING = "stockpiling"


@dataclass(frozen=True, slots=True)
class PersonalityDefinition:
    primary: Personality
    secondary: Personality


# The 70/30 choice is made once for each hero and match seed by the AI policy.
PERSONALITIES_BY_HERO: dict[str, PersonalityDefinition] = {
    "caocao": PersonalityDefinition(Personality.CONTROL, Personality.CAUTION),
    "simayi": PersonalityDefinition(Personality.CAUTION, Personality.CONTROL),
    "xiahoudun": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "zhangliao": PersonalityDefinition(Personality.CONTROL, Personality.AGGRESSION),
    "xuchu": PersonalityDefinition(Personality.AGGRESSION, Personality.CAUTION),
    "guojia": PersonalityDefinition(Personality.SUPPORT, Personality.STOCKPILING),
    "zhenji": PersonalityDefinition(Personality.CAUTION, Personality.STOCKPILING),
    "liubei": PersonalityDefinition(Personality.SUPPORT, Personality.CAUTION),
    "guanyu": PersonalityDefinition(Personality.AGGRESSION, Personality.SUPPORT),
    "zhangfei": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "zhugeliang": PersonalityDefinition(Personality.STOCKPILING, Personality.CONTROL),
    "zhaoyun": PersonalityDefinition(Personality.SUPPORT, Personality.CAUTION),
    "machao": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "huangyueying": PersonalityDefinition(Personality.STOCKPILING, Personality.CONTROL),
    "sunquan": PersonalityDefinition(Personality.CONTROL, Personality.CAUTION),
    "ganning": PersonalityDefinition(Personality.CONTROL, Personality.AGGRESSION),
    "lvmeng": PersonalityDefinition(Personality.STOCKPILING, Personality.CAUTION),
    "huanggai": PersonalityDefinition(Personality.AGGRESSION, Personality.SUPPORT),
    "zhouyu": PersonalityDefinition(Personality.CONTROL, Personality.AGGRESSION),
    "daqiao": PersonalityDefinition(Personality.CONTROL, Personality.SUPPORT),
    "luxun": PersonalityDefinition(Personality.CAUTION, Personality.STOCKPILING),
    "sunshangxiang": PersonalityDefinition(Personality.SUPPORT, Personality.AGGRESSION),
    "huatuo": PersonalityDefinition(Personality.SUPPORT, Personality.CAUTION),
    "lvbu": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "diaochan": PersonalityDefinition(Personality.CONTROL, Personality.CAUTION),
    # the wild kingdom
    "excadrill": PersonalityDefinition(Personality.CAUTION, Personality.CONTROL),
    "xatu": PersonalityDefinition(Personality.SUPPORT, Personality.STOCKPILING),
    "hoothoot": PersonalityDefinition(Personality.STOCKPILING, Personality.CAUTION),
    "hawlucha": PersonalityDefinition(Personality.AGGRESSION, Personality.SUPPORT),
    "kingdra": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "accelgor": PersonalityDefinition(Personality.CONTROL, Personality.AGGRESSION),
    "scizor": PersonalityDefinition(Personality.CONTROL, Personality.AGGRESSION),
    "aipom": PersonalityDefinition(Personality.STOCKPILING, Personality.CAUTION),
    "mudsdale": PersonalityDefinition(Personality.CONTROL, Personality.AGGRESSION),
    "chandelure": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "clefable": PersonalityDefinition(Personality.CAUTION, Personality.CONTROL),
    "sableye": PersonalityDefinition(Personality.CONTROL, Personality.CAUTION),
    "rotom": PersonalityDefinition(Personality.CONTROL, Personality.SUPPORT),
    "umbreon": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "kangaskhan": PersonalityDefinition(Personality.STOCKPILING, Personality.CAUTION),
    "froslass": PersonalityDefinition(Personality.CONTROL, Personality.AGGRESSION),
    "conkeldurr": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "porygonz": PersonalityDefinition(Personality.CONTROL, Personality.STOCKPILING),
    "espeon": PersonalityDefinition(Personality.STOCKPILING, Personality.CAUTION),
    "serperior": PersonalityDefinition(Personality.CAUTION, Personality.STOCKPILING),
    "togekiss": PersonalityDefinition(Personality.SUPPORT, Personality.CONTROL),
    "donphan": PersonalityDefinition(Personality.AGGRESSION, Personality.CAUTION),
    "weavile": PersonalityDefinition(Personality.CONTROL, Personality.AGGRESSION),
    "staraptor": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "emboar": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "beautifly": PersonalityDefinition(Personality.STOCKPILING, Personality.SUPPORT),
    "bellossom": PersonalityDefinition(Personality.SUPPORT, Personality.STOCKPILING),
    "starmie": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "meowth": PersonalityDefinition(Personality.STOCKPILING, Personality.CONTROL),
    "latias": PersonalityDefinition(Personality.CONTROL, Personality.SUPPORT),
    "latios": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "metagross": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "talonflame": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "medicham": PersonalityDefinition(Personality.AGGRESSION, Personality.CAUTION),
    "chansey": PersonalityDefinition(Personality.SUPPORT, Personality.CAUTION),
    "gardevoir": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "comfey": PersonalityDefinition(Personality.SUPPORT, Personality.AGGRESSION),
    "bisharp": PersonalityDefinition(Personality.CONTROL, Personality.AGGRESSION),
    "gallade": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "aegislash": PersonalityDefinition(Personality.CONTROL, Personality.AGGRESSION),
    "absol": PersonalityDefinition(Personality.CONTROL, Personality.AGGRESSION),
    "mightyena": PersonalityDefinition(Personality.AGGRESSION, Personality.STOCKPILING),
    "pachirisu": PersonalityDefinition(Personality.SUPPORT, Personality.STOCKPILING),
    "infernape": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "manectric": PersonalityDefinition(Personality.CONTROL, Personality.AGGRESSION),
    "flygon": PersonalityDefinition(Personality.CAUTION, Personality.CONTROL),
    "zoroark": PersonalityDefinition(Personality.CONTROL, Personality.AGGRESSION),
    "ditto": PersonalityDefinition(Personality.SUPPORT, Personality.CONTROL),
    "lucario": PersonalityDefinition(Personality.SUPPORT, Personality.CAUTION),
    "delphox": PersonalityDefinition(Personality.CONTROL, Personality.STOCKPILING),
    "exeggutor": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "landorus": PersonalityDefinition(Personality.CONTROL, Personality.AGGRESSION),
    "shaymin": PersonalityDefinition(Personality.STOCKPILING, Personality.CAUTION),
    "gliscor": PersonalityDefinition(Personality.CONTROL, Personality.SUPPORT),
    "ferrothorn": PersonalityDefinition(Personality.CONTROL, Personality.AGGRESSION),
    "garchomp": PersonalityDefinition(Personality.AGGRESSION, Personality.CAUTION),
    "klinklang": PersonalityDefinition(Personality.STOCKPILING, Personality.AGGRESSION),
    "zangoose": PersonalityDefinition(Personality.CONTROL, Personality.AGGRESSION),
    "quagsire": PersonalityDefinition(Personality.CAUTION, Personality.STOCKPILING),
    "magearna": PersonalityDefinition(Personality.AGGRESSION, Personality.STOCKPILING),
    "mamoswine": PersonalityDefinition(Personality.CAUTION, Personality.AGGRESSION),
    "keldeo": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "greninja": PersonalityDefinition(Personality.AGGRESSION, Personality.STOCKPILING),
    "meloetta": PersonalityDefinition(Personality.AGGRESSION, Personality.STOCKPILING),
    "blaziken": PersonalityDefinition(Personality.AGGRESSION, Personality.STOCKPILING),
    "mew": PersonalityDefinition(Personality.CONTROL, Personality.STOCKPILING),
    "alakazam": PersonalityDefinition(Personality.CONTROL, Personality.AGGRESSION),
    "terrakion": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "kartana": PersonalityDefinition(Personality.AGGRESSION, Personality.STOCKPILING),
    "victini": PersonalityDefinition(Personality.CONTROL, Personality.STOCKPILING),
    "dragonite": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "machamp": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    # the thirteen of 七域传说 (the pack L00, 2026-12-23), read off their skills as the others were
    "mewtwo": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "hooh": PersonalityDefinition(Personality.SUPPORT, Personality.AGGRESSION),
    "lugia": PersonalityDefinition(Personality.CAUTION, Personality.CONTROL),
    "groudon": PersonalityDefinition(Personality.AGGRESSION, Personality.STOCKPILING),
    "kyogre": PersonalityDefinition(Personality.CONTROL, Personality.SUPPORT),
    "dialga": PersonalityDefinition(Personality.CONTROL, Personality.SUPPORT),
    "palkia": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "reshiram": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "zekrom": PersonalityDefinition(Personality.STOCKPILING, Personality.AGGRESSION),
    "xerneas": PersonalityDefinition(Personality.SUPPORT, Personality.STOCKPILING),
    "yveltal": PersonalityDefinition(Personality.AGGRESSION, Personality.CONTROL),
    "solgaleo": PersonalityDefinition(Personality.AGGRESSION, Personality.CAUTION),
    "lunala": PersonalityDefinition(Personality.CONTROL, Personality.SUPPORT),
}
