import os
os.environ['DATABASE_URL'] = 'sqlite+pysqlite:///:memory:'
os.environ['REASONING_MODE'] = 'scripted'  # Never access provider during offline tests
os.environ['REACT_SPECIALISTS_ENABLED'] = 'false'  # Legacy API tests use structured Groq mocks; ReAct tests opt in explicitly

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app


@pytest.fixture
def client():
    engine = create_engine('sqlite+pysqlite:///:memory:', connect_args={'check_same_thread': False},
                           poolclass=StaticPool)
    @event.listens_for(engine, 'connect')
    def foreign_keys(dbapi_connection, _):
        dbapi_connection.execute('PRAGMA foreign_keys=ON')
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)

    def override_db():
        with session_factory() as session:
            yield session
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    engine.dispose()
