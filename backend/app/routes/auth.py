from collections import defaultdict
import logging
import os
import time

from fastapi import APIRouter, HTTPException, Request, status, Depends
from fastapi.security import OAuth2PasswordRequestForm

from app.schemas.user import Token, UserCreate, UserOut
from app.services.auth_service import authenticate_user, create_user, get_user_by_id
from app.auth.security import create_access_token
from app.auth.dependencies import require_roles, get_current_user, normalize_role
from app.exceptions import ConflictError, ForbiddenError

logger = logging.getLogger(__name__)
router = APIRouter()

GUEST_RATE_LIMIT = 30
GUEST_RATE_WINDOW_SEC = 60
_guest_hits: dict[str, list[float]] = defaultdict(list)


def _check_guest_rate_limit(client_ip: str) -> None:
    now = time.monotonic()
    cutoff = now - GUEST_RATE_WINDOW_SEC
    recent = [t for t in _guest_hits[client_ip] if t > cutoff]
    if len(recent) >= GUEST_RATE_LIMIT:
        _guest_hits[client_ip] = recent
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many guest requests. Please try again in a minute.",
        )
    recent.append(now)
    _guest_hits[client_ip] = recent


@router.post("/auth/login", response_model=Token)
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    user = await authenticate_user(form_data.username, form_data.password)
    if not user:
        logger.warning("Failed login attempt for username '%s'", form_data.username)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = create_access_token({
        "sub": user["user_id"],
        "role": user["role"],
        "department": user.get("department"),
    })
    logger.info("User '%s' logged in (role=%s)", user["user_id"], user["role"])
    return Token(access_token=token, role=user["role"], user_id=user["user_id"])


def _is_guest_access_enabled() -> bool:
    return os.getenv("GUEST_ACCESS_ENABLED", "false").strip().lower() in ("1", "true", "yes", "on")


@router.post("/auth/guest", response_model=Token)
async def guest_login(request: Request):
    if not _is_guest_access_enabled():
        raise ForbiddenError("Guest access is disabled")
    client_ip = request.client.host if request.client else "unknown"
    _check_guest_rate_limit(client_ip)
    token = create_access_token({
        "sub": "guest",
        "role": "Viewer",
        "department": None,
    })
    logger.info("Guest viewer token issued (ip=%s)", client_ip)
    return Token(access_token=token, role="Viewer", user_id="guest")


@router.post("/auth/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(payload: UserCreate, current_user: dict = Depends(require_roles("Admin"))):
    user = await create_user(
        username=payload.username,
        password=payload.password,
        role=payload.role,
        full_name=payload.full_name,
        department=payload.department,
    )
    if user is None:
        raise ConflictError("Username already exists")
    logger.info("Admin '%s' registered user '%s' (role=%s)",
                current_user.get("user_id"), payload.username, payload.role)
    return UserOut(**user)


@router.get("/auth/me", response_model=UserOut)
async def me(current_user: dict = Depends(get_current_user)):
    """Who am I? The frontend uses this to decide what each role sees."""
    if current_user.get("user_id") == "guest" and normalize_role(current_user.get("role")) == "viewer":
        return UserOut(user_id="guest", username="guest_viewer", full_name="Guest viewer", role="Viewer", department=None)
    user = await get_user_by_id(current_user["user_id"])
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return UserOut(**user)
