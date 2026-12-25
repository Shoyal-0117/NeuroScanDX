from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    PlainSerializer,
    StringConstraints,
)

# The database holds UTC without a marker. The marker is added here, so browsers convert it right.
UtcTime = Annotated[
    datetime, PlainSerializer(lambda t: t.replace(tzinfo=UTC).isoformat().replace("+00:00", "Z"))
]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]
IdNumber = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=60)]
Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, max_length=254, pattern=r"^\s*[^@\s]+@[^@\s]+\.[^@\s]+\s*$"
    ),
    AfterValidator(str.lower),
]


class NewClinic(BaseModel):
    name: Text
    registration_number: IdNumber


class SignUp(BaseModel):
    name: Name
    email: Email
    password: str = Field(min_length=10, max_length=128)
    # "admin" is missing on purpose. Admins are only made with scripts/create_admin.py.
    role: Literal["doctor", "radiologist", "student"]
    id_number: IdNumber
    institution: Text
    clinic_code: str | None = Field(default=None, max_length=20)
    new_clinic: NewClinic | None = None


class LogIn(BaseModel):
    email: Email
    password: str = Field(max_length=128)


class ClinicInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    registration_number: str
    registered_by: str
    status: str
    created_at: UtcTime


class Account(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    role: str
    id_number: str
    institution: str
    status: str
    created_at: UtcTime
    manages_clinic: bool
    can_analyze: bool
    clinic: ClinicInfo | None


class LogLine(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    time: UtcTime
    action: str
    detail: str
    user_name: str
    role: str
    clinic_name: str


class LogPage(BaseModel):
    lines: list[LogLine]
    total: int


class ClinicPage(BaseModel):
    clinic: ClinicInfo
    join_code: str
    members: list[Account]


class Review(BaseModel):
    status: Literal["approved", "rejected"]
