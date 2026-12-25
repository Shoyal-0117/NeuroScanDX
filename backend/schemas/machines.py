from datetime import date

from pydantic import BaseModel, ConfigDict

from backend.schemas.accounts import Name, UtcTime


class NewMachine(BaseModel):
    name: Name


class MachineInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    receiver_name: str
    last_contact: UtcTime | None


class MachineList(BaseModel):
    port: int | None  # None while this server does not receive scans from machines
    can_test: bool  # this server has pictures for a test scan
    machines: list[MachineInfo]


class IncomingInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    machine_name: str
    received_at: UtcTime
    patient_number: str
    patient_name: str
    body_part: str
    scan_date: date | None
    slices: int
    analyzed: int
    tumor_slices: int
    label: str | None  # None when no slice could be analyzed. Then problem says why
    confidence: float | None
    problem: str
