"""The database: people, clinics, logins, patient records and the usage log.

A scan is only kept if someone saves it to a patient, as part of the finished PDF report.

SQLite keeps everything in one file, which is enough for a demo on one computer. Setting
DATABASE_URL to a PostgreSQL address would move it to a server without changing this code.
"""

from collections.abc import Iterator
from datetime import UTC, date, datetime
from enum import StrEnum

from fastapi import Request
from sqlalchemy import JSON, ForeignKey, LargeBinary, String, UniqueConstraint, create_engine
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
    REPORT_SAVED = "saved a patient report"
    REPORT_OPENED = "opened a patient report"
    PATIENT_OPENED = "opened a patient record"
    PATIENT_DELETED = "deleted a patient record"
    MACHINE_ADDED = "connected an MRI machine"
    MACHINE_REMOVED = "removed an MRI machine"
    SCAN_RECEIVED = "sent a scan"
    SCAN_OPENED = "opened a machine scan"
    SCAN_REMOVED = "removed a machine scan"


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


class Patient(Base):
    """Belongs to a clinic, or to one person who has no clinic. Exactly one of the two is set."""

    __tablename__ = "patients"
    __table_args__ = (
        UniqueConstraint("clinic_id", "number"),
        UniqueConstraint("owner_id", "number"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    clinic_id: Mapped[int | None] = mapped_column(ForeignKey("clinics.id"))
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    number: Mapped[str] = mapped_column(String(60))  # the clinic's own number for this patient
    name: Mapped[str] = mapped_column(String(80))
    sex: Mapped[str] = mapped_column(String(6), default="")
    created_at: Mapped[datetime] = mapped_column(default=now)
    reports: Mapped[list["PatientReport"]] = relationship(
        back_populates="patient",
        cascade="all, delete-orphan",
        order_by="(PatientReport.exam_date.desc(), PatientReport.id.desc())",
    )


class PatientReport(Base):
    """One analysis of one patient. Age and weight are here, because they change over the years."""

    __tablename__ = "patient_reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(default=now)
    exam_date: Mapped[date]
    age: Mapped[int | None]
    weight_kg: Mapped[float | None]
    conditions: Mapped[str] = mapped_column(String(500), default="")
    referred_by: Mapped[str] = mapped_column(String(80), default="")
    body_part: Mapped[str] = mapped_column(String(40), default="")
    analyzed_by: Mapped[str] = mapped_column(String(100))
    label: Mapped[str] = mapped_column(String(12))
    confidence: Mapped[float]
    tumor_share: Mapped[float | None]
    fingerprint: Mapped[str] = mapped_column(String(64))  # finds the same file saved twice
    pdf: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)  # read only when opened
    patient: Mapped[Patient] = relationship(back_populates="reports")


class Machine(Base):
    """An MRI machine of a clinic. Its receiver name works like a password for sending scans."""

    __tablename__ = "machines"

    id: Mapped[int] = mapped_column(primary_key=True)
    clinic_id: Mapped[int] = mapped_column(ForeignKey("clinics.id"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    receiver_name: Mapped[str] = mapped_column(String(16), unique=True)
    last_contact: Mapped[datetime | None]
    clinic: Mapped[Clinic] = relationship()


class IncomingScan(Base):
    """A scan from a machine that nobody has checked yet. Deleted once it is saved or removed."""

    __tablename__ = "incoming_scans"
    __table_args__ = (UniqueConstraint("machine_id", "study_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    clinic_id: Mapped[int] = mapped_column(ForeignKey("clinics.id"), index=True)
    machine_id: Mapped[int | None] = mapped_column(ForeignKey("machines.id"))
    machine_name: Mapped[str] = mapped_column(String(80))
    study_id: Mapped[str] = mapped_column(String(64))  # the same for all slices of one scan
    slice_ids: Mapped[list[str]] = mapped_column(JSON)
    received_at: Mapped[datetime] = mapped_column(default=now)  # of the newest slice
    patient_number: Mapped[str] = mapped_column(String(60))
    patient_name: Mapped[str] = mapped_column(String(80))
    body_part: Mapped[str] = mapped_column(String(40))
    scan_date: Mapped[date | None]
    analyzed: Mapped[int]  # slices that the model could use
    tumor_slices: Mapped[int]  # of those, how many were called a tumor
    problem: Mapped[str] = mapped_column(String(200))
    # The one slice that is kept, and its result.
    rank: Mapped[float]
    label: Mapped[str | None] = mapped_column(String(12))
    confidence: Mapped[float | None]
    file: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)

    @property
    def slices(self) -> int:
        return len(self.slice_ids)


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
