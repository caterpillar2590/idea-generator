from typing import List, Optional

from psycopg.types.json import Jsonb

from ..errors import NotFound
from ..ids import new_id

VERDICT_COLS = "id, idea_id, version, run_id, verdict, stability, score, confidence, rubric_version, profile_version, payload, created_at"


class IdeaRepository:
    def __init__(self, pool):
        self.pool = pool

    def create(self, user_id: str, title: str, source: str, text: str) -> dict:
        iid = new_id("idea")
        with self.pool.connection() as c:
            if not c.execute("SELECT 1 FROM users WHERE id=%s", (user_id,)).fetchone():
                raise NotFound("user not found")
            with c.transaction():
                idea = c.execute("INSERT INTO ideas(id,user_id,title,source) VALUES (%s,%s,%s,%s) RETURNING *",
                                 (iid, user_id, title, source)).fetchone()
                c.execute("INSERT INTO idea_versions(idea_id,version,text) VALUES (%s,1,%s)", (iid, text))
        return {**idea, "latest_version": 1}

    def get(self, idea_id: str) -> dict:
        with self.pool.connection() as c:
            row = c.execute("""SELECT i.*, (SELECT max(version) FROM idea_versions v WHERE v.idea_id=i.id) AS latest_version
                               FROM ideas i WHERE i.id=%s""", (idea_id,)).fetchone()
        if not row:
            raise NotFound("idea not found")
        return row

    def add_version(self, idea_id: str, text: str) -> dict:
        with self.pool.connection() as c, c.transaction():
            if not c.execute("SELECT 1 FROM ideas WHERE id=%s FOR UPDATE", (idea_id,)).fetchone():
                raise NotFound("idea not found")
            nxt = c.execute("SELECT coalesce(max(version),0)+1 AS n FROM idea_versions WHERE idea_id=%s", (idea_id,)).fetchone()["n"]
            return c.execute("INSERT INTO idea_versions(idea_id,version,text) VALUES (%s,%s,%s) RETURNING *",
                             (idea_id, nxt, text)).fetchone()

    def list_for_user(self, user_id: str) -> List[dict]:
        with self.pool.connection() as c:
            return c.execute("""
              SELECT i.id, i.title, i.source, i.created_at,
                     (SELECT max(version) FROM idea_versions v WHERE v.idea_id=i.id) AS latest_version,
                     lv.verdict AS latest_verdict, lv.score AS latest_score
              FROM ideas i
              LEFT JOIN LATERAL (SELECT verdict, score FROM verdicts d WHERE d.idea_id=i.id
                                 ORDER BY d.version DESC, d.created_at DESC LIMIT 1) lv ON true
              WHERE i.user_id=%s ORDER BY i.created_at DESC""", (user_id,)).fetchall()

    def list_versions(self, idea_id: str) -> List[dict]:
        self.get(idea_id)
        with self.pool.connection() as c:
            return c.execute("""
              SELECT v.version, v.text, v.created_at, lv.verdict, lv.score, lv.confidence, lv.stability
              FROM idea_versions v
              LEFT JOIN LATERAL (SELECT verdict, score, confidence, stability FROM verdicts d
                                 WHERE d.idea_id=v.idea_id AND d.version=v.version
                                 ORDER BY d.created_at DESC LIMIT 1) lv ON true
              WHERE v.idea_id=%s ORDER BY v.version""", (idea_id,)).fetchall()

    def get_version(self, idea_id: str, version: int) -> dict:
        with self.pool.connection() as c:
            row = c.execute("SELECT * FROM idea_versions WHERE idea_id=%s AND version=%s", (idea_id, version)).fetchone()
        if not row:
            raise NotFound("idea version not found")
        return row

    # ---- verdicts ----
    def save_verdict(self, idea_id: str, version: int, run_id: Optional[str], payload: dict,
                     profile_version: Optional[int], rubric_version: Optional[str]) -> dict:
        self.get_version(idea_id, version)
        with self.pool.connection() as c, c.transaction():
            v = c.execute(
                f"""INSERT INTO verdicts(idea_id,version,run_id,verdict,stability,score,confidence,
                                         rubric_version,profile_version,payload)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING {VERDICT_COLS}""",
                (idea_id, version, run_id, payload["verdict"], payload.get("stability"), payload.get("score"),
                 payload.get("confidence"), rubric_version, profile_version, Jsonb(payload))).fetchone()
            for s in payload.get("scores", []):
                c.execute("INSERT INTO dimension_scores(verdict_id,dimension,score,conf,evidence) VALUES (%s,%s,%s,%s,%s)",
                          (v["id"], s["dimension"], s["score"], s["confidence"], Jsonb(s.get("evidence_ids", []))))
        return v

    def latest_verdict(self, idea_id: str, version: Optional[int] = None) -> dict:
        q = f"SELECT {VERDICT_COLS} FROM verdicts WHERE idea_id=%s"
        args: list = [idea_id]
        if version is not None:
            q += " AND version=%s"
            args.append(version)
        q += " ORDER BY version DESC, created_at DESC LIMIT 1"
        with self.pool.connection() as c:
            row = c.execute(q, args).fetchone()
        if not row:
            raise NotFound("no verdict for this idea")
        return row

    def dimension_scores(self, verdict_id: int) -> List[dict]:
        with self.pool.connection() as c:
            return c.execute("SELECT dimension, score, conf, evidence FROM dimension_scores WHERE verdict_id=%s "
                             "ORDER BY dimension", (verdict_id,)).fetchall()
