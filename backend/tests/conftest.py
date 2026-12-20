"""Shared pytest fixtures for EcoLedger backend API and PostgreSQL tests."""

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.main import create_app


def get_test_database_url() -> str:
    """Return PostgreSQL URL for tests from TEST_DATABASE_URL or DATABASE_URL."""
    return os.environ.get(
        "TEST_DATABASE_URL",
        os.environ.get(
            "DATABASE_URL",
            "postgresql+psycopg://ecoledger:dev_only_password@127.0.0.1:5433/ecoledger",
        ),
    )


@pytest.fixture(scope="session")
def test_settings() -> Settings:
    """Isolated test settings overriding local defaults."""
    return Settings(
        app_env="test",
        database_url=get_test_database_url(),
        log_level="WARNING",
    )


@pytest.fixture(scope="session")
def db_engine(test_settings: Settings) -> Iterator[Engine]:
    """Session-scoped synchronous PostgreSQL engine."""
    engine = create_engine(test_settings.database_url, pool_pre_ping=True)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture()
def db_session(db_engine: Engine) -> Iterator[Session]:
    """Per-test database session wrapped in an outer transaction that always rolls back."""
    connection = db_engine.connect()
    transaction = connection.begin()
    session_factory = sessionmaker(
        bind=connection,
        class_=Session,
        autoflush=False,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
        if transaction.is_active:
            transaction.rollback()
        connection.close()


@pytest.fixture()
def client(test_settings: Settings) -> Iterator[TestClient]:
    """FastAPI TestClient with lifespan enabled."""
    app = create_app(test_settings)
    with TestClient(app) as test_client:
        yield test_client
