"""M2 Profile, Session and Cache service. Layers: routes -> services -> repositories."""
import os
from types import SimpleNamespace

import psycopg.errors as pgerr
import redis as redis_lib
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse

from .cache import CacheStore
from .db import make_pool, ping
from .errors import Conflict, Invalid, NotFound
from .repositories.ideas import IdeaRepository
from .repositories.profiles import ProfileRepository
from .repositories.runs import RunRepository
from .repositories.users import UserRepository
from .routes import cache as cache_routes
from .routes import ideas as idea_routes
from .routes import runs as run_routes
from .routes import users as user_routes
from .services.ideas import IdeaService
from .services.profiles import ProfileService
from .services.runs import RunService
from .services.users import UserService


def build_services(pool, redis_client) -> SimpleNamespace:
    cache = CacheStore(redis_client, int(os.environ.get("CACHE_TTL_SECONDS", "3600")))
    users, profiles = UserRepository(pool), ProfileRepository(pool)
    ideas, runs = IdeaRepository(pool), RunRepository(pool)
    return SimpleNamespace(pool=pool, cache=cache, users=UserService(users),
                           profiles=ProfileService(profiles), ideas=IdeaService(ideas, profiles, cache),
                           runs=RunService(runs))


def create_app(pool=None, redis_client=None) -> FastAPI:
    app = FastAPI(title="store (M2)")
    pool = pool or make_pool(os.environ["DATABASE_URL"])
    redis_client = redis_client or redis_lib.Redis.from_url(os.environ["REDIS_URL"])
    app.state.svc = build_services(pool, redis_client)

    for exc, code in ((NotFound, 404), (Conflict, 409), (Invalid, 422)):
        app.add_exception_handler(exc, lambda r, e, code=code: JSONResponse({"detail": str(e)}, status_code=code))

    def integrity(request: Request, exc: Exception):
        """Safety net: a constraint the API did not pre-check still gives a clean 4xx, never a 500."""
        if isinstance(exc, pgerr.UniqueViolation):
            return JSONResponse({"detail": "already exists"}, status_code=409)
        if isinstance(exc, pgerr.ForeignKeyViolation):
            return JSONResponse({"detail": "referenced record not found"}, status_code=404)
        return JSONResponse({"detail": "value violates a database constraint"}, status_code=422)

    app.add_exception_handler(pgerr.IntegrityError, integrity)

    @app.get("/health")
    def health():
        return {"status": "alive"}

    @app.get("/ready")
    def ready():
        s = app.state.svc
        ok_db, ok_cache = ping(s.pool), s.cache.ping()
        body = {"status": "ready" if ok_db and ok_cache else "not_ready", "postgres": ok_db, "redis": ok_cache}
        return JSONResponse(body, status_code=200 if ok_db and ok_cache else 503)

    @app.get("/metrics", response_class=PlainTextResponse)
    def metrics():
        lines = []
        for ns, st in app.state.svc.cache.stats().items():
            lines += [f'cache_hits_total{{namespace="{ns}"}} {st["hits"]}',
                      f'cache_misses_total{{namespace="{ns}"}} {st["misses"]}',
                      f'cache_hit_rate{{namespace="{ns}"}} {st["hit_rate"]}']
        return "\n".join(lines) + "\n"

    for r in (user_routes.router, idea_routes.router, run_routes.router, cache_routes.router):
        app.include_router(r)
    return app


def app_factory() -> FastAPI:   # uvicorn --factory src.main:app_factory
    return create_app()
