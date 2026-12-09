from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


def make_pool(url: str, max_size: int = 10) -> ConnectionPool:
    return ConnectionPool(url, min_size=1, max_size=max_size, kwargs={"row_factory": dict_row}, open=True)


def ping(pool: ConnectionPool) -> bool:
    try:
        with pool.connection(timeout=2) as conn:
            conn.execute("SELECT 1")
        return True
    except Exception:
        return False
