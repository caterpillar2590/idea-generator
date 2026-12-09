"""M5 Tool Layer: POST /fetch, /health, /ready, /metrics."""
import json
import os
from typing import Any, Dict, Literal, Optional

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field, model_validator

from .cache import RedisCache
from .errors import ToolError
from .fetcher import Fetcher


def load_config(path: Optional[str] = None) -> Dict[str, Any]:
    config_path = path if path is not None else os.getenv("TOOLS_CONFIG") or "config/tools.json"
    with open(config_path) as f:
        return json.load(f)


class FetchIn(BaseModel):
    connector: Optional[Literal["hackernews", "github", "reddit"]] = None
    params: Dict[str, Any] = Field(default_factory=dict)
    url: Optional[str] = Field(default=None, max_length=2048)
    run_id: Optional[str] = Field(default=None, max_length=64)
    bypass_cache: bool = False

    @model_validator(mode="after")
    def one_target(self):
        if (self.connector is None) == (self.url is None):
            raise ValueError("send exactly one of connector or url")
        return self


def build_fetcher() -> Fetcher:
    cfg = load_config()
    ua = os.environ.get("USER_AGENT", "IdeaGeneratorBot/0.1 (student project; set USER_AGENT with a contact)")
    cache = None
    if os.environ.get("REDIS_URL"):
        import redis
        cache = RedisCache(redis.Redis.from_url(os.environ["REDIS_URL"]))
    return Fetcher(cfg, ua, cache=cache)


def create_app(fetcher: Optional[Fetcher] = None) -> FastAPI:
    app = FastAPI(title="tools (M5)")
    app.state.fetcher = fetcher or build_fetcher()

    @app.exception_handler(ToolError)
    def tool_error(request: Request, e: ToolError):
        headers = {"Retry-After": str(e.extra["retry_after"])} if "retry_after" in e.extra else None
        return JSONResponse(e.body(), status_code=e.status, headers=headers)

    @app.get("/health")
    def health():
        return {"status": "alive"}

    @app.get("/ready")
    def ready():
        return {"status": "ready", "domains": sorted(app.state.fetcher.allow.domains)}

    @app.post("/fetch")
    def fetch(body: FetchIn):
        return app.state.fetcher.fetch(body.connector, body.params, body.url, body.run_id, body.bypass_cache)

    @app.get("/metrics", response_class=PlainTextResponse)
    def metrics():
        return app.state.fetcher.metrics.render()

    return app


def app_factory() -> FastAPI:
    return create_app()
