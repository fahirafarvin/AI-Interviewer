import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.user import User
from app.schemas.auth_schema import LoginRequest, SignupRequest
from app.services.auth_service import (
    clear_session,
    create_session,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/signup", status_code=201)
def signup(
    payload: SignupRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    if db.query(User).filter_by(email=payload.email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    user = User(
        id=secrets.token_urlsafe(18),
        name=payload.name,
        email=payload.email,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    create_session(db, response, request, user=user)
    return {"ok": True, "name": user.name}


@router.post("/login")
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    user = db.query(User).filter_by(email=payload.email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    create_session(db, response, request, user=user)
    return {"ok": True, "name": user.name}


@router.post("/demo")
def try_demo(request: Request, response: Response, db: Session = Depends(get_db)):
    create_session(db, response, request, is_demo=True)
    return {"ok": True, "demo": True}


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    clear_session(request, response, db)
    return {"ok": True}
