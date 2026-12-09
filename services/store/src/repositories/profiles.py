from psycopg.types.json import Jsonb

from ..errors import NotFound

FIELDS = ("skills", "hours_per_week", "weeks_available", "team_size", "compute", "goal", "interests")


class ProfileRepository:
    def __init__(self, pool):
        self.pool = pool

    def get(self, user_id: str) -> dict:
        with self.pool.connection() as c:
            row = c.execute("SELECT * FROM profiles WHERE user_id=%s", (user_id,)).fetchone()
        if not row:
            raise NotFound("profile not found")
        return row

    def upsert(self, user_id: str, data: dict, bump: bool) -> dict:
        with self.pool.connection() as c:
            if not c.execute("SELECT 1 FROM users WHERE id=%s", (user_id,)).fetchone():
                raise NotFound("user not found")
            return c.execute(
                """INSERT INTO profiles(user_id, skills, hours_per_week, weeks_available, team_size, compute, goal, interests)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT (user_id) DO UPDATE SET
                     skills=EXCLUDED.skills, hours_per_week=EXCLUDED.hours_per_week,
                     weeks_available=EXCLUDED.weeks_available, team_size=EXCLUDED.team_size,
                     compute=EXCLUDED.compute, goal=EXCLUDED.goal, interests=EXCLUDED.interests,
                     version = profiles.version + (CASE WHEN %s THEN 1 ELSE 0 END),
                     updated_at = now()
                   RETURNING *""",
                (user_id, Jsonb(data["skills"]), data["hours_per_week"], data["weeks_available"],
                 data["team_size"], data["compute"], data["goal"], Jsonb(data["interests"]), bump),
            ).fetchone()
