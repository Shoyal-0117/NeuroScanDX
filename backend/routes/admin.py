"""Admins check new people and clinics by hand, because no ID can be verified automatically."""

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from backend.database import Action, Clinic, User, write_log
from backend.schemas.accounts import Account, ClinicInfo, Review
from backend.services.access import Admin, Database

router = APIRouter(prefix="/admin")


@router.get("/users")
def list_users(admin: Admin, database: Database) -> list[Account]:
    users = database.scalars(select(User).order_by(User.id.desc()))
    return [Account.model_validate(user) for user in users]


@router.get("/clinics")
def list_clinics(admin: Admin, database: Database) -> list[ClinicInfo]:
    clinics = database.scalars(select(Clinic).order_by(Clinic.id.desc()))
    return [ClinicInfo.model_validate(clinic) for clinic in clinics]


@router.post("/users/{user_id}/review")
def review_user(user_id: int, review: Review, admin: Admin, database: Database) -> Account:
    user = database.get(User, user_id)
    if user is None:
        raise HTTPException(404, "This account does not exist.")
    if user.id == admin.id:
        raise HTTPException(400, "You can't change your own account.")
    user.status = review.status
    write_log(database, Action.REVIEWED, admin, f"{user.name} ({user.role}): {review.status}")
    database.commit()
    return Account.model_validate(user)


@router.post("/clinics/{clinic_id}/review")
def review_clinic(clinic_id: int, review: Review, admin: Admin, database: Database) -> ClinicInfo:
    clinic = database.get(Clinic, clinic_id)
    if clinic is None:
        raise HTTPException(404, "This clinic does not exist.")
    clinic.status = review.status
    write_log(database, Action.REVIEWED, admin, f"{clinic.name} (clinic): {review.status}")
    database.commit()
    return ClinicInfo.model_validate(clinic)
