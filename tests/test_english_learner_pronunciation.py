"""发音服务测试：固定美音、缓存优先、失败可重试。"""

from __future__ import annotations

import os
import time
from pathlib import Path

from english_learner.services.pronunciation import (
    PronunciationResult,
    PronunciationService,
    normalize_pronunciation_word,
)

# 一段最小的伪 MP3：只用于验证“校验通过并落盘”，不参与真实播放。
AUDIO = b"ID3" + b"\x00" * 64


def make_service(
    tmp_path: Path,
    calls: list[str],
    *,
    data: bytes = AUDIO,
    content_type: str = "audio/mpeg",
    error: Exception | None = None,
    max_cache_bytes: int = 10 * 1024 * 1024,
) -> PronunciationService:
    def fetcher(url: str) -> tuple[bytes, str]:
        calls.append(url)
        if error is not None:
            raise error
        return data, content_type

    return PronunciationService(
        tmp_path / "audio",
        fetcher=fetcher,
        max_cache_bytes=max_cache_bytes,
    )


def test_normalize_word_only_accepts_single_english_word() -> None:
    assert normalize_pronunciation_word("  Hello! ") == "hello"
    assert normalize_pronunciation_word("don't") == "don't"
    assert normalize_pronunciation_word("well-known") == "well-known"
    assert normalize_pronunciation_word("hello world") == ""
    assert normalize_pronunciation_word("中文") == ""
    assert normalize_pronunciation_word("123") == ""


def test_fetch_uses_us_accent_and_writes_cache(tmp_path: Path) -> None:
    calls: list[str] = []
    service = make_service(tmp_path, calls)

    result = service.fetch("Hello")

    assert isinstance(result, PronunciationResult)
    assert result.ok is True
    assert result.cached is False
    assert result.path is not None and result.path.is_file()
    assert result.path.read_bytes() == AUDIO
    assert len(calls) == 1
    assert "type=2" in calls[0]
    assert "audio=hello" in calls[0]


def test_second_fetch_hits_cache_without_network(tmp_path: Path) -> None:
    calls: list[str] = []
    service = make_service(tmp_path, calls)
    first = service.fetch("hello")
    second = service.fetch("hello")

    assert first.ok and second.ok
    assert second.cached is True
    assert second.path == first.path
    assert len(calls) == 1


def test_cache_hit_survives_offline(tmp_path: Path) -> None:
    calls: list[str] = []
    service = make_service(tmp_path, calls)
    service.fetch("hello")

    offline = make_service(tmp_path, calls, error=RuntimeError("offline"))
    result = offline.fetch("hello")

    assert result.ok is True
    assert result.cached is True


def test_invalid_word_returns_error_without_request(tmp_path: Path) -> None:
    calls: list[str] = []
    service = make_service(tmp_path, calls)

    result = service.fetch("hello world")

    assert result.ok is False
    assert "英文单词" in result.error
    assert calls == []


def test_non_audio_response_is_not_cached(tmp_path: Path) -> None:
    calls: list[str] = []
    service = make_service(
        tmp_path,
        calls,
        data=b"<html>error</html>",
        content_type="text/html",
    )

    result = service.fetch("hello")

    assert result.ok is False
    assert "非音频" in result.error
    path = service.cache_path("hello")
    assert path is not None and not path.exists()


def test_download_failure_is_not_negatively_cached(tmp_path: Path) -> None:
    calls: list[str] = []
    service = make_service(tmp_path, calls, error=RuntimeError("network down"))

    first = service.fetch("hello")
    second = service.fetch("hello")

    assert first.ok is False and second.ok is False
    assert len(calls) == 2  # 每次点击都会重试
    path = service.cache_path("hello")
    assert path is not None and not path.exists()


def test_empty_cached_file_is_treated_as_miss(tmp_path: Path) -> None:
    calls: list[str] = []
    service = make_service(tmp_path, calls)
    path = service.cache_path("hello")
    assert path is not None
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"")

    assert service.cached_file("hello") is None
    result = service.fetch("hello")
    assert result.ok is True and result.cached is False
    assert len(calls) == 1


def test_prune_keeps_newest_file_and_stays_under_limit(tmp_path: Path) -> None:
    calls: list[str] = []
    # 每个音频 67 字节；上限 150 字节，第三次下载后必须删掉最旧的两个之一。
    service = make_service(tmp_path, calls, max_cache_bytes=150)

    for index, word in enumerate(("alpha", "beta", "gamma")):
        result = service.fetch(word)
        assert result.ok is True
        # 文件系统 mtime 精度有限，手动拉开时间，保证 LRU 顺序明确。
        assert result.path is not None
        os.utime(result.path, (time.time() - 10 + index, time.time() - 10 + index))

    files = sorted(service.cache_dir.glob("*.mp3"))
    assert 1 <= len(files) <= 2
    newest = service.cache_path("gamma")
    assert newest is not None and newest in files
    assert sum(path.stat().st_size for path in files) <= 220  # 至少删掉一个旧文件


def test_cache_path_is_stable_and_word_specific(tmp_path: Path) -> None:
    service = make_service(tmp_path, [])

    assert service.cache_path("Hello") == service.cache_path("hello")
    assert service.cache_path("hello") != service.cache_path("world")
    assert service.cache_path("hello") is not None
    assert service.cache_path("hello world") is None


def test_corrupt_nonempty_cache_is_treated_as_miss(tmp_path: Path) -> None:
    calls: list[str] = []
    service = make_service(tmp_path, calls)
    path = service.cache_path("hello")
    assert path is not None
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"not-an-mp3")

    assert service.cached_file("hello") is None
    result = service.fetch("hello")

    assert result.ok is True and result.cached is False
    assert path.read_bytes() == AUDIO
    assert len(calls) == 1


def test_audio_mime_with_non_mp3_body_is_rejected(tmp_path: Path) -> None:
    """Content-Type 是 audio/* 但内容不是 MP3 时也不能缓存，保证与命中校验同口径。"""
    calls: list[str] = []
    service = make_service(
        tmp_path,
        calls,
        data=b"OggS-not-mp3",
        content_type="audio/ogg",
    )

    result = service.fetch("hello")

    assert result.ok is False
    path = service.cache_path("hello")
    assert path is not None and not path.exists()


def test_non_mp3_header_in_cache_is_treated_as_miss(tmp_path: Path) -> None:
    calls: list[str] = []
    service = make_service(tmp_path, calls)
    path = service.cache_path("hello")
    assert path is not None
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"OggS-not-mp3")

    assert service.cached_file("hello") is None
    result = service.fetch("hello")
    assert result.ok is True and result.cached is False
