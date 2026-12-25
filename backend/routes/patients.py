"""Patient records. Each clinic sees only its own patients. Someone without a clinic sees their own.

The usage log never holds a patient's name or number, only the record's id.
"""

import hashlib
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Request, Response, UploadFile
from pydantic import Json
from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.database import Action, IncomingScan, Patient, PatientReport, User, write_log
from backend.routes.log import PageNumber
from backend.routes.predict import analyze, get_warnings
from backend.schemas.patients import (
    PatientForm,
    PatientInfo,
    PatientLine,
    PatientList,
    PatientPage,
    ReportInfo,
    SavedReport,
)
from backend.services.access import Database, RecordKeeper, find_incoming
from backend.services.inference import PipelineResult
from backend.services.report import build_report
from backend.services.uploads import Upload

router = APIRouter()
PAGE_SIZE = 50


def own_patients(user: User) -> ColumnElement[bool]:
    """Every query for patients must use this filter."""
    if user.clinic_id:
        return Patient.clinic_id == user.clinic_id
    return Patient.owner_id == user.id


def can_delete(user: User) -> bool:
    return user.clinic_id is None or user.manages_clinic


def find_patient(database: Session, user: User, patient_id: int) -> Patient:
    patient = database.scalar(select(Patient).where(Patient.id == patient_id, own_patients(user)))
    if patient is None:
        # The same answer for another clinic's patient, so nobody can probe which ids exist.
        raise HTTPException(404, "This patient record does not exist.")
    return patient


@router.get("/patients")
def list_patients(
    user: RecordKeeper, database: Database, search: str = "", page: PageNumber = 1
) -> PatientList:
    filters = [own_patients(user)]
    if words := search.strip():
        filters.append(
            or_(
                Patient.name.icontains(words, autoescape=True),
                Patient.number.icontains(words, autoescape=True),
            )
        )
    patients = database.scalars(
        select(Patient)
        .where(*filters)
        .order_by(Patient.id.desc())
        .limit(PAGE_SIZE)
        .offset((page - 1) * PAGE_SIZE)
    )
    lines = [
        PatientLine(
            **PatientInfo.model_validate(patient).model_dump(),
            reports=len(patient.reports),
            last_exam=patient.reports[0].exam_date,
            last_label=patient.reports[0].label,
        )
        for patient in patients
    ]
    total = database.scalar(select(func.count()).select_from(Patient).where(*filters))
    return PatientList(patients=lines, total=total)


@router.get("/patients/{patient_id}")
def show_patient(patient_id: int, user: RecordKeeper, database: Database) -> PatientPage:
    patient = find_patient(database, user, patient_id)
    write_log(database, Action.PATIENT_OPENED, user, f"Record {patient.id}")
    page = PatientPage(
        **PatientInfo.model_validate(patient).model_dump(),
        can_delete=can_delete(user),
        reports=[ReportInfo.model_validate(report) for report in patient.reports],
    )
    database.commit()
    return page


@router.post("/patients/reports", status_code=201)
def save_report(
    request: Request,
    file: UploadFile,
    details: Annotated[Json[PatientForm], Form()],
    user: RecordKeeper,
    database: Database,
    incoming_id: Annotated[int | None, Form()] = None,
) -> SavedReport:
    """Analyse the scan again, build the report, and save it in the patient's record.

    The report is stored as the finished PDF, so it can never change later. The scan is only kept
    as the pictures inside that PDF. With `incoming_id`, the scan came from an MRI machine, and it
    leaves the inbox.
    """
    patient = get_or_add_patient(database, user, details)
    data, upload, result = analyze(request, file, user, database, Action.ANALYZED)
    fingerprint = hashlib.sha256(data).hexdigest()
    if any(report.fingerprint == fingerprint for report in patient.reports):
        raise HTTPException(409, "This scan is already saved in this patient's record.")
    incoming = find_incoming(database, user, incoming_id) if incoming_id else None
    if incoming and incoming.file != data:
        raise HTTPException(409, "More slices have arrived. Open the scan again from the inbox.")

    version = request.app.state.pipeline.version
    source = describe_source(incoming) if incoming else ""
    try:
        report, earlier = add_report(
            database, user, patient, details, upload, result, fingerprint, version, source
        )
    except IntegrityError:
        raise HTTPException(409, "Someone else just added this patient. Try again.") from None
    if incoming:
        database.delete(incoming)
    write_log(database, Action.REPORT_SAVED, user, f"Report {report.id}")
    saved = SavedReport(
        report_id=report.id,
        patient_id=patient.id,
        earlier=[ReportInfo.model_validate(old) for old in earlier],
    )
    database.commit()
    return saved


def add_report(
    database: Session,
    user: User,
    patient: Patient,
    details: PatientForm,
    upload: Upload,
    result: PipelineResult,
    fingerprint: str,
    version: str,
    source: str = "",
) -> tuple[PatientReport, list[PatientReport]]:
    """Make the report with its PDF. Also returns the patient's earlier ones. The caller commits."""
    now = datetime.now().astimezone()
    exam_date = details.scan_date or now.date()
    earlier = [report for report in patient.reports if report.exam_date <= exam_date]
    report = PatientReport(
        patient=patient,
        exam_date=exam_date,
        age=details.age,
        weight_kg=details.weight_kg,
        conditions=details.conditions,
        referred_by=details.referred_by,
        body_part=(upload.details.body_part if upload.details else "") or "Brain",
        analyzed_by=f"{user.name} ({user.role})",
        label=result.label,
        confidence=result.confidence,
        tumor_share=None if result.mask is None else float(result.mask.mean()),
        fingerprint=fingerprint,
        pdf=b"",
    )
    database.add(report)
    database.flush()  # gives the report its number, which is printed on it
    report.pdf = build_report(
        upload.grey,
        result,
        get_warnings(result),
        user=user,
        time=now,
        model_version=version,
        report=report,
        earlier=earlier,
        source=source,
    )
    return report, earlier


def describe_source(scan: IncomingScan) -> str:
    return (
        f"{scan.machine_name}. This is 1 of {scan.slices} slices. The model could use "
        f"{scan.analyzed}, and called {scan.tumor_slices} of them a tumor."
    )


def get_or_add_patient(database: Session, user: User, details: PatientForm) -> Patient:
    patient = database.scalar(
        select(Patient).where(own_patients(user), Patient.number == details.number)
    )
    if patient is None:
        return Patient(
            number=details.number,
            name=details.name,
            sex=details.sex,
            clinic_id=user.clinic_id,
            owner_id=None if user.clinic_id else user.id,
        )
    # A wrong number must not mix two people into one record.
    if patient.name.casefold() != details.name.casefold():
        raise HTTPException(
            409,
            f"Patient number {patient.number} belongs to {patient.name}. "
            "Check the number and the name.",
        )
    patient.sex = patient.sex or details.sex
    return patient


@router.get("/reports/{report_id}", response_class=Response)
def open_report(report_id: int, user: RecordKeeper, database: Database) -> Response:
    report = database.scalar(
        select(PatientReport)
        .join(PatientReport.patient)
        .where(PatientReport.id == report_id, own_patients(user))
    )
    if report is None:
        raise HTTPException(404, "This report does not exist.")
    write_log(database, Action.REPORT_OPENED, user, f"Report {report.id}")
    pdf = report.pdf
    database.commit()
    headers = {"Content-Disposition": f'attachment; filename="neuroscandx-report-{report_id}.pdf"'}
    return Response(pdf, media_type="application/pdf", headers=headers)


@router.post("/patients/{patient_id}/delete", status_code=204)
def delete_patient(patient_id: int, user: RecordKeeper, database: Database) -> None:
    """Remove a patient and all reports for good. Patients can ask for this."""
    patient = find_patient(database, user, patient_id)
    if not can_delete(user):
        raise HTTPException(403, "Only the clinic's manager can delete a patient record.")
    write_log(database, Action.PATIENT_DELETED, user, f"Record {patient.id}")
    database.delete(patient)
    database.commit()
