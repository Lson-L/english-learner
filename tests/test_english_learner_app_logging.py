"""控制台日志编码测试：Git Bash（管道 + UTF-8）下中文日志不能乱码。

背景：Windows 下 Python 只在“真实控制台”走 Unicode API；输出被管道接走
（mintty 就是管道）时按系统 ANSI 代码页（简体中文为 cp936 / GBK）编码，
而 Git Bash 按 UTF-8 解码，于是中文变成乱码。
"""

from __future__ import annotations

import io

from english_learner.app import _ensure_utf8_console


def test_gbk_pipe_is_reconfigured_to_utf8() -> None:
    raw = io.BytesIO()
    stream = io.TextIOWrapper(raw, encoding="gbk", errors="backslashreplace")

    _ensure_utf8_console(stream)
    stream.write("启动 Daily English")
    stream.flush()

    assert stream.encoding.lower() == "utf-8"
    assert raw.getvalue() == "启动 Daily English".encode()


def test_utf8_stream_is_left_alone() -> None:
    class FakeStream:
        encoding = "utf-8"

        def reconfigure(self, **kwargs) -> None:
            raise AssertionError("已经是 UTF-8，不应重配置")

    _ensure_utf8_console(FakeStream())


def test_stream_without_reconfigure_is_tolerated() -> None:
    class LegacyStream:
        encoding = "gbk"

    _ensure_utf8_console(LegacyStream())
