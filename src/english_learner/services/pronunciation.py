"""单词发音：在线获取美音并落本地缓存。

设计约定（2026-12 确认）：
- 音源固定为有道词典美音接口（`type=2`），不提供口音 / 音源切换；
- 第一次播放时下载，成功才写缓存；之后直接读缓存，完全离线；
- 下载失败不写任何“负面缓存”，用户再次点击就是重试；
- 服务层只负责“把单词变成缓存文件”，不依赖 PySide6，播放交给 GUI。

Java 对照：≈ 一个带本地文件缓存的 AudioRepository。`fetch()` 返回结果对象
而不是抛异常，播放器只需要看 `ok` 字段。
"""

from __future__ import annotations

import hashlib
import logging
import re
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

logger = logging.getLogger(__name__)

# 有道词典发音接口：type=1 英音、type=2 美音。本项目只使用美音。
YOUDAO_AUDIO_URL = "https://dict.youdao.com/dictvoice?audio={word}&type=2"

# 缓存目录相对 `%APPDATA%/EnglishLearner` 的位置；口音写死，便于以后扩展时隔离。
AUDIO_CACHE_SUBDIR = Path("audio") / "youdao-us"

# 单次请求超时（秒）；发音文件只有十几 KB，超过这个时间基本就是网络异常。
REQUEST_TIMEOUT_SECONDS = 10.0

# 缓存上限：约 10KB/词，200MB 足够存上万个词；超出后按最久未使用删除。
DEFAULT_CACHE_LIMIT_BYTES = 200 * 1024 * 1024

_USER_AGENT = "DailyEnglish/0.1 (local pronunciation cache)"
_MAX_SLUG_LENGTH = 32
_WORD_RE = re.compile(r"^[A-Za-z][A-Za-z'\-]*$")

# 下载函数签名：URL → (音频字节, Content-Type)。抽成参数便于单测注入。
AudioFetcher = Callable[[str], tuple[bytes, str]]


@dataclass(frozen=True)
class PronunciationResult:
    """一次发音获取的结果；失败时 `error` 是可以直接展示给用户的中文提示。"""

    ok: bool
    path: Path | None = None
    cached: bool = False
    error: str = ""


def normalize_pronunciation_word(raw: str) -> str:
    """把界面上的词规范成发音查询键：去首尾标点、转小写。

    只接受单个英文单词（允许撇号和连字符）；数字、中文、短语返回空串，
    避免把奇怪的查询发给音源。
    """
    value = (raw or "").strip().strip("\"'“”‘’()[]{}<>.,;:!?…—–-").strip().lower()
    return value if value and _WORD_RE.match(value) else ""


def _looks_like_mp3(data: bytes) -> bool:
    """确认响应/缓存确实是 MP3，避免把 HTML 错误页或其它格式当成可播放缓存。

    音源固定为有道 MP3，所以下载校验与缓存命中校验使用同一口径：
    ID3 标签或 MPEG 帧同步头。不能只看 `Content-Type: audio/*`，否则
    `audio/ogg` 之类会被写入缓存，但下次命中又因文件头不符被拒绝。
    """
    if not data:
        return False
    if data[:3] == b"ID3":
        return True
    return len(data) >= 2 and data[0] == 0xFF and (data[1] & 0xE0) == 0xE0


def _fetch_url(url: str) -> tuple[bytes, str]:
    """默认下载实现：标准库 urllib，不引入额外依赖。"""
    request = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
        return response.read(), response.headers.get_content_type()


class PronunciationService:
    """发音下载与本地缓存。"""

    def __init__(
        self,
        cache_dir: Path,
        *,
        fetcher: AudioFetcher | None = None,
        max_cache_bytes: int = DEFAULT_CACHE_LIMIT_BYTES,
    ) -> None:
        self.cache_dir = Path(cache_dir)
        self._fetcher = fetcher or _fetch_url
        self._max_cache_bytes = max(0, int(max_cache_bytes))

    # ------------------------------------------------------------------ 路径
    def cache_path(self, word: str) -> Path | None:
        """单词对应的缓存文件路径；不是有效英文单词时返回 None。"""
        normalized = normalize_pronunciation_word(word)
        if not normalized:
            return None
        digest = hashlib.sha1(normalized.encode("utf-8")).hexdigest()
        slug = re.sub(r"[^a-z0-9]+", "-", normalized).strip("-")[:_MAX_SLUG_LENGTH]
        return self.cache_dir / f"{slug or 'word'}-{digest[:12]}.mp3"

    def cached_file(self, word: str) -> Path | None:
        """已缓存且非空的音频文件；缓存损坏（0 字节）按未命中处理。"""
        path = self.cache_path(word)
        if path is None:
            return None
        try:
            if not path.is_file() or path.stat().st_size <= 0:
                return None
            # 非空也可能是损坏 / 外部改坏的文件：校验 MP3 头，避免永久命中坏缓存。
            with path.open("rb") as handle:
                header = handle.read(4)
            if not _looks_like_mp3(header):
                logger.warning("发音缓存文件头不合法，按未命中处理：%s", path)
                return None
            # 读缓存时更新 mtime，LRU 清理才不会把常听的词删掉。
            try:
                path.touch()
            except OSError:
                pass
            return path
        except OSError:
            return None

    # ------------------------------------------------------------------ 获取
    def fetch(self, word: str) -> PronunciationResult:
        """缓存优先；未命中时下载并写缓存。失败返回可重试的结果对象。"""
        path = self.cache_path(word)
        if path is None:
            return PronunciationResult(ok=False, error="请选择一个英文单词。")

        cached = self.cached_file(word)
        if cached is not None:
            return PronunciationResult(ok=True, path=cached, cached=True)

        url = YOUDAO_AUDIO_URL.format(word=quote(normalize_pronunciation_word(word), safe=""))
        try:
            data, content_type = self._fetcher(url)
        except Exception as exc:  # noqa: BLE001 - 网络异常统一转成用户提示
            logger.warning("发音下载失败：%s", exc)
            return PronunciationResult(ok=False, error="发音下载失败，请检查网络后重试。")

        if not _looks_like_mp3(data):
            logger.warning(
                "发音接口返回非 MP3 内容：content_type=%s size=%s",
                content_type,
                len(data or b""),
            )
            return PronunciationResult(
                ok=False,
                error="发音服务返回了非音频内容，请稍后重试。",
            )

        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            temp_path = path.with_suffix(".part")
            temp_path.write_bytes(data)
            temp_path.replace(path)
        except OSError as exc:
            logger.warning("写入发音缓存失败：%s", exc)
            return PronunciationResult(ok=False, error="发音缓存写入失败，请检查磁盘权限。")

        self._prune_cache(keep=path)
        return PronunciationResult(ok=True, path=path, cached=False)

    # ------------------------------------------------------------------ 清理
    def _prune_cache(self, *, keep: Path | None = None) -> None:
        """超过上限时按最久未使用删除。

        `keep` 是本次刚写入的文件：即使上限设得很小也先保留它，避免
        “刚下载就被清理、结果路径指向不存在的文件”。
        """
        if self._max_cache_bytes <= 0:
            return
        entries: list[tuple[float, int, Path]] = []
        total = 0
        try:
            paths = list(self.cache_dir.glob("*.mp3"))
        except OSError:
            return
        for path in paths:
            try:
                stat = path.stat()
            except OSError:
                continue
            entries.append((stat.st_mtime, stat.st_size, path))
            total += stat.st_size
        if total <= self._max_cache_bytes:
            return

        entries.sort(key=lambda item: item[0])
        while total > self._max_cache_bytes and len(entries) > 1:
            candidate = next(
                (item for item in entries if keep is None or item[2] != keep),
                entries[0],
            )
            entries.remove(candidate)
            _mtime, size, path = candidate
            try:
                path.unlink()
                total -= size
            except OSError:
                continue
