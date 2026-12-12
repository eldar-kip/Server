"""add pending user role to roleenum

Revision ID: f8b6c1d506a7
Revises: e7a5b0c405f6
Create Date: 2026-12-05 19:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "f8b6c1d506a7"
down_revision: Union[str, Sequence[str], None] = "e7a5b0c405f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Добавляет значение 'user' в enum roleenum и устанавливает его значением по умолчанию."""
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"

    if is_pg:
        op.execute("ALTER TABLE users ALTER COLUMN role DROP DEFAULT")
        op.execute("ALTER TABLE users ALTER COLUMN role TYPE VARCHAR(32) USING role::text")
        op.execute("DROP TYPE IF EXISTS roleenum")
        op.execute("CREATE TYPE roleenum AS ENUM ('full_admin', 'admin', 'manager', 'user')")
        op.execute("ALTER TABLE users ALTER COLUMN role TYPE roleenum USING role::roleenum")
        op.execute("ALTER TABLE users ALTER COLUMN role SET DEFAULT 'user'")
    else:
        with op.batch_alter_table("users") as batch_op:
            batch_op.alter_column(
                "role",
                existing_type=sa.Enum("full_admin", "admin", "manager", name="roleenum"),
                type_=sa.String(length=32),
                existing_nullable=False,
            )
        with op.batch_alter_table("users") as batch_op:
            batch_op.alter_column(
                "role",
                existing_type=sa.String(length=32),
                type_=sa.Enum("full_admin", "admin", "manager", "user", name="roleenum"),
                server_default="user",
                nullable=False,
            )


def downgrade() -> None:
    """Откат роли 'user' до 'manager' и возврат 3-значного roleenum."""
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"

    if is_pg:
        op.execute("ALTER TABLE users ALTER COLUMN role DROP DEFAULT")
        op.execute("ALTER TABLE users ALTER COLUMN role TYPE VARCHAR(32) USING role::text")
        op.execute("UPDATE users SET role = 'manager' WHERE role = 'user'")
        op.execute("DROP TYPE IF EXISTS roleenum")
        op.execute("CREATE TYPE roleenum AS ENUM ('full_admin', 'admin', 'manager')")
        op.execute("ALTER TABLE users ALTER COLUMN role TYPE roleenum USING role::roleenum")
        op.execute("ALTER TABLE users ALTER COLUMN role SET DEFAULT 'manager'")
    else:
        with op.batch_alter_table("users") as batch_op:
            batch_op.alter_column(
                "role",
                existing_type=sa.Enum("full_admin", "admin", "manager", "user", name="roleenum"),
                type_=sa.String(length=32),
                server_default=None,
                existing_nullable=False,
            )
        op.execute("UPDATE users SET role = 'manager' WHERE role = 'user'")
        with op.batch_alter_table("users") as batch_op:
            batch_op.alter_column(
                "role",
                existing_type=sa.String(length=32),
                type_=sa.Enum("full_admin", "admin", "manager", name="roleenum"),
                server_default="manager",
                nullable=False,
            )
