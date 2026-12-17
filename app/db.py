from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.auth import hash_password
from app.models import Base, User


class Database:
    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        self._prepare_sqlite_path(database_url)
        connect_args = {"check_same_thread": False} if database_url.startswith(
            "sqlite"
        ) else {}
        self.engine = create_engine(database_url, connect_args=connect_args)
        self.session_factory = sessionmaker(
            bind=self.engine, autoflush=False, expire_on_commit=False
        )

    @staticmethod
    def _prepare_sqlite_path(database_url: str) -> None:
        prefix = "sqlite:///"
        if not database_url.startswith(prefix):
            return
        path = database_url[len(prefix) :]
        if path and path != ":memory:":
            Path(path).expanduser().resolve().parent.mkdir(
                parents=True, exist_ok=True
            )

    def init_db(self) -> None:
        Base.metadata.create_all(self.engine)
        with self.session_factory() as session:
            if session.query(User).count() == 0:
                session.add_all(
                    [
                        User(
                            username="admin",
                            password_hash=hash_password("admin123"),
                            role="admin",
                        ),
                        User(
                            username="teacher",
                            password_hash=hash_password("teacher123"),
                            role="teacher",
                        ),
                    ]
                )
                session.commit()

    def session(self) -> Session:
        return self.session_factory()
