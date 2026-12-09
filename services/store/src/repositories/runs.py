from typing import List, Optional

from psycopg.types.json import Jsonb

from ..errors import NotFound
from ..ids import new_id


class RunRepository:
    def __init__(self, pool):
        self.pool = pool

    def create(self, user_id: str, kind: str, idea_id: Optional[str]) -> dict:
        rid = new_id("run")
        with self.pool.connection() as c:
            if not c.execute("SELECT 1 FROM users WHERE id=%s", (user_id,)).fetchone():
                raise NotFound("user not found")
            return c.execute("INSERT INTO runs(id,user_id,kind,idea_id) VALUES (%s,%s,%s,%s) RETURNING *",
                             (rid, user_id, kind, idea_id)).fetchone()

    def get(self, run_id: str) -> dict:
        with self.pool.connection() as c:
            row = c.execute("SELECT * FROM runs WHERE id=%s", (run_id,)).fetchone()
        if not row:
            raise NotFound("run not found")
        return row

    def set_status(self, run_id: str, status: str) -> dict:
        done = status in ("done", "failed", "stopped")
        with self.pool.connection() as c:
            row = c.execute("UPDATE runs SET status=%s, finished_at = CASE WHEN %s THEN now() ELSE NULL END "
                            "WHERE id=%s RETURNING *", (status, done, run_id)).fetchone()
        if not row:
            raise NotFound("run not found")
        return row

    # approvals (U4: the system states the cost and waits)
    def create_approval(self, run_id: str, action: str, cost_usd: float) -> dict:
        self.get(run_id)
        with self.pool.connection() as c, c.transaction():
            c.execute("UPDATE runs SET status='waiting_approval' WHERE id=%s", (run_id,))
            return c.execute("INSERT INTO approvals(run_id,action,cost_usd) VALUES (%s,%s,%s) RETURNING *",
                             (run_id, action, cost_usd)).fetchone()

    def decide_approval(self, approval_id: int, decision: str) -> dict:
        with self.pool.connection() as c, c.transaction():
            row = c.execute("UPDATE approvals SET decision=%s, decided_at=now() WHERE id=%s AND decision='pending' "
                            "RETURNING *", (decision, approval_id)).fetchone()
            if not row:
                exists = c.execute("SELECT 1 FROM approvals WHERE id=%s", (approval_id,)).fetchone()
                raise NotFound("approval not found") if not exists else ValueError("approval already decided")
            c.execute("UPDATE runs SET status=%s WHERE id=%s",
                      ("running" if decision == "approved" else "stopped", row["run_id"]))
        return row

    def list_approvals(self, run_id: str) -> List[dict]:
        with self.pool.connection() as c:
            return c.execute("SELECT * FROM approvals WHERE run_id=%s ORDER BY id", (run_id,)).fetchall()

    # trace index (full traces live in M13; this row is the pointer + totals)
    def upsert_trace_index(self, run_id: str, cost_usd: float, latency_ms: int, status: str) -> dict:
        self.get(run_id)
        with self.pool.connection() as c:
            return c.execute("""INSERT INTO traces_index(run_id,cost_usd,latency_ms,status) VALUES (%s,%s,%s,%s)
                                ON CONFLICT (run_id) DO UPDATE SET cost_usd=EXCLUDED.cost_usd,
                                  latency_ms=EXCLUDED.latency_ms, status=EXCLUDED.status, updated_at=now()
                                RETURNING *""", (run_id, cost_usd, latency_ms, status)).fetchone()

    def get_trace_index(self, run_id: str) -> dict:
        with self.pool.connection() as c:
            row = c.execute("SELECT * FROM traces_index WHERE run_id=%s", (run_id,)).fetchone()
        if not row:
            raise NotFound("trace index not found")
        return row

    # conversations (clarifying questions and answers, U5)
    def append_turn(self, idea_id: str, role: str, content: str) -> dict:
        turn = {"role": role, "content": content}
        with self.pool.connection() as c:
            if not c.execute("SELECT 1 FROM ideas WHERE id=%s", (idea_id,)).fetchone():
                raise NotFound("idea not found")
            return c.execute("""INSERT INTO conversations(idea_id,turns) VALUES (%s,%s)
                                ON CONFLICT (idea_id) DO UPDATE SET turns = conversations.turns || %s::jsonb,
                                  updated_at=now() RETURNING *""",
                             (idea_id, Jsonb([turn]), Jsonb([turn]))).fetchone()

    def get_conversation(self, idea_id: str) -> dict:
        with self.pool.connection() as c:
            row = c.execute("SELECT * FROM conversations WHERE idea_id=%s", (idea_id,)).fetchone()
        return row or {"idea_id": idea_id, "turns": []}
