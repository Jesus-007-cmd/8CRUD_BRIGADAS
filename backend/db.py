"""Durable versioned storage (SQLite locally, PostgreSQL for hosting)."""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import sqlite3


class DB:
    def __init__(self, url=None, sqlite_file="recorridos.sqlite3"):
        self.url = url
        self.sqlite_file = sqlite_file
        self.pg = bool(url)
        if self.pg and not url.startswith(("postgresql://", "postgres://")):
            raise ValueError("DATABASE_URL debe ser una URL PostgreSQL.")
        with self.connection() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS syh_periods (
                site TEXT NOT NULL, period TEXT NOT NULL, revision INTEGER NOT NULL,
                items TEXT NOT NULL, PRIMARY KEY (site, period)
            )""")
            c.execute("""CREATE TABLE IF NOT EXISTS syh_audit (
                site TEXT NOT NULL, period TEXT NOT NULL, revision INTEGER NOT NULL,
                actor TEXT NOT NULL, written_at TEXT NOT NULL,
                PRIMARY KEY (site,period,revision)
            )""")

    @contextmanager
    def connection(self):
        if self.pg:
            import psycopg
            c = psycopg.connect(self.url, connect_timeout=5)
        else:
            c = sqlite3.connect(self.sqlite_file, timeout=5)
        try:
            yield c
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:
            c.close()

    def q(self, c, sql, args=()):
        return c.execute(sql.replace("?", "%s") if self.pg else sql, args)

    def ping(self):
        with self.connection() as c:
            return c.execute("SELECT 1").fetchone() == (1,)

    def get(self, site, period):
        with self.connection() as c:
            row = self.q(c,"SELECT revision,items FROM syh_periods WHERE site=? AND period=?",(site,period)).fetchone()
        return {"revision": row[0], "items": json.loads(row[1])} if row else {"revision":0,"items":[]}

    def save(self, site, period, revision, items, actor):
        payload = json.dumps(items, ensure_ascii=False, separators=(",", ":"))
        now = datetime.now(timezone.utc).isoformat()
        new_revision = revision+1
        with self.connection() as c:
            if revision==0:
                result = self.q(c,"INSERT INTO syh_periods(site,period,revision,items) VALUES(?,?,?,?) ON CONFLICT(site,period) DO NOTHING",(site,period,new_revision,payload))
            else:
                result = self.q(c,"UPDATE syh_periods SET revision=?,items=? WHERE site=? AND period=? AND revision=?",(new_revision,payload,site,period,revision))
            if result.rowcount!=1:
                return None
            self.q(c,"INSERT INTO syh_audit(site,period,revision,actor,written_at) VALUES(?,?,?,?,?)",(site,period,new_revision,actor,now))
        return {"revision":new_revision,"items":items}
