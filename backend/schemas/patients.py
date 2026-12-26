from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from backend.schemas.accounts import UtcTime

Sex = Literal["", "female", "male", "other"]


def _not_in_future(value: date | None) -> date | None:
    # One day of slack, because the server and the clinic can be in different time zones.
    if value and value > datetime.now(UTC).date() + timedelta(days=1):
        raise ValueError("The date is in the future.")
    return value


def _one_line(text: str) -> str:
    return " ".join(text.split())


def Text(least: int, most: int):  # noqa: N802, it builds a type
    rules = StringConstraints(strip_whitespace=True, min_length=least, max_length=most)
    return Annotated[str, rules, AfterValidator(_one_line)]


class ScanDetails(BaseModel):
    """What a DICOM file says. Everything can be missing."""

    number: str = ""
    name: str = ""
    sex: Sex = ""
    age: int | None = None
    weight_kg: float | None = None
    conditions: str = ""
    referred_by: str = ""
    scan_date: date | None = None
    body_part: str = ""


class PatientForm(BaseModel):
    """What the doctor confirmed on the page."""

    number: Text(1, 60)
    name: Text(2, 80)
    sex: Sex = ""
    age: int | None = Field(default=None, ge=0, le=120)
    weight_kg: float | None = Field(default=None, ge=0.3, le=500)
    conditions: Text(0, 500) = ""
    referred_by: Text(0, 80) = ""
    scan_date: Annotated[date | None, AfterValidator(_not_in_future)] = None


class ReportInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: UtcTime
    exam_date: date
    age: int | None
    weight_kg: float | None
    conditions: str
    referred_by: str
    body_part: str
    analyzed_by: str
    label: str
    confidence: float
    tumor_share: float | None


class PatientInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    number: str
    name: str
    sex: str


class PatientLine(PatientInfo):
    reports: int
    last_exam: date
    last_label: str


class PatientList(BaseModel):
    patients: list[PatientLine]
    total: int


class PatientPage(PatientInfo):
    can_delete: bool
    reports: list[ReportInfo]


class SavedReport(BaseModel):
    report_id: int
    patient_id: int
    earlier: list[ReportInfo]
