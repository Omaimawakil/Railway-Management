from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from app.auth.security import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def normalize_role(role: Optional[str]) -> str:
    return (role or "").strip().lower()


def has_role(user: dict, role: str) -> bool:
    return normalize_role(user.get("role")) == normalize_role(role)


async def get_current_user(token: str = Depends(oauth2_scheme)) -> dict:
    try:
        payload = decode_access_token(token)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user_id = payload.get("sub")
    role = payload.get("role")
    if user_id is None or role is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    return {"user_id": user_id, "role": role, "department": payload.get("department")}


def require_roles(*allowed_roles: str):
    """Dependency factory: require_roles('Admin', 'Planner')"""
    allowed = {normalize_role(role) for role in allowed_roles}

    async def checker(current_user: dict = Depends(get_current_user)) -> dict:
        if normalize_role(current_user.get("role")) not in allowed:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permission denied")
        return current_user

    return checker