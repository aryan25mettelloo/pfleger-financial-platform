from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, select

from app.audit import record_audit
from app.dependencies import DbSession, current_user, require_roles
from app.models import User
from app.schemas import TokenRead, UserCreate, UserRead
from app.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/login", response_model=TokenRead)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession) -> TokenRead:
    username = form.username.strip().casefold()
    user = db.scalar(select(User).where(func.lower(User.username) == username))
    if user is None or not user.is_active or not verify_password(form.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    record_audit(
        db,
        actor_user_id=user.id,
        event_type="auth.login",
        entity_type="user",
        entity_id=str(user.id),
    )
    db.commit()
    return TokenRead(access_token=create_access_token(str(user.id)))


@router.get("/me", response_model=UserRead)
def get_me(user: Annotated[User, Depends(current_user)]) -> User:
    return user


@router.post("/users", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(
    body: UserCreate,
    db: DbSession,
    actor: Annotated[User, Depends(require_roles("administrator"))],
) -> User:
    username = body.username.strip()
    exists = db.scalar(select(User).where(func.lower(User.username) == username.casefold()))
    if exists:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already exists")
    user = User(username=username, password_hash=hash_password(body.password), role=body.role)
    db.add(user)
    db.flush()
    record_audit(
        db,
        actor_user_id=actor.id,
        event_type="user.created",
        entity_type="user",
        entity_id=str(user.id),
        details={"role": body.role},
    )
    db.commit()
    db.refresh(user)
    return user
