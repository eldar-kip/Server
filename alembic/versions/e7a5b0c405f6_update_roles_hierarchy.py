"""update roles hierarchy to full_admin, admin, manager

Revision ID: e7a5b0c405f6
Revises: d6f4a9b304e5
Create Date: 2026-12-05 09:15:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "e7a5b0c405f6"
down_revision: Union[str, Sequence[str], None] = "d6f4a9b304e5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Обновление ролевой модели users до 4-уровневой иерархии (full_admin, admin, manager, user)."""
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"

    if is_pg:
        op.execute("ALTER TABLE users ALTER COLUMN role DROP DEFAULT")
        op.execute("ALTER TABLE users ALTER COLUMN role TYPE VARCHAR(32) USING role::text")
        op.execute("UPDATE users SET role = 'admin' WHERE role IN ('ADMIN', 'Admin')")
        op.execute("UPDATE users SET role = 'manager' WHERE role IN ('BUYER', 'Buyer')")
        op.execute("DROP TYPE IF EXISTS roleenum")
        op.execute("CREATE TYPE roleenum AS ENUM ('full_admin', 'admin', 'manager', 'user')")
        op.execute("ALTER TABLE users ALTER COLUMN role TYPE roleenum USING role::roleenum")
        op.execute("ALTER TABLE users ALTER COLUMN role SET DEFAULT 'user'")
    else:
        with op.batch_alter_table("users") as batch_op:
            batch_op.alter_column(
                "role",
                existing_type=sa.Enum("ADMIN", "BUYER", name="roleenum"),
                type_=sa.String(length=32),
                existing_nullable=False,
            )
        op.execute("UPDATE users SET role = 'admin' WHERE role IN ('ADMIN', 'Admin')")
        op.execute("UPDATE users SET role = 'manager' WHERE role IN ('BUYER', 'Buyer')")
        with op.batch_alter_table("users") as batch_op:
            batch_op.alter_column(
                "role",
                existing_type=sa.String(length=32),
                type_=sa.Enum("full_admin", "admin", "manager", "user", name="roleenum"),
                server_default="user",
                nullable=False,
            )


def downgrade() -> None:
    """Откат ролевой модели users к прежним значениям (ADMIN, BUYER)."""
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"

    if is_pg:
        op.execute("ALTER TABLE users ALTER COLUMN role DROP DEFAULT")
        op.execute("ALTER TABLE users ALTER COLUMN role TYPE VARCHAR(32) USING role::text")
        op.execute("UPDATE users SET role = 'ADMIN' WHERE role IN ('full_admin', 'admin')")
        op.execute("UPDATE users SET role = 'BUYER' WHERE role IN ('manager', 'user')")
        op.execute("DROP TYPE IF EXISTS roleenum")
        op.execute("CREATE TYPE roleenum AS ENUM ('ADMIN', 'BUYER')")
        op.execute("ALTER TABLE users ALTER COLUMN role TYPE roleenum USING role::roleenum")
    else:
        with op.batch_alter_table("users") as batch_op:
            batch_op.alter_column(
                "role",
                existing_type=sa.Enum("full_admin", "admin", "manager", "user", name="roleenum"),
                type_=sa.String(length=32),
                server_default=None,
                existing_nullable=False,
            )
        op.execute("UPDATE users SET role = 'ADMIN' WHERE role IN ('full_admin', 'admin')")
        op.execute("UPDATE users SET role = 'BUYER' WHERE role IN ('manager', 'user')")
        with op.batch_alter_table("users") as batch_op:
            batch_op.alter_column(
                "role",
                existing_type=sa.String(length=32),
                type_=sa.Enum("ADMIN", "BUYER", name="roleenum"),
                server_default=None,
                nullable=False,
            )
