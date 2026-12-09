from fastapi import APIRouter, Depends

from ..schemas import IdeaIn, TurnIn, VerdictIn, VersionIn
from .deps import services

router = APIRouter()


@router.post("/users/{user_id}/ideas", status_code=201)
def create_idea(user_id: str, body: IdeaIn, s=Depends(services)):
    return s.ideas.create(user_id, body.title, body.text, body.source)


@router.get("/users/{user_id}/ideas")
def list_ideas(user_id: str, s=Depends(services)):
    return s.ideas.ideas.list_for_user(user_id)


@router.get("/compare")
def compare(a: str, b: str, s=Depends(services)):
    return s.ideas.compare(a, b)


@router.get("/ideas/{idea_id}")
def get_idea(idea_id: str, s=Depends(services)):
    return s.ideas.ideas.get(idea_id)


@router.post("/ideas/{idea_id}/versions", status_code=201)
def add_version(idea_id: str, body: VersionIn, s=Depends(services)):
    return s.ideas.add_version(idea_id, body.text)


@router.get("/ideas/{idea_id}/versions")
def list_versions(idea_id: str, s=Depends(services)):
    return s.ideas.ideas.list_versions(idea_id)


@router.post("/ideas/{idea_id}/versions/{version}/verdict", status_code=201)
def save_verdict(idea_id: str, version: int, body: VerdictIn, s=Depends(services)):
    return s.ideas.record_verdict(idea_id, version, body.payload, body.run_id, body.profile_version, body.rubric_version)


@router.get("/ideas/{idea_id}/versions/{version}/verdict")
def get_verdict(idea_id: str, version: int, s=Depends(services)):
    return s.ideas.get_verdict(idea_id, version)


@router.post("/ideas/{idea_id}/conversation/turns", status_code=201)
def add_turn(idea_id: str, body: TurnIn, s=Depends(services)):
    return s.runs.runs.append_turn(idea_id, body.role, body.content)


@router.get("/ideas/{idea_id}/conversation")
def get_conversation(idea_id: str, s=Depends(services)):
    return s.runs.runs.get_conversation(idea_id)
