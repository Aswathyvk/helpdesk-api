from alembic import context
from sqlalchemy import create_engine

from app import models  # noqa: F401  (so Alembic sees the tables)
from app.database import DATABASE_URL, Base

engine = create_engine(DATABASE_URL)

with engine.connect() as connection:
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        render_as_batch=True,  # helps SQLite change tables
    )
    with context.begin_transaction():
        context.run_migrations()