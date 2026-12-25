"""Who is asking, and are they allowed to? Routes use these as FastAPI dependencies."""

from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from backend.database import IncomingScan, Login, Role, Status, User, get_database, now
from backend.services.passwords import fingerprint

COOKIE = "neuroscandx_login"

Database = Annotated[Session, Depends(get_database)]


def get_user(request: Request, database: Database) -> User:
    """The signed-in user. They may still be waiting for approval."""
    token = request.cookies.get(COOKIE)
    login = database.get(Login, fingerprint(token)) if token else None
    if login is None or login.expires_at < now():
        raise HTTPException(401, "Log in to continue.")
    return login.user


CurrentUser = Annotated[User, Depends(get_user)]


def get_analyst(user: CurrentUser) -> User:
    if not user.can_analyze:
        raise HTTPException(403, "An admin has to approve your account first.")
    return user


def get_record_keeper(user: CurrentUser) -> User:
    get_analyst(user)
    if user.role == Role.STUDENT:
        raise HTTPException(403, "Student accounts can't open or save patient records.")
    return user


def get_admin(user: CurrentUser) -> User:
    if user.role != Role.ADMIN or user.status != Status.APPROVED:
        raise HTTPException(403, "Only admins can do this.")
    return user


def get_clinic_manager(user: CurrentUser) -> User:
    if not (user.manages_clinic and user.can_analyze):
        raise HTTPException(403, "Only the manager of an approved clinic can do this.")
    return user


Analyst = Annotated[User, Depends(get_analyst)]
Admin = Annotated[User, Depends(get_admin)]
ClinicManager = Annotated[User, Depends(get_clinic_manager)]
RecordKeeper = Annotated[User, Depends(get_record_keeper)]


def find_incoming(database: Session, user: User, scan_id: int) -> IncomingScan:
    """The same answer for another clinic's scan as for a missing one."""
    scan = database.get(IncomingScan, scan_id)
    if scan is None or user.clinic_id is None or scan.clinic_id != user.clinic_id:
        raise HTTPException(404, "This scan is no longer in the inbox.")
    return scan
