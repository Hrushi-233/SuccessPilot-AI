import os
from datetime import timedelta
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from .config import now
from .db import Session, User

bearer = HTTPBearer(auto_error=False)


def secret():
    value = os.getenv("JWT_SECRET", "")
    if len(value) < 32:
        raise RuntimeError("Configure JWT_SECRET with at least 32 random characters")
    return value


def token(user):
    return jwt.encode(
        dict(
            sub=str(user.id),
            ver=user.session_version,
            exp=now() + timedelta(minutes=30),
        ),
        secret(),
        algorithm="HS256",
    )


def session():
    with Session.begin() as db:
        yield db


def authenticated(
    auth: HTTPAuthorizationCredentials = Depends(bearer), db=Depends(session)
):
    return authenticated_user(auth.credentials if auth else "", db)


def authenticated_user(value, db):
    try:
        claims = jwt.decode(value, secret(), algorithms=["HS256"])
        user = db.get(User, int(claims["sub"]))
        if user and user.session_version == claims["ver"]:
            return user
    except (jwt.InvalidTokenError, ValueError, KeyError):
        pass
    raise HTTPException(401, "Sign in to continue")


def manager(user=Depends(authenticated)):
    if user.role != "manager":
        raise HTTPException(403, "Manager access required")
    return user
