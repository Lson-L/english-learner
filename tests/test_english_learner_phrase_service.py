"""短语查询服务测试（PG3）：缓存、旧版重查、失败回退、不写 word_forms。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from english_learner.models.entities import Article, Word, now_iso, today_str
from english_learner.services.ai_client import AIError
from english_learner.services.learner_memory import LearnerMemory
from english_learner.services.phrase_service import (
    PHRASE_DEFINITION_VERSION,
    PhraseService,
)
from english_learner.storage.db import Database


class FakeCompleter:
    def __init__(self, *replies: str | Exception) -> None:
        self.replies = list(replies)
        self.calls = 0
        self.messages: list[list[dict[str, str]]] = []
        self.tasks: list[str] = []

    def complete_json(self, messages, *, temperature=None, max_tokens=None, task="") -> str:
        self.calls += 1
        self.messages.append(messages)
        self.tasks.append(task)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


@pytest.fixture
def db(tmp_path: Path):
    database = Database(tmp_path / "data.db")
    yield database
    database.close()


def make_phrase(**overrides) -> Word:
    values = {
        "lemma": "give up",
        "display_form": "give up",
        "pos": "phrase",
        "meaning_cn": "1. 放弃（本句义）",
        "meaning_en": "to stop trying",
        "kind": "phrase",
        "extra": {"type": "phrasal_verb", "structure": "give + up"},
        "definition_version": PHRASE_DEFINITION_VERSION,
        "in_vocabulary": True,
        "due_date": today_str(),
        "created_at": now_iso(),
        "updated_at": now_iso(),
    }
    values.update(overrides)
    return Word(**values)


def payload(**overrides) -> str:
    data = {
        "phrase": "give up",
        "base_form": "give up",
        "type": "phrasal_verb",
        "phonetic": "/ɡɪv ʌp/",
        "meaning_cn": "1. 放弃（本句义） 2. 让出；交出",
        "meaning_en": "to stop trying; to surrender",
        "structure": "give + up；代词放中间：give it up",
        "usage": "后接名词或动名词",
        "confusables": ["give in 屈服", "give away 赠送 / 泄露"],
        "example_en": "He gave up smoking last year.",
        "example_cn": "他去年戒烟了。",
        "cefr_band": "B1",
    }
    data.update(overrides)
    return json.dumps(data, ensure_ascii=False)


def test_lookup_hits_phrase_cache_without_ai(db: Database) -> None:
    stored = db.words.upsert(make_phrase())
    fake = FakeCompleter()
    service = PhraseService(fake, db.words)

    result = service.lookup("Give Up", "He gave up smoking.")

    assert result.cached is True
    assert result.word.id == stored.id
    assert fake.calls == 0


def test_lookup_new_phrase_calls_ai_and_stores_without_word_forms(db: Database) -> None:
    article = db.articles.insert(
        Article(
            article_date="2026-12-14",
            title="Small Habits",
            content="He gave up smoking.",
            level="B1",
            created_at=now_iso(),
        )
    )
    assert article.id is not None
    fake = FakeCompleter(payload())
    service = PhraseService(fake, db.words)

    result = service.lookup("give up", "He gave up smoking.", article.id, "B1")

    assert fake.calls == 1
    assert fake.tasks == ["短语查询"]
    assert result.cached is False
    word = result.word
    assert word.kind == "phrase"
    assert word.lemma == "give up"
    assert word.display_form == "give up"
    assert word.definition_version == PHRASE_DEFINITION_VERSION
    assert word.extra is not None
    assert word.extra["type"] == "phrasal_verb"
    assert word.extra["structure"].startswith("give + up")
    assert word.extra["confusables"] == ["give in 屈服", "give away 赠送 / 泄露"]
    assert word.context_sentence == "He gave up smoking."
    assert word.article_id == article.id

    stored = db.words.get_by_lemma("give up")
    assert stored is not None and stored.id == word.id
    # 短语不是单词词形，不能写入 word_forms。
    row = db.query_one("SELECT COUNT(*) AS n FROM word_forms")
    assert row is not None and int(row["n"]) == 0


def test_lookup_auto_refreshes_stale_cache_only_when_not_in_vocabulary(db: Database) -> None:
    db.words.upsert(make_phrase(definition_version=0, in_vocabulary=False))
    fake = FakeCompleter(payload(meaning_cn="1. 放弃（新本句义）"))
    service = PhraseService(fake, db.words)

    result = service.lookup("give up", "He gave up smoking.")

    assert fake.calls == 1
    assert result.cached is False
    assert result.word.meaning_cn.startswith("1. 放弃（新本句义）")
    assert result.word.definition_version == PHRASE_DEFINITION_VERSION


def test_lookup_keeps_stale_cache_in_vocabulary_and_flags_it(db: Database) -> None:
    db.words.upsert(make_phrase(definition_version=0, in_vocabulary=True))
    fake = FakeCompleter()  # 不应该被调用
    service = PhraseService(fake, db.words)

    result = service.lookup("give up", "He gave up smoking.")

    assert fake.calls == 0
    assert result.cached is True
    assert result.definition_stale is True


def test_lookup_falls_back_to_stale_cache_when_ai_fails(db: Database) -> None:
    db.words.upsert(make_phrase(definition_version=0, in_vocabulary=False))
    fake = FakeCompleter(AIError("网络错误", "请检查网络"))
    service = PhraseService(fake, db.words)

    result = service.lookup("give up", "He gave up smoking.")

    assert result.cached is True
    assert result.definition_stale is True
    assert result.word.meaning_cn.startswith("1. 放弃（本句义）")


def test_lookup_marks_context_mismatch(db: Database) -> None:
    db.words.upsert(make_phrase(context_sentence="She gave up the plan."))
    service = PhraseService(FakeCompleter(), db.words)

    result = service.lookup("give up", "He gave up smoking.")

    assert result.cached is True
    assert result.context_mismatch is True


def test_refresh_bypasses_cache(db: Database) -> None:
    db.words.upsert(make_phrase(meaning_cn="1. 旧释义"))
    fake = FakeCompleter(payload(meaning_cn="1. 本句新释义"))
    service = PhraseService(fake, db.words)

    result = service.lookup("give up", "He gave up smoking.", refresh=True)

    assert fake.calls == 1
    assert result.cached is False
    assert result.word.meaning_cn.startswith("1. 本句新释义")


def test_lookup_requires_meaning(db: Database) -> None:
    service = PhraseService(FakeCompleter(payload(meaning_cn="")), db.words)

    with pytest.raises(AIError) as excinfo:
        service.lookup("give up", "He gave up smoking.")

    assert "缺少释义" in excinfo.value.message


def test_lookup_normalizes_invalid_type(db: Database) -> None:
    service = PhraseService(FakeCompleter(payload(type="unknown_type")), db.words)

    result = service.lookup("give up", "He gave up smoking.")

    assert result.word.extra is not None
    assert result.word.extra["type"] == "collocation"


def test_lookup_rejects_single_word_without_ai(db: Database) -> None:
    fake = FakeCompleter()
    service = PhraseService(fake, db.words)

    with pytest.raises(AIError):
        service.lookup("resilient")

    assert fake.calls == 0


def test_lookup_injects_learner_memory(db: Database) -> None:
    memory = LearnerMemory(level="B1", error_types=("vocabulary",))
    fake = FakeCompleter(payload())
    service = PhraseService(fake, db.words, memory_provider=lambda: memory)

    service.lookup("give up", "He gave up smoking.")

    prompt = fake.messages[0][-1]["content"]
    assert "【学习者记忆】" in prompt
    assert "近 7 天主要错因：语境词义" in prompt
