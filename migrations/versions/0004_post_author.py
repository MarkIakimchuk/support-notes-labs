import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    op.add_column("posts", sa.Column("user_id", sa.Integer(), nullable=True))
    op.add_column("posts", sa.Column("created_at", sa.DateTime(timezone=True), nullable=True))
    op.alter_column("posts", "created_at", server_default=sa.text("now()"))
    op.create_foreign_key("fk_posts_user_id", "posts", "users", ["user_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_posts_author_created", "posts", ["user_id", "created_at", "id"])


def downgrade() -> None:
    op.drop_index("ix_posts_author_created", table_name="posts")
    op.drop_constraint("fk_posts_user_id", "posts", type_="foreignkey")
    op.drop_column("posts", "created_at")
    op.drop_column("posts", "user_id")
