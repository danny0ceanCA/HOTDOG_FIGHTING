"""Persistent comments for California Regional cards and their published coverage."""

from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import sqlite3
from threading import Lock
from time import time

import psycopg


COMMENTS_PER_WINDOW = 3
WINDOW_SECONDS = 10 * 60


@dataclass(frozen=True)
class Comment:
    id: int
    event_slug: str
    display_name: str
    body: str
    created_at: datetime
    thread_key: str
    thread_title: str


class DiscussionStore:
    def __init__(self, db_file, database_url=''):
        self.db_file = db_file
        self.database_url = database_url
        self._schema_ready = False
        self._schema_lock = Lock()

    @contextmanager
    def _connect(self):
        if self.database_url:
            with psycopg.connect(self.database_url, connect_timeout=8) as conn:
                yield conn
        else:
            with closing(sqlite3.connect(self.db_file, timeout=8)) as conn, conn:
                yield conn

    def _sql(self, statement):
        return statement.replace('?', '%s') if self.database_url else statement

    def _ensure_schema(self):
        if self._schema_ready:
            return
        with self._schema_lock:
            if self._schema_ready:
                return
            with self._connect() as conn:
                if self.database_url:
                    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended('hotdog-discussion-schema', 0))")
                    id_type = 'BIGSERIAL'
                else:
                    conn.execute('BEGIN IMMEDIATE')
                    id_type = 'INTEGER'
                conn.execute(f'''CREATE TABLE IF NOT EXISTS regional_comments (
                    id {id_type} PRIMARY KEY,
                    event_slug TEXT NOT NULL,
                    thread_key TEXT NOT NULL DEFAULT '',
                    thread_title TEXT NOT NULL DEFAULT '',
                    display_name TEXT NOT NULL,
                    body TEXT NOT NULL,
                    created_at BIGINT NOT NULL,
                    author_key TEXT NOT NULL,
                    submission_key TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'approved'
                        CHECK (status IN ('pending', 'approved', 'dismissed')),
                    UNIQUE (author_key, submission_key)
                )''')
                # Old comments belong to the event. Preserve their moderation status.
                columns = {column[0] for column in conn.execute('SELECT * FROM regional_comments LIMIT 0').description}
                for name in ('thread_key', 'thread_title'):
                    if name not in columns:
                        conn.execute(f"ALTER TABLE regional_comments ADD COLUMN {name} TEXT NOT NULL DEFAULT ''")
                conn.execute('''CREATE INDEX IF NOT EXISTS regional_comment_thread
                    ON regional_comments (event_slug, thread_key, status, created_at, id)''')
                conn.execute('DROP INDEX IF EXISTS regional_comment_board')
                conn.execute('''CREATE INDEX IF NOT EXISTS regional_comment_queue
                    ON regional_comments (status, created_at, id)''')
                conn.execute('''CREATE INDEX IF NOT EXISTS regional_comment_rate
                    ON regional_comments (author_key, created_at)''')
            self._schema_ready = True

    def submit(self, slug, display_name, body, author_key, submission_key, *, thread_key='', thread_title=''):
        """Publish once per form, with one poster quota across cards and stories."""
        self._ensure_schema()
        with self._connect() as conn:
            # Serialize the quota check with insertion, including across web workers.
            if self.database_url:
                conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))',
                             ('hotdog-discussion-author:' + author_key,))
            else:
                conn.execute('BEGIN IMMEDIATE')
            duplicate = conn.execute(self._sql('''SELECT 1 FROM regional_comments
                WHERE author_key = ? AND submission_key = ?'''), (author_key, submission_key)).fetchone()
            if duplicate:
                return 'duplicate'
            now = int(time())
            recent = conn.execute(self._sql('''SELECT COUNT(*) FROM regional_comments
                WHERE author_key = ? AND created_at > ?'''), (author_key, now - WINDOW_SECONDS)).fetchone()[0]
            if recent >= COMMENTS_PER_WINDOW:
                return 'rate_limited'
            conn.execute(self._sql('''INSERT INTO regional_comments
                (event_slug, thread_key, thread_title, display_name, body, created_at, author_key, submission_key, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'approved')'''),
                (slug, thread_key, thread_title, display_name, body, now, author_key, submission_key))
            return 'submitted'

    def _comments(self, clause, params):
        self._ensure_schema()
        with self._connect() as conn:
            rows = conn.execute(self._sql('''SELECT id, event_slug, display_name, body, created_at, thread_key, thread_title
                FROM regional_comments ''' + clause), params).fetchall()
        return [Comment(row_id, slug, name, body, datetime.fromtimestamp(created_at, timezone.utc), key, title)
                for row_id, slug, name, body, created_at, key, title in rows]

    def approved(self, slug, limit=50, offset=0, *, thread_key=''):
        return self._comments("""WHERE event_slug = ? AND thread_key = ? AND status = 'approved'
            ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?""", (slug, thread_key, limit, offset))

    def recent(self, limit=50, offset=0):
        return self._comments("""WHERE status = 'approved'
            ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?""", (limit, offset))

    def remove(self, comment_id):
        self._ensure_schema()
        with self._connect() as conn:
            result = conn.execute(self._sql("""UPDATE regional_comments SET status = 'dismissed'
                WHERE id = ? AND status = 'approved'"""), (comment_id,))
            return result.rowcount == 1

    def pending(self, limit=50, offset=0):
        return self._comments("""WHERE status = 'pending'
            ORDER BY created_at, id LIMIT ? OFFSET ?""", (limit, offset))

    def moderate(self, comment_id, action):
        status = {'approve': 'approved', 'dismiss': 'dismissed'}[action]
        self._ensure_schema()
        with self._connect() as conn:
            result = conn.execute(self._sql("""UPDATE regional_comments SET status = ?
                WHERE id = ? AND status = 'pending'"""), (status, comment_id))
            return result.rowcount == 1
