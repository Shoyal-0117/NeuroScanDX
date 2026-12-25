"""The usage log: each person sees their own lines, a clinic manager the clinic's, an admin all."""

from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from backend.database import LogEntry
from backend.schemas.accounts import Account as AccountInfo
from backend.schemas.accounts import ClinicInfo, ClinicPage, LogPage
from backend.services.access import Admin, ClinicManager, CurrentUser, Database

router = APIRouter()

PageNumber = Annotated[int, Query(ge=1, le=100_000)]
PAGE_SIZE = 50


def read_log(database: Database, page: int, *filters) -> LogPage:
    lines = database.scalars(
        select(LogEntry)
        .where(*filters)
        .order_by(LogEntry.id.desc())
        .limit(PAGE_SIZE)
        .offset((page - 1) * PAGE_SIZE)
    ).all()
    total = database.scalar(select(func.count()).select_from(LogEntry).where(*filters))
    return LogPage.model_validate({"lines": lines, "total": total}, from_attributes=True)


@router.get("/history")
def my_history(user: CurrentUser, database: Database, page: PageNumber = 1) -> LogPage:
    return read_log(database, page, LogEntry.user_id == user.id)


@router.get("/clinic")
def my_clinic(manager: ClinicManager) -> ClinicPage:
    clinic = manager.clinic
    return ClinicPage(
        clinic=ClinicInfo.model_validate(clinic),
        join_code=clinic.join_code,
        members=[AccountInfo.model_validate(member) for member in clinic.members],
    )


@router.get("/clinic/log")
def clinic_log(manager: ClinicManager, database: Database, page: PageNumber = 1) -> LogPage:
    return read_log(database, page, LogEntry.clinic_id == manager.clinic_id)


@router.get("/admin/log")
def full_log(admin: Admin, database: Database, page: PageNumber = 1) -> LogPage:
    return read_log(database, page)
