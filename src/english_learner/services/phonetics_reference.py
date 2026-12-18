"""美式音标速查数据：17 个元音 + 24 个辅音。

纯数据模块，不依赖 PySide6，方便单测与后续复用。
条目里的中文提示只是发音辅助，不能完全代替口型与听音。
例词音标（`example_phonetic`）与表内符号体系保持一致（/goʊ/、/ɛ/、/ɝ/），
双音节词标主重音，单音节词不标。

Java 对照：≈ 一个只读的静态常量表（枚举 + 说明文本），由界面层渲染。
作者：lson
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PhoneticEntry:
    """一条音标：符号、中文近似提示、简单例词及其完整音标。"""

    symbol: str
    hint: str
    example: str
    example_phonetic: str


@dataclass(frozen=True)
class PhoneticGroup:
    """一类音标（元音 / 辅音）。"""

    title: str
    entries: tuple[PhoneticEntry, ...]


VOWELS: tuple[PhoneticEntry, ...] = (
    PhoneticEntry("/i/", "长“衣”，嘴角咧开", "see", "/si/"),
    PhoneticEntry("/ɪ/", "短“衣”，放松", "sit", "/sɪt/"),
    PhoneticEntry("/eɪ/", "“诶”滑向“衣”", "say", "/seɪ/"),
    PhoneticEntry("/ɛ/", "短“哎”，嘴稍开", "bed", "/bɛd/"),
    PhoneticEntry("/æ/", "“哎”压扁，嘴张大", "cat", "/kæt/"),
    PhoneticEntry("/ɑ/", "长“啊”，嘴张大", "father", "/ˈfɑðɚ/"),
    PhoneticEntry("/ɔ/", "“奥”偏圆唇；部分美式与 /ɑ/ 合并", "saw", "/sɔ/"),
    PhoneticEntry("/oʊ/", "“欧”，嘴唇收圆", "go", "/goʊ/"),
    PhoneticEntry("/ʊ/", "短“乌”，放松", "book", "/bʊk/"),
    PhoneticEntry("/u/", "长“乌”，嘴唇收圆", "food", "/fud/"),
    PhoneticEntry("/ʌ/", "短“啊”偏“呃”", "cup", "/kʌp/"),
    PhoneticEntry("/ə/", "轻而短的“呃”", "about", "/əˈbaʊt/"),
    PhoneticEntry("/ɝ/", "儿化“呃”，卷舌", "bird", "/bɝd/"),
    PhoneticEntry("/ɚ/", "轻读儿化“呃”", "teacher", "/ˈtitʃɚ/"),
    PhoneticEntry("/aɪ/", "“啊”滑向“衣”", "my", "/maɪ/"),
    PhoneticEntry("/aʊ/", "“啊”滑向“乌”", "now", "/naʊ/"),
    PhoneticEntry("/ɔɪ/", "“奥”滑向“衣”", "boy", "/bɔɪ/"),
)

CONSONANTS: tuple[PhoneticEntry, ...] = (
    PhoneticEntry("/p/", "轻“泼”，送气", "pen", "/pɛn/"),
    PhoneticEntry("/b/", "“波”，声带振动", "book", "/bʊk/"),
    PhoneticEntry("/t/", "轻“特”，送气", "top", "/tɑp/"),
    PhoneticEntry("/d/", "“得”，声带振动", "dog", "/dɔg/"),
    PhoneticEntry("/k/", "轻“克”，送气", "cat", "/kæt/"),
    PhoneticEntry("/g/", "“哥”，声带振动", "go", "/goʊ/"),
    PhoneticEntry("/f/", "上齿咬下唇吹气", "fish", "/fɪʃ/"),
    PhoneticEntry("/v/", "同 /f/ 但声带振动", "van", "/væn/"),
    PhoneticEntry("/θ/", "咬舌吹气，无声", "think", "/θɪŋk/"),
    PhoneticEntry("/ð/", "咬舌，有声", "this", "/ðɪs/"),
    PhoneticEntry("/s/", "“丝”", "sun", "/sʌn/"),
    PhoneticEntry("/z/", "“兹”，有声", "zoo", "/zu/"),
    PhoneticEntry("/ʃ/", "“诗”", "she", "/ʃi/"),
    PhoneticEntry("/ʒ/", "“日”偏软，有声", "measure", "/ˈmɛʒɚ/"),
    PhoneticEntry("/h/", "轻“喝”", "hat", "/hæt/"),
    PhoneticEntry("/tʃ/", "“吃”", "chair", "/tʃɛr/"),
    PhoneticEntry("/dʒ/", "“知”偏“吉”", "job", "/dʒɑb/"),
    PhoneticEntry("/m/", "闭嘴鼻音“嗯”", "man", "/mæn/"),
    PhoneticEntry("/n/", "舌尖抵上齿龈鼻音", "no", "/noʊ/"),
    PhoneticEntry("/ŋ/", "后鼻音“嗯”", "sing", "/sɪŋ/"),
    PhoneticEntry("/l/", "舌尖抵上齿龈“勒”", "leg", "/lɛg/"),
    PhoneticEntry("/r/", "卷舌“若”，嘴唇略圆", "red", "/rɛd/"),
    PhoneticEntry("/j/", "短“衣”滑向元音", "yes", "/jɛs/"),
    PhoneticEntry("/w/", "“乌”滑向元音", "we", "/wi/"),
)

PHONETIC_GROUPS: tuple[PhoneticGroup, ...] = (
    PhoneticGroup("元音", VOWELS),
    PhoneticGroup("辅音", CONSONANTS),
)

PHONETIC_TIPS: tuple[str, ...] = (
    "美式发音里特别注意：/r/ 要卷舌；/æ/ 比中文“哎”更扁更开；/ə/ 和 /ɚ/ 常出现在非重读音节。",
    "教材符号可能略有差异：/i/ 也写作 /iː/，/ɝ/ 也写作 /ɜr/；"
    "/eɪ/、/oʊ/ 在 KK 音标里常写作 /e/、/o/，/ɛ/ 有些教材写作 /e/。",
    "“长 / 短”不只是拖长音：/i/–/ɪ/、/u/–/ʊ/ 更多是音色与肌肉紧张度的差别。",
    "中文“近似”只能辅助，不能完全代替口型；最好配合录音听，点例词旁的小喇叭可读美式发音。",
)
