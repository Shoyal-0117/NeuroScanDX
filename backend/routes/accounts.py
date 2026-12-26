"""Sign up, log in and log out."""

from datetime import timedelta

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from backend.database import Action, Clinic, Login, Status, User, now, write_log
from backend.schemas.accounts import Account, LogIn, SignUp
from backend.services.access import COOKIE, CurrentUser, Database
from backend.services.passwords import (
    fingerprint,
    hash_password,
    new_join_code,
    new_token,
    password_matches,
)

router = APIRouter(prefix="/account")

LOGIN_HOURS = 12


def limit_attempts(request: Request, name: str) -> None:
    if not request.app.state.login_limiter.allow(name):
        raise HTTPException(429, "Too many attempts. Please wait a minute.")


def client_address(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def start_login(request: Request, response: Response, database: Database, user: User) -> None:
    """Give this browser a login. The token is random and says nothing about the user."""
    token = new_token()
    database.execute(delete(Login).where(Login.expires_at < now()))
    expires = now() + timedelta(hours=LOGIN_HOURS)
    database.add(Login(token_hash=fingerprint(token), user_id=user.id, expires_at=expires))
    response.set_cookie(
        COOKIE,
        token,
        max_age=LOGIN_HOURS * 3600,
        httponly=True,  # scripts on the page cannot read it
        samesite="lax",  # other websites cannot send it with a form
        secure=request.app.state.settings.secure_cookies,  # only over HTTPS, once hosted
    )


@router.post("/signup", status_code=201)
def sign_up(form: SignUp, request: Request, response: Response, database: Database) -> Account:
    """Create an account that waits for approval, and optionally register or join a clinic."""
    limit_attempts(request, f"signup {client_address(request)}")
    if form.clinic_code and form.new_clinic:
        raise HTTPException(400, "Join a clinic or register a new one, not both.")

    clinic = None
    if form.clinic_code:
        code = form.clinic_code.strip().upper()
        clinic = database.scalar(
            select(Clinic).where(Clinic.join_code == code, Clinic.status == Status.APPROVED)
        )
        if clinic is None:
            raise HTTPException(400, "This clinic code is not valid. Ask your clinic to check it.")
    elif form.new_clinic:
        clinic = Clinic(**form.new_clinic.model_dump(), join_code=new_join_code())

    user = User(
        name=form.name,
        email=form.email,
        password_hash=hash_password(form.password),
        role=form.role,
        id_number=form.id_number,
        institution=form.institution,
        clinic=clinic,
        manages_clinic=form.new_clinic is not None,
    )
    database.add(user)
    try:
        database.flush()
    except IntegrityError:
        # The only unique fields a person can type are these two.
        raise HTTPException(
            409, "This email or clinic registration number is already registered."
        ) from None
    write_log(database, Action.SIGNED_UP, user)
    start_login(request, response, database, user)
    database.commit()
    return Account.model_validate(user)


@router.post("/login")
def log_in(form: LogIn, request: Request, response: Response, database: Database) -> Account:
    # Limited per address and per account, so guessing is slow from one place and from many.
    limit_attempts(request, f"login {client_address(request)}")
    limit_attempts(request, f"login {form.email}")
    user = database.scalar(select(User).where(User.email == form.email))
    if not password_matches(form.password, user.password_hash if user else None):
        write_log(database, Action.LOGIN_FAILED, user)
        database.commit()
        raise HTTPException(401, "The email or password is wrong.")
    write_log(database, Action.LOGGED_IN, user)
    start_login(request, response, database, user)
    database.commit()
    return Account.model_validate(user)


@router.post("/logout", status_code=204)
def log_out(request: Request, response: Response, database: Database) -> None:
    token = request.cookies.get(COOKIE)
    if token:
        database.execute(delete(Login).where(Login.token_hash == fingerprint(token)))
        database.commit()
    response.delete_cookie(COOKIE)


@router.get("/me")
def me(user: CurrentUser) -> Account:
    return Account.model_validate(user)
