import enum
from sqlalchemy import String, Enum
from sqlalchemy.orm import Mapped, mapped_column
from .base import Base

# Определяем доступные роли в системе
class RoleEnum(str, enum.Enum):
    FULL_ADMIN = "full_admin"
    ADMIN = "admin"
    MANAGER = "manager"
    USER = "user"


# Модель пользователя
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)

    # Роль пользователя (по умолчанию задаем user — ожидает подтверждения администратором)
    role: Mapped[RoleEnum] = mapped_column(
        Enum(RoleEnum, name="roleenum", values_callable=lambda obj: [e.value for e in obj]),
        default=RoleEnum.USER,
        server_default="user",
        nullable=False,
    )