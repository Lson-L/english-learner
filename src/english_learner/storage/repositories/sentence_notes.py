"""句子解析缓存仓库（`sentence_notes` 表）。

只写 SQL：按 (article_id, sentence_hash) 读取 / 写入，不做 prompt 与业务判断。
`article_id` 允许为空，所以不能用普通的 `=` 比较（NULL 不等于 NULL），
统一用 SQLite 的 `IS` 做空值安全的等值匹配。
"""

from __future__ import annotations

from ...models.entities import SentenceNote
from .base import _BaseRepo


class SentenceNoteRepo(_BaseRepo):
    """按文章 + 句子哈希缓存的句子解析。"""

    _INSERT_SQL = """
        INSERT INTO sentence_notes (
            article_id, sentence_hash, sentence, analysis_json, version, created_at
        ) VALUES (
            :article_id, :sentence_hash, :sentence, :analysis_json, :version, :created_at
        )
    """

    # created_at 只在首次插入时写入：重解析不应把“这条笔记何时建立”改成当前时间。
    _UPDATE_SQL = """
        UPDATE sentence_notes SET
            sentence      = :sentence,
            analysis_json = :analysis_json,
            version       = :version
        WHERE id = :id
    """

    def get(self, article_id: int | None, sentence_hash: str) -> SentenceNote | None:
        """按文章与句子哈希取一条；没有则返回 None。"""
        row = self._db.query_one(
            "SELECT * FROM sentence_notes WHERE article_id IS ? AND sentence_hash = ?",
            (article_id, sentence_hash),
        )
        return SentenceNote.from_row(row) if row is not None else None

    def upsert(self, note: SentenceNote) -> SentenceNote:
        """按 (article_id, sentence_hash) 插入或更新，返回落库后的记录。

        先查后写：`UNIQUE` 约束对 NULL 不生效，`ON CONFLICT` 无法覆盖
        `article_id` 为空的防御性数据，所以这里显式区分插入与更新。
        """
        params = note.to_params()
        with self._db.transaction() as conn:
            row = conn.execute(
                "SELECT id FROM sentence_notes WHERE article_id IS ? AND sentence_hash = ?",
                (note.article_id, note.sentence_hash),
            ).fetchone()
            if row is None:
                cursor = conn.execute(self._INSERT_SQL, params)
                note_id = int(cursor.lastrowid)
            else:
                note_id = int(row["id"])
                conn.execute(self._UPDATE_SQL, {**params, "id": note_id})
            stored = conn.execute(
                "SELECT * FROM sentence_notes WHERE id = ?", (note_id,)
            ).fetchone()
        assert stored is not None
        return SentenceNote.from_row(stored)

    def list_all(self) -> list[SentenceNote]:
        """全部句子解析（导出用）。"""
        rows = self._db.query_all("SELECT * FROM sentence_notes ORDER BY id")
        return [SentenceNote.from_row(row) for row in rows]
