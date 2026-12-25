"""Create an admin account. Run from the project root:  python -m scripts.create_admin

This is the only way to make an admin. The password is typed here and shown nowhere.
"""

import getpass

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config import Settings
from backend.database import Role, Status, User, open_database
from backend.schemas.accounts import SignUp
from backend.services.passwords import hash_password


def create_admin(database: Session, name: str, email: str, password: str) -> User:
    # Reuse the sign-up rules for the name, email and password.
    form = SignUp(
        name=name,
        email=email,
        password=password,
        role="doctor",
        id_number="none",
        institution="NeuroScanDX",
    )
    if database.scalar(select(User).where(User.email == form.email)):
        raise ValueError("An account with this email already exists.")
    admin = User(
        name=form.name,
        email=form.email,
        password_hash=hash_password(form.password),
        role=Role.ADMIN,
        institution=form.institution,
        status=Status.APPROVED,
    )
    database.add(admin)
    database.commit()
    return admin


def main() -> None:
    name, email = input("Name: "), input("Email: ")
    password = getpass.getpass("Password (at least 10 characters, nothing appears as you type): ")
    if password != getpass.getpass("Same password again: "):
        raise SystemExit("The passwords differ. Nothing was saved.")
    with Session(open_database(Settings().database_url)) as database:
        try:
            admin = create_admin(database, name, email, password)
        except ValidationError as error:
            fields = ", ".join(str(problem["loc"][0]) for problem in error.errors())
            raise SystemExit(f"Please check: {fields}. Nothing was saved.") from None
        except ValueError as error:
            raise SystemExit(f"{error} Nothing was saved.") from None
        print(f"Admin account created for {admin.email}. You can now log in on the web page.")


if __name__ == "__main__":
    main()
