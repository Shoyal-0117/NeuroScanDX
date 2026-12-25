"""Fill the site with invented clinics, staff, patients and reports, to show it to someone.

    python -m scripts.demo_data             # add the demo data
    python -m scripts.demo_data --remove    # take all of it away again

The patients and people do not exist. The scans are validation images of our dataset, and the
results are the model's real answers for them. The scans in one record come from different people.
Running it again adds nothing twice, but gives the demo accounts a new password. Your own accounts,
patients and log lines are never changed. Only what someone saved inside a demo clinic goes with it.
"""

import argparse
import csv
import hashlib
from collections.abc import Iterator
from datetime import date
from pathlib import Path

from sqlalchemy import and_, delete, or_, select, update
from sqlalchemy.orm import Session

from backend.config import ROOT, Settings
from backend.database import (
    Action,
    Clinic,
    IncomingScan,
    LogEntry,
    Login,
    Machine,
    Patient,
    Role,
    Status,
    User,
    open_database,
    write_log,
)
from backend.routes.patients import add_report
from backend.schemas.patients import PatientForm
from backend.services.inference import Pipeline
from backend.services.passwords import hash_password, new_join_code
from backend.services.uploads import read_upload

IMAGE_LIST = ROOT / "data" / "splits" / "brisc_val.csv"
IMAGE_FOLDER = ROOT / "data" / "raw"
# Everything made here carries one of these marks, so that --remove finds it again.
MARK = "DEMO-"  # starts registration numbers and patient numbers
MAIL = "@neuroscandx-demo.example"  # .example addresses can never belong to a real person

# Registration number, name, status
CLINICS = [
    ("DEMO-CL-1", "Sunrise Demo Clinic", Status.APPROVED),
    ("DEMO-CL-2", "Lakeside Demo Hospital", Status.APPROVED),
    ("DEMO-CL-3", "Hilltop Demo Clinic", Status.PENDING),
]
# Mail name, full name, role, clinic, is the manager, status
PEOPLE = [
    ("meera", "Meera Demo", Role.DOCTOR, "DEMO-CL-1", True, Status.APPROVED),
    ("ravi", "Ravi Demo", Role.RADIOLOGIST, "DEMO-CL-1", False, Status.APPROVED),
    ("arjun", "Arjun Demo", Role.DOCTOR, "DEMO-CL-2", True, Status.APPROVED),
    ("farah", "Farah Demo", Role.DOCTOR, "DEMO-CL-3", True, Status.PENDING),
    ("nisha", "Nisha Demo", Role.STUDENT, None, False, Status.PENDING),
]
# Name, sex, year of birth, weight, conditions, who recommended the scans, and each scan: its date
# and which kind of image to use
PATIENTS = [
    ("Asha Sample", "female", 1979, 61.5, "High blood pressure", "Dr Leela Demo",
     [("2023-03-10", "notumor"), ("2024-08-21", "meningioma"), ("2026-02-14", "meningioma")]),
    ("Imran Sample", "male", 1988, 74, "Type 2 diabetes", "Dr Leela Demo",
     [("2025-06-02", "glioma"), ("2026-05-18", "glioma")]),
    ("Kavita Sample", "female", 1995, 55, "Migraine", "Dr Omar Demo",
     [("2026-09-05", "pituitary")]),
    ("Joseph Sample", "male", 1962, 80.2, "", "Dr Omar Demo",
     [("2024-01-30", "notumor"), ("2026-11-11", "notumor")]),
]  # fmt: skip


def find_images(image_list: Path, folder: Path) -> dict[str, Iterator[Path]]:
    """Validation images by their true class. The test images are never used."""
    images: dict[str, list[Path]] = {}
    with image_list.open(newline="") as file:
        for row in csv.DictReader(file):
            images.setdefault(row["label"], []).append(folder / row["image"])
    return {label: iter(paths) for label, paths in images.items()}


def add_demo_data(database: Session, pipeline: Pipeline, images: dict, password: str) -> None:
    clinics = {}
    for number, name, status in CLINICS:
        clinic = database.scalar(select(Clinic).where(Clinic.registration_number == number))
        if clinic is None:
            clinic = Clinic(
                registration_number=number, name=name, status=status, join_code=new_join_code()
            )
            database.add(clinic)
        clinics[number] = clinic

    password_hash = hash_password(password)  # one password for all, so one hash is enough
    people = {}
    for mail, name, role, clinic_number, manages, status in PEOPLE:
        user = database.scalar(select(User).where(User.email == mail + MAIL))
        if user is None:
            clinic = clinics.get(clinic_number)
            user = User(
                email=mail + MAIL,
                password_hash=password_hash,
                name=name,
                role=role,
                id_number=f"{MARK}{mail.upper()}",
                institution=clinic.name if clinic else "Demo Medical College",
                status=status,
                clinic=clinic,
                manages_clinic=manages,
            )
            database.add(user)
            database.flush()  # the log needs the number of this account
            write_log(database, Action.SIGNED_UP, user)
        user.password_hash = password_hash
        people[mail] = user
    database.flush()

    first = clinics["DEMO-CL-1"]
    if database.scalar(select(Machine).where(Machine.clinic_id == first.id)) is None:
        receiver_name = f"NSDX_{new_join_code()}"
        database.add(Machine(clinic=first, name="Demo Scanner", receiver_name=receiver_name))
    database.commit()

    # An admin without a clinic sees only patients of their own, so they get some as well.
    admins = select(User).where(
        User.role == Role.ADMIN, User.status == Status.APPROVED, User.clinic_id.is_(None)
    )
    for owner in [people["meera"], people["arjun"], *database.scalars(admins)]:
        for position, patient in enumerate(PATIENTS, start=1):
            add_patient(database, pipeline, images, owner, f"{MARK}{position:03}", *patient)


def add_patient(
    database: Session,
    pipeline: Pipeline,
    images: dict[str, Iterator[Path]],
    owner: User,
    number: str,
    name: str,
    sex: str,
    born: int,
    weight: float,
    conditions: str,
    referred_by: str,
    scans: list[tuple[str, str]],
) -> None:
    mine = Patient.clinic_id == owner.clinic_id if owner.clinic_id else Patient.owner_id == owner.id
    if database.scalar(select(Patient).where(mine, Patient.number == number)):
        return
    # All analyses come first. Then the database is busy only for a moment, and a running site
    # does not have to wait.
    analyses = []
    for day, kind in scans:
        data = next(images[kind]).read_bytes()
        upload = read_upload(data)
        analyses.append((date.fromisoformat(day), data, upload, pipeline.run_pipeline(upload.grey)))

    # Never claim in a report or in the log that a real person did this.
    is_demo = owner.email.endswith(MAIL)
    script = User(name="Demo script", role=Role.RADIOLOGIST, institution="Invented data")
    analyst = owner if is_demo else script

    patient = Patient(
        number=number,
        name=name,
        sex=sex,
        clinic_id=owner.clinic_id,
        owner_id=None if owner.clinic_id else owner.id,
    )
    for day, data, upload, result in analyses:
        details = PatientForm(
            number=number,
            name=name,
            sex=sex,
            age=day.year - born,
            weight_kg=weight,
            conditions=conditions,
            referred_by=referred_by,
            scan_date=day,
        )
        fingerprint = hashlib.sha256(data).hexdigest()
        report, _ = add_report(
            database, analyst, patient, details, upload, result, fingerprint, pipeline.version
        )
        if is_demo:
            write_log(database, Action.REPORT_SAVED, owner, f"Report {report.id}")
        database.refresh(patient, ["reports"])
    database.commit()


def remove_demo_data(database: Session) -> None:
    """Delete everything with a demo mark, and what was saved in the demo clinics since."""
    clinics = database.scalars(
        select(Clinic.id).where(Clinic.registration_number.startswith(MARK))
    ).all()
    people = database.scalars(select(User.id).where(User.email.endswith(MAIL))).all()
    patients = select(Patient).where(
        or_(
            Patient.clinic_id.in_(clinics),
            Patient.owner_id.in_(people),
            # In a real account, only the patients that this script makes.
            and_(Patient.number.startswith(MARK), Patient.name.in_([row[0] for row in PATIENTS])),
        )
    )
    for patient in database.scalars(patients).all():
        database.delete(patient)  # its reports go with it
    database.flush()
    # The order matters: first what points to a clinic or a person, then those themselves.
    for table in (IncomingScan, Machine):
        database.execute(delete(table).where(table.clinic_id.in_(clinics)))
    from_machines = and_(LogEntry.clinic_id.in_(clinics), LogEntry.user_id.is_(None))
    database.execute(delete(LogEntry).where(or_(LogEntry.user_id.in_(people), from_machines)))
    database.execute(update(LogEntry).where(LogEntry.clinic_id.in_(clinics)).values(clinic_id=None))
    database.execute(delete(Login).where(Login.user_id.in_(people)))
    database.execute(delete(User).where(User.id.in_(people)))
    # A real person who joined a demo clinic keeps the account, without a clinic.
    database.execute(
        update(User).where(User.clinic_id.in_(clinics)).values(clinic_id=None, manages_clinic=False)
    )
    database.execute(delete(Clinic).where(Clinic.id.in_(clinics)))
    database.commit()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--remove", action="store_true", help="delete the demo data again")
    remove = parser.parse_args().remove
    settings = Settings()
    with Session(open_database(settings.database_url)) as database:
        if remove:
            remove_demo_data(database)
            print("The demo data is gone.")
            return
        print("Analyzing the demo scans. This takes about a minute.")
        images = find_images(IMAGE_LIST, IMAGE_FOLDER)
        pipeline = Pipeline.from_files(
            settings.classifier_path, settings.segmenter_path, settings.device
        )
        password = f"demo-{new_join_code().lower()}"
        add_demo_data(database, pipeline, images, password)
    print("\nDone. Refresh the page. Your own login works as before.")
    print("\nDemo accounts, all with the password", password)
    for mail, _, role, _, manages, status in PEOPLE:
        note = "waits for your approval" if status == Status.PENDING else "can log in"
        print(f"  {mail + MAIL:40} {role}{', clinic manager' if manages else ''}, {note}")


if __name__ == "__main__":
    main()
