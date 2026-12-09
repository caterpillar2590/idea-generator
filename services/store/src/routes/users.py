from fastapi import APIRouter, Depends

from ..schemas import ProfileIn, UserIn
from .deps import services

router = APIRouter()


@router.post("/users", status_code=201)
def create_user(body: UserIn, s=Depends(services)):
    return s.users.register(body.email, body.password_hash)


@router.get("/users/by-email")
def user_by_email(email: str, s=Depends(services)):
    return s.users.by_email(email)


@router.get("/users/{user_id}")
def get_user(user_id: str, s=Depends(services)):
    return s.users.get(user_id)


@router.get("/users/{user_id}/profile")
def get_profile(user_id: str, s=Depends(services)):
    return s.profiles.get(user_id)


@router.put("/users/{user_id}/profile")
def put_profile(user_id: str, body: ProfileIn, s=Depends(services)):
    return s.profiles.save(user_id, body.model_dump())
