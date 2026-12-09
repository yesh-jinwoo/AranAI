import pytest
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.base import Base
from app.db.session import configure_database, get_engine
from app.main import create_app
import app.models  # noqa: F401


@pytest.fixture
def settings(tmp_path):
    return Settings(llm_enabled=False, database_url=f"sqlite+pysqlite:///{tmp_path / 'test.db'}", debug=True, cors_allowed_origins=("http://localhost:5173",))


@pytest.fixture
def app(settings):
    app = create_app(settings)
    Base.metadata.create_all(get_engine())
    yield app


@pytest.fixture
def db(settings):
    configure_database(settings.database_url)
    Base.metadata.create_all(get_engine())
    with Session(get_engine()) as session:
        yield session
