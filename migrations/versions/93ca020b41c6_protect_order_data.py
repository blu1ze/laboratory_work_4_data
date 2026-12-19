"""protect order data

Revision ID: 93ca020b41c6
Revises: 
Create Date: 2026-12-19 10:07:44.779794

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '93ca020b41c6'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The schema itself forbids impossible states, whatever the application does.
    op.create_check_constraint("ck_users_balance_non_negative", "users", "balance >= 0")
    op.create_check_constraint("ck_products_stock_non_negative", "products", "stock >= 0")


def downgrade() -> None:
    op.drop_constraint("ck_products_stock_non_negative", "products", type_="check")
    op.drop_constraint("ck_users_balance_non_negative", "users", type_="check")
