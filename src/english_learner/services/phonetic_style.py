"""音标口径规范化：把英式记号兜底转换成本项目的美式音标体系。

prompt 已经要求 AI 输出美式音标（General American），但模型偶尔仍会带回
英式习惯记号（最常见的是 /əʊ/）。查词 / 预取 / 短语 / 文章难词四个落库
入口统一过一遍 `to_american`，保证库里与音标速查表（phonetics_reference）
符号体系一致：/oʊ/、/ɛ/、/ɑ/、/ɔ/、/ɝ/、/ɚ/，不使用长音符 /ː/。

纯字符串替换，不联网、不依赖 PySide6，方便单测。
注意：storage/db.py 的 v12/v13 迁移里有一份同语义的 SQL REPLACE 链
（负责转换数据库里的存量音标），改本文件的规则要同步改那份 SQL。
Java 对照：≈ 一个无状态的 Normalizer 工具类（私有规则表 + 静态方法）。
作者：lson
"""

from __future__ import annotations

import re

# 逐对替换的英式记号（顺序敏感：长的 / 带 (r) 的组合必须排在短记号前面）：
# - əʊ → oʊ：loan 英式 /ləʊn/ → 美式 /loʊn/；
# - eə/ɪə/ʊə → ɛr/ɪr/ʊr：英式双元音 + r 音节的“平滑音”写法；
# - ɜː(r)/ɜr → ɝ：重读儿化（bird 英式 /bɜːd/ → 美式 /bɝd/）；
# - ə(r) → ɚ：牛津式双标记号（英式 /əˈfɪsə(r)/ → 美式 /əˈfɪsɚ/），
#   “(r)”表示美式发音带 r；其余元音后的 (r)（如 /kɑː(r)/）统一变 r；
# - ɒ → ɑ：英式短 o 与美式 /ɑ/ 对应（hot /hɒt/ → /hɑt/）。
_PAIRS: tuple[tuple[str, str], ...] = (
    ("əʊ", "oʊ"),
    ("eə(r)", "ɛr"),
    ("eə", "ɛr"),
    ("ɪə(r)", "ɪr"),
    ("ɪə", "ɪr"),
    ("ʊə(r)", "ʊr"),
    ("ʊə", "ʊr"),
    ("ɜː(r)", "ɝ"),
    ("ɜːr", "ɝ"),
    ("ɜː", "ɝ"),
    ("ɜ(r)", "ɝ"),
    ("ɜr", "ɝ"),
    ("ə(r)", "ɚ"),
    ("(r)", "r"),
    ("ɒ", "ɑ"),
)

# 独立的 /e/（不在 /eɪ/ 里）写成 /ɛ/：bed /bed/ → /bɛd/。
# 音标字符串里 e 只作为元音出现，负向前瞻即可，不会误伤 /eɪ/。
_LONE_E = re.compile(r"e(?!ɪ)")


def to_american(phonetic: str) -> str:
    """把一条音标里的英式记号替换成美式体系；空串原样返回。

    只做无损替换：输入已是美式时输出与输入完全一致，
    因此可以无条件套在 AI 返回的 phonetic 字段上。
    """
    result = phonetic or ""
    if not result:
        return result
    for old, new in _PAIRS:
        result = result.replace(old, new)
    # 美式体系不用长音符：/iː uː ɑː ɔː/ 统一去掉 /ː/（上面的 ɜː 已先行处理）。
    result = result.replace("ː", "")
    result = _LONE_E.sub("ɛ", result)
    return result
