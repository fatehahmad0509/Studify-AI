from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from ..auth import create_access_token, hash_password, verify_password
from ..database import get_db
from ..dependencies import get_current_user
from ..models import User
from ..config import get_settings
from ..rate_limit import client_ip, login_ip_limiter, login_limiter, register_limiter
from ..schemas import TokenResponse, UserLogin, UserRegister

router = APIRouter()


@router.post("/register", response_model=TokenResponse)
async def register(user_in: UserRegister, request: Request, db: AsyncSession = Depends(get_db)):
    ip = client_ip(request, get_settings().trusted_proxy_hops)
    if register_limiter.is_blocked(ip):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many registration attempts from this connection. Please try again later.",
        )
    register_limiter.record_failure(ip)

    email = user_in.email.lower()
    result = await db.execute(select(User).where(func.lower(User.email) == email))
    if result.scalars().first():
        raise HTTPException(status_code=400, detail="This email address is already in use.")

    new_user = User(
        email=email,
        password_hash=hash_password(user_in.password),
        display_name=user_in.display_name,
    )
    db.add(new_user)
    try:
        await db.commit()
    except IntegrityError:  # concurrent registration race
        await db.rollback()
        raise HTTPException(status_code=400, detail="This email address is already in use.")
    await db.refresh(new_user)

    access_token = create_access_token(data={"sub": str(new_user.id), "tv": new_user.token_version or 0})
    return {"access_token": access_token, "token_type": "bearer", "user": new_user}


@router.post("/login", response_model=TokenResponse)
async def login(user_in: UserLogin, request: Request, db: AsyncSession = Depends(get_db)):
    email = user_in.email.lower()
    ip = client_ip(request, get_settings().trusted_proxy_hops)
    if login_limiter.is_blocked(email) or login_ip_limiter.is_blocked(ip):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Please try again in 15 minutes.",
        )

    result = await db.execute(select(User).where(func.lower(User.email) == email))
    user = result.scalars().first()

    if not verify_password(user_in.password, user.password_hash if user else None):
        login_limiter.record_failure(email)
        login_ip_limiter.record_failure(ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    login_limiter.reset(email)
    access_token = create_access_token(data={"sub": str(user.id), "tv": user.token_version or 0})
    return {"access_token": access_token, "token_type": "bearer", "user": user}


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Invalidates all of the user's existing tokens."""
    await db.execute(
        update(User).where(User.id == current_user.id).values(token_version=func.coalesce(User.token_version, 0) + 1)
    )
