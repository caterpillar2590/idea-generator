import psycopg.errors as pgerr

from ..errors import Conflict, NotFound
from ..ids import new_id


class UserRepository:
    def __init__(self, pool):
        self.pool = pool

    def create(self, email: str, password_hash: str) -> dict:
        uid = new_id("u")
        try:
            with self.pool.connection() as c:
                return c.execute("INSERT INTO users(id, email, hash) VALUES (%s,%s,%s) "
                                 "RETURNING id, email, created_at", (uid, email, password_hash)).fetchone()
        except pgerr.UniqueViolation:
            raise Conflict("email already registered")

    def get(self, user_id: str) -> dict:
        with self.pool.connection() as c:
            row = c.execute("SELECT id, email, created_at FROM users WHERE id=%s", (user_id,)).fetchone()
        if not row:
            raise NotFound("user not found")
        return row

    def get_by_email(self, email: str) -> dict:
        """Includes the hash: only the gateway (login) should call this."""
        with self.pool.connection() as c:
            row = c.execute("SELECT id, email, hash, created_at FROM users WHERE email=%s", (email,)).fetchone()
        if not row:
            raise NotFound("user not found")
        return row
