"""add owner to tasks

Revision ID: d266740037e9
Revises: 284f7ebab674
Create Date: 2026-12-02 02:59:15.944518

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "d266740037e9"
down_revision: Union[str, None] = "284f7ebab674"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    connection = op.get_bind()
    columns = connection.execute(sa.text("PRAGMA table_info(tasks)")).fetchall()
    owner_exists = any(column[1] == "owner_id" for column in columns)

    if not owner_exists:
        op.add_column("tasks", sa.Column("owner_id", sa.Integer(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("tasks") as batch:
        batch.drop_column("owner_id")
