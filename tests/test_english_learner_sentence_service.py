"""句子解析服务测试（PG4）：缓存、哈希、版本、超时参数、失败路径。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from english_learner.models.entities import Article, SentenceNote, now_iso
from english_learner.services.ai_client import AIError
from english_learner.services.learner_memory import LearnerMemory
from english_learner.services.selection import sentence_digest
from english_learner.services.sentence_service import (
    SENTENCE_ANALYSIS_VERSION,
    SENTENCE_MAX_TOKENS,
    SENTENCE_TIMEOUT_SECONDS,
    SentenceService,
)
from english_learner.storage.db import Database

SENTENCE = "The study found that sleep improves memory."


class FakeCompleter:
    def __init__(self, *replies: str | Exception) -> None:
        self.replies = list(replies)
        self.calls = 0
        self.messages: list[list[dict[str, str]]] = []
        self.tasks: list[str] = []
        self.temperatures: list[float | None] = []
        self.max_tokens: list[int | None] = []
        self.timeouts: list[float | None] = []

    def complete_json(
        self,
        messages,
        *,
        temperature=None,
        max_tokens=None,
        timeout=None,
        task="",
    ) -> str:
        self.calls += 1
        self.messages.append(messages)
        self.tasks.append(task)
        self.temperatures.append(temperature)
        self.max_tokens.append(max_tokens)
        self.timeouts.append(timeout)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


@pytest.fixture
def db(tmp_path: Path):
    database = Database(tmp_path / "data.db")
    yield database
    database.close()


def make_article(db: Database, *, date: str = "2026-12-14") -> Article:
    return db.articles.insert(
        Article(
            article_date=date,
            title="Sleep and Memory",
            content=f"{SENTENCE} It also helps attention.",
            level="B1",
            created_at=now_iso(),
        )
    )


def payload(**overrides) -> str:
    data = {
        "main_clause": "The study found that sleep improves memory.",
        "chunks": [
            {"text": "The study", "role": "主语"},
            {"text": "found", "role": "谓语"},
            {"text": "that sleep improves memory", "role": "宾语从句"},
        ],
        "grammar_points": [
            {
                "name": "宾语从句",
                "explanation": "that 引导从句作 found 的宾语，从句用陈述语序。",
                "pattern": "find that + 主语 + 谓语",
                "example": "The study found that exercise helps mood.",
            }
        ],
        "literal_translation": "这项研究发现睡眠能改善记忆。",
        "natural_translation": "该研究表明，睡眠有助于提高记忆力。",
        "takeaway": "The study found that + 主语 + 谓语 + 其他.",
    }
    data.update(overrides)
    return json.dumps(data, ensure_ascii=False)


def make_cached_note(article_id: int | None, **overrides) -> SentenceNote:
    values = {
        "sentence": SENTENCE,
        "analysis": {"main_clause": "旧主干"},
        "article_id": article_id,
        "sentence_hash": sentence_digest(SENTENCE),
        "version": SENTENCE_ANALYSIS_VERSION,
        "created_at": "2026-01-01T00:00:00",
    }
    values.update(overrides)
    return SentenceNote(**values)


def test_explain_calls_ai_and_stores_result(db: Database) -> None:
    article = make_article(db)
    assert article.id is not None
    fake = FakeCompleter(payload())
    service = SentenceService(fake, db.sentence_notes)

    note = service.explain(article.id, f"  {SENTENCE}\n", "A short paragraph.", "B1")

    assert fake.calls == 1
    assert fake.tasks == ["句子解析"]
    assert fake.temperatures == [0.2]
    assert fake.max_tokens == [SENTENCE_MAX_TOKENS]
    assert fake.timeouts == [SENTENCE_TIMEOUT_SECONDS]
    assert note.sentence == SENTENCE
    assert note.sentence_hash == sentence_digest(SENTENCE)
    assert note.version == SENTENCE_ANALYSIS_VERSION
    assert note.article_id == article.id
    assert note.analysis is not None
    assert note.analysis["main_clause"].startswith("The study")
    assert len(note.analysis["chunks"]) == 3
    assert note.analysis["grammar_points"][0]["name"] == "宾语从句"
    assert "睡眠" in note.analysis["literal_translation"]
    assert "睡眠" in note.analysis["natural_translation"]
    assert note.analysis["takeaway"].startswith("The study found that")
    assert "可模仿句型" not in note.analysis["takeaway"]

    stored = db.sentence_notes.get(article.id, sentence_digest(SENTENCE))
    assert stored is not None and stored.id == note.id


def test_explain_uses_cache_without_ai(db: Database) -> None:
    article = make_article(db)
    assert article.id is not None
    cached = db.sentence_notes.upsert(make_cached_note(article.id))
    fake = FakeCompleter()
    service = SentenceService(fake, db.sentence_notes)

    note = service.explain(article.id, SENTENCE)

    assert fake.calls == 0
    assert note.id == cached.id
    assert note.analysis == {"main_clause": "旧主干"}


def test_explain_force_reanalyzes_and_keeps_created_at(db: Database) -> None:
    article = make_article(db)
    assert article.id is not None
    db.sentence_notes.upsert(make_cached_note(article.id))
    fake = FakeCompleter(payload(main_clause="新的主干"))
    service = SentenceService(fake, db.sentence_notes)

    note = service.explain(article.id, SENTENCE, force=True)

    assert fake.calls == 1
    assert note.analysis is not None
    assert note.analysis["main_clause"] == "新的主干"
    assert note.created_at == "2026-01-01T00:00:00"
    assert len(db.sentence_notes.list_all()) == 1


def test_explain_reanalyzes_stale_version(db: Database) -> None:
    article = make_article(db)
    assert article.id is not None
    db.sentence_notes.upsert(make_cached_note(article.id, version=SENTENCE_ANALYSIS_VERSION - 1))
    fake = FakeCompleter(payload(main_clause="升级后的主干"))
    service = SentenceService(fake, db.sentence_notes)

    note = service.explain(article.id, SENTENCE)

    assert fake.calls == 1
    assert note.version == SENTENCE_ANALYSIS_VERSION
    assert note.analysis is not None
    assert note.analysis["main_clause"] == "升级后的主干"


def test_explain_cache_is_per_article(db: Database) -> None:
    first = make_article(db, date="2026-12-14")
    second = make_article(db, date="2026-12-15")
    assert first.id is not None and second.id is not None
    db.sentence_notes.upsert(make_cached_note(first.id))
    fake = FakeCompleter(payload(main_clause="另一篇文章的主干"))
    service = SentenceService(fake, db.sentence_notes)

    note = service.explain(second.id, SENTENCE)

    assert fake.calls == 1
    assert note.article_id == second.id
    assert note.analysis is not None
    assert note.analysis["main_clause"] == "另一篇文章的主干"


def test_explain_accepts_null_article_id(db: Database) -> None:
    fake = FakeCompleter(payload())
    service = SentenceService(fake, db.sentence_notes)

    note = service.explain(None, SENTENCE)

    assert note.article_id is None
    assert db.sentence_notes.get(None, sentence_digest(SENTENCE)) is not None


@pytest.mark.parametrize(
    "sentence, expected",
    [
        ("", "请先选择一个英文句子"),
        ("这是中文句子", "只支持英文"),
        ("12345", "不是英文句子"),
        ("Too short.", "太短"),
        ("word " * 100, "太长"),
    ],
)
def test_explain_rejects_invalid_sentence_without_ai(
    db: Database, sentence: str, expected: str
) -> None:
    fake = FakeCompleter()
    service = SentenceService(fake, db.sentence_notes)

    with pytest.raises(AIError) as excinfo:
        service.explain(1, sentence)

    assert expected in excinfo.value.message
    assert fake.calls == 0


@pytest.mark.parametrize(
    "data, expected",
    [
        ({"main_clause": ""}, "缺少主干"),
        ({"chunks": []}, "缺少成分切分"),
        ({"literal_translation": ""}, "缺少翻译"),
        ({"natural_translation": ""}, "缺少翻译"),
    ],
)
def test_explain_rejects_incomplete_analysis(db: Database, data: dict, expected: str) -> None:
    article = make_article(db)
    assert article.id is not None
    service = SentenceService(FakeCompleter(payload(**data)), db.sentence_notes)

    with pytest.raises(AIError) as excinfo:
        service.explain(article.id, SENTENCE)

    assert expected in excinfo.value.message
    assert db.sentence_notes.list_all() == []


def test_explain_rejects_invalid_json(db: Database) -> None:
    article = make_article(db)
    assert article.id is not None
    service = SentenceService(FakeCompleter("not json"), db.sentence_notes)

    with pytest.raises(AIError) as excinfo:
        service.explain(article.id, SENTENCE)

    assert "无法解析" in excinfo.value.message


def test_explain_propagates_ai_error_without_storing(db: Database) -> None:
    article = make_article(db)
    assert article.id is not None
    service = SentenceService(FakeCompleter(AIError("网络错误", "请检查网络")), db.sentence_notes)

    with pytest.raises(AIError):
        service.explain(article.id, SENTENCE)

    assert db.sentence_notes.list_all() == []


def test_explain_strips_takeaway_prefix_from_model(db: Database) -> None:
    """模型偶尔仍会自带「可模仿句型：」前缀，落库前统一剥掉，避免界面重复。"""
    article = make_article(db)
    assert article.id is not None
    fake = FakeCompleter(payload(takeaway="可模仿句型：It is + adj + to do."))
    service = SentenceService(fake, db.sentence_notes)

    note = service.explain(article.id, SENTENCE)

    assert note.analysis is not None
    assert note.analysis["takeaway"] == "It is + adj + to do."


def test_explain_caps_chunks_and_grammar_points(db: Database) -> None:
    article = make_article(db)
    assert article.id is not None
    long_chunks = [{"text": f"part{i}", "role": "成分"} for i in range(8)]
    long_points = [{"name": f"语法点{i}", "explanation": "说明"} for i in range(5)]
    fake = FakeCompleter(payload(chunks=long_chunks, grammar_points=long_points))
    service = SentenceService(fake, db.sentence_notes)

    note = service.explain(article.id, SENTENCE)

    assert note.analysis is not None
    assert len(note.analysis["chunks"]) == 6
    assert len(note.analysis["grammar_points"]) == 3


def test_explain_injects_learner_memory(db: Database) -> None:
    article = make_article(db)
    assert article.id is not None
    memory = LearnerMemory(level="B2", error_types=("grammar",))
    fake = FakeCompleter(payload())
    service = SentenceService(fake, db.sentence_notes, memory_provider=lambda: memory)

    service.explain(article.id, SENTENCE)

    prompt = fake.messages[0][-1]["content"]
    assert "【学习者记忆】" in prompt
    assert "近 7 天主要错因：语法" in prompt
