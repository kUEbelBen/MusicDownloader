"""Anmelden und Abmelden mit dem Navidrome-Konto."""
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .. import auth, navidrome
from ..schema import Ok, UserInfo

router = APIRouter(prefix="/api/auth", tags=["auth"])


def require_admin(request: Request) -> None:
    """Abhängigkeit für Adressen, die nur Admins benutzen dürfen."""
    if not request.state.user["is_admin"]:
        raise HTTPException(403, "Nur für Admins")


class LoginRequest(BaseModel):
    user: str = Field(min_length=1)
    token: str = Field(pattern=r"^[0-9a-f]{32}$")  # md5(Passwort + Salt), im Browser berechnet
    salt: str = Field(pattern=r"^[0-9a-zA-Z]{6,64}$")


@router.post("/login", response_model=UserInfo)
def login(body: LoginRequest, request: Request, response: Response):
    try:
        sid, user = auth.login(body.user.strip(), body.token, body.salt)
    except navidrome.NavidromeUnavailable as e:
        raise HTTPException(502, str(e)) from e
    except navidrome.NavidromeError as e:
        raise HTTPException(401, str(e)) from e
    response.set_cookie(
        auth.COOKIE, sid, max_age=auth.SESSION_DAYS * 86400,
        httponly=True,  # JavaScript kommt nicht an das Cookie heran
        samesite="lax",  # andere Webseiten können es nicht mitschicken lassen
        secure=request.url.scheme == "https",  # im Heimnetz läuft alles über http
    )
    return user


@router.post("/logout")
def logout(request: Request, response: Response) -> Ok:
    auth.logout(request.cookies.get(auth.COOKIE))
    response.delete_cookie(auth.COOKIE)
    return Ok()


@router.get("/me", response_model=UserInfo)
def me(request: Request):
    user = auth.current(request.cookies.get(auth.COOKIE))
    if not user:
        raise HTTPException(401, "Nicht angemeldet")
    return user
