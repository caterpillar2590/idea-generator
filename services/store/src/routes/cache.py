from fastapi import APIRouter, Depends, Response

from .. import cache as ck
from ..schemas import RetrievalCacheKey, RetrievalCachePut, VerdictCacheKey, VerdictCachePut
from .deps import services

router = APIRouter()


def _lookup(s, ns, key, response: Response):
    value = s.cache.get(ns, key)
    response.headers["X-Cache"] = "HIT" if value is not None else "MISS"   # hits are visible
    return {"hit": value is not None, "key": key, "value": value}


@router.post("/cache/verdict/get")
def verdict_get(body: VerdictCacheKey, response: Response, s=Depends(services)):
    return _lookup(s, "verdict", ck.verdict_key(**body.model_dump()), response)


@router.put("/cache/verdict")
def verdict_put(body: VerdictCachePut, s=Depends(services)):
    key = ck.verdict_key(body.idea_id, body.idea_version, body.profile_version, body.rubric_version, body.config_version)
    s.cache.set(key, body.value, body.ttl)
    return {"key": key}


@router.delete("/cache/verdict/{idea_id}")
def verdict_invalidate(idea_id: str, s=Depends(services)):
    return {"deleted": s.cache.invalidate_idea(idea_id)}


@router.post("/cache/retrieval/get")
def retrieval_get(body: RetrievalCacheKey, response: Response, s=Depends(services)):
    return _lookup(s, "retrieval", ck.retrieval_key(body.query, body.filters, body.kb_version), response)


@router.put("/cache/retrieval")
def retrieval_put(body: RetrievalCachePut, s=Depends(services)):
    key = ck.retrieval_key(body.query, body.filters, body.kb_version)
    s.cache.set(key, body.value, body.ttl)
    return {"key": key}


@router.get("/cache/stats")
def stats(s=Depends(services)):
    return s.cache.stats()
