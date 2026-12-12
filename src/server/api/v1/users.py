from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.server.api.deps import require_role
from src.server.core.database import get_db
from src.server.models.user import RoleEnum, User
from src.server.schemas.user import UserResponse, UserRoleUpdateRequest

router = APIRouter(prefix="/api/v1/users", tags=["Управление пользователями и ролями"])


@router.get("", response_model=list[UserResponse])
@router.get("/", response_model=list[UserResponse], include_in_schema=False)
async def list_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(RoleEnum.FULL_ADMIN)),
) -> list[User]:
    """Возвращает список всех пользователей системы (только для full_admin)."""
    stmt = select(User).order_by(User.id.asc()).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.patch("/{user_id}/role", response_model=UserResponse)
async def update_user_role(
    user_id: int,
    payload: UserRoleUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(RoleEnum.FULL_ADMIN)),
) -> User:
    """Изменяет роль указанного пользователя (только для full_admin)."""
    result = await db.execute(select(User).where(User.id == user_id))
    target_user = result.scalar_one_or_none()
    if target_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Пользователь с id={user_id} не найден",
        )

    if target_user.id == current_user.id and payload.role != RoleEnum.FULL_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Нельзя понизить собственную роль full_admin",
        )

    target_user.role = payload.role
    await db.commit()
    await db.refresh(target_user)
    return target_user
