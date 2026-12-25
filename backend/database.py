"""The database: people, clinics, logins and the usage log. No scan or patient name is ever stored.

SQLite keeps everything in one file, which is enough for a demo on one computer. Setting
DATABASE_URL to a PostgreSQL address would move it to a server without changing this code.
"""

from collections.abc import Iterator
from datetime import UTC, datetime
from enum import StrEnum

from fastapi import Request
from sqlalchemy import ForeignKey, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship


class Role(StrEnum):
    DOCTOR = "doctor"
    RADIOLOGIST = "radiologist"
    STUDENT = "student"
    ADMIN = "admin"


class Status(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"  # also used to block someone later


class Action(StrEnum):
    SIGNED_UP = "signed up"
    LOGGED_IN = "logged in"
    LOGIN_FAILED = "login failed"
    ANALYZED = "analyzed a scan"
    ANALYSIS_FAILED = "analysis failed"
    DOWNLOADED = "downloaded a PDF"
    REVIEWED = "reviewed an account"


def now() -> datetime:
    """The current time in UTC. The web page shows it in the reader's own time zone."""
    return datetime.now(UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class Clinic(Base):
    __tablename__ = "clinics"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    registration_number: Mapped[str] = mapped_column(String(60), unique=True)
    join_code: Mapped[str] = mapped_column(String(12), unique=True)
    status: Mapped[str] = mapped_column(String(10), default=Status.PENDING)
    created_at: Mapped[datetime] = mapped_column(default=now)
    members: Mapped[list["User"]] = relationship(back_populates="clinic")

    @property
    def registered_by(self) -> str:
        return next((member.name for member in self.members if member.manages_clinic), "")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    email: Mapped[str] = mapped_column(String(254), unique=True)  # always lower case
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(12))
    # A medical registration number, or a student's college ID.
    id_number: Mapped[str] = mapped_column(String(60), default="")
    institution: Mapped[str] = mapped_column(String(120), default="")
    status: Mapped[str] = mapped_column(String(10), default=Status.PENDING)
    created_at: Mapped[datetime] = mapped_column(default=now)
    clinic_id: Mapped[int | None] = mapped_column(ForeignKey("clinics.id"))
    manages_clinic: Mapped[bool] = mapped_column(default=False)
    clinic: Mapped[Clinic | None] = relationship(back_populates="members")

    @property
    def can_analyze(self) -> bool:
        clinic_is_fine = self.clinic is None or self.clinic.status == Status.APPROVED
        return self.status == Status.APPROVED and clinic_is_fine


class Login(Base):
    """One signed-in browser. Only a fingerprint of its token is stored."""

    __tablename__ = "logins"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    expires_at: Mapped[datetime]
    user: Mapped[User] = relationship()


class LogEntry(Base):
    """One line of the usage log. Name, role and clinic are copied, so old lines never change."""

    __tablename__ = "log"

    id: Mapped[int] = mapped_column(primary_key=True)
    time: Mapped[datetime] = mapped_column(default=now, index=True)
    action: Mapped[str] = mapped_column(String(30))
    detail: Mapped[str] = mapped_column(String(200), default="")
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    user_name: Mapped[str] = mapped_column(String(80), default="")
    role: Mapped[str] = mapped_column(String(12), default="")
    clinic_id: Mapped[int | None] = mapped_column(ForeignKey("clinics.id"), index=True)
    clinic_name: Mapped[str] = mapped_column(String(120), default="")


def write_log(database: Session, action: Action, user: User | None, detail: str = "") -> None:
    """Add one line. The caller commits it."""
    database.add(
        LogEntry(
            action=action,
            detail=detail[:200],
            user_id=user.id if user else None,
            user_name=user.name if user else "",
            role=user.role if user else "",
            clinic_id=user.clinic_id if user else None,
            clinic_name=user.clinic.name if user and user.clinic else "",
        )
    )


def open_database(url: str):
    """Connect and create any missing tables."""
    # FastAPI answers requests in several threads, which SQLite must be told about.
    options = {"check_same_thread": False} if url.startswith("sqlite") else {}
    engine = create_engine(url, connect_args=options)
    Base.metadata.create_all(engine)
    return engine


def get_database(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine) as database:
        yield database
