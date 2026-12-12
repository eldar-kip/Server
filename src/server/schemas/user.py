from pydantic import BaseModel, ConfigDict, EmailStr, field_validator

from src.server.models.user import RoleEnum


# Схема для получения данных при регистрации и логине
class UserCreate(BaseModel):
    email: EmailStr
    password: str


# Схема для ответа (чтобы отдавать ORM-объект User)
class UserResponse(BaseModel):
    id: int
    email: EmailStr
    role: RoleEnum

    model_config = ConfigDict(from_attributes=True)  # ОБЯЗАТЕЛЬНО для SQLAlchemy


# Схема для возврата токена
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserRoleUpdateRequest(BaseModel):
    """Запрос на изменение роли пользователя главным администратором."""

    role: RoleEnum

    @field_validator("role", mode="before")
    @classmethod
    def normalize_role(cls, v: object) -> str:
        if isinstance(v, RoleEnum):
            return v.value
        normalized = str(v).strip().lower()
        if normalized == "meneger":
            normalized = RoleEnum.MANAGER.value
        allowed_values = {role_item.value for role_item in RoleEnum}
        if normalized not in allowed_values:
            raise ValueError(
                f"Недопустимая роль '{v}'. Допустимые значения: full_admin, admin, manager, user"
            )
        return normalized