"""Connect MRI machines to a clinic, and the inbox of scans that they sent."""

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import select, update

from backend.database import Action, IncomingScan, Machine, write_log
from backend.schemas.machines import IncomingInfo, MachineInfo, MachineList, NewMachine
from backend.services.access import ClinicManager, Database, RecordKeeper, find_incoming
from backend.services.passwords import new_join_code

router = APIRouter()
MAX_MACHINES = 20


@router.get("/clinic/machines")
def list_machines(request: Request, manager: ClinicManager, database: Database) -> MachineList:
    machines = database.scalars(
        select(Machine).where(Machine.clinic_id == manager.clinic_id).order_by(Machine.id)
    )
    return MachineList(
        port=request.app.state.settings.dicom_port or None,
        machines=[MachineInfo.model_validate(machine) for machine in machines],
    )


@router.post("/clinic/machines", status_code=201)
def add_machine(form: NewMachine, manager: ClinicManager, database: Database) -> MachineInfo:
    mine = select(Machine).where(Machine.clinic_id == manager.clinic_id)
    if len(database.scalars(mine).all()) >= MAX_MACHINES:
        raise HTTPException(400, f"A clinic can connect up to {MAX_MACHINES} machines.")
    machine = Machine(
        clinic_id=manager.clinic_id,
        name=form.name,
        receiver_name=f"NSDX_{new_join_code()}",  # at most 16 characters, a DICOM limit
    )
    database.add(machine)
    write_log(database, Action.MACHINE_ADDED, manager, form.name)
    database.commit()
    return MachineInfo.model_validate(machine)


@router.post("/clinic/machines/{machine_id}/delete", status_code=204)
def remove_machine(machine_id: int, manager: ClinicManager, database: Database) -> None:
    """Disconnect a machine. Scans that it already sent stay in the inbox."""
    machine = database.get(Machine, machine_id)
    if machine is None or machine.clinic_id != manager.clinic_id:
        raise HTTPException(404, "This machine does not exist.")
    write_log(database, Action.MACHINE_REMOVED, manager, machine.name)
    database.execute(
        update(IncomingScan).where(IncomingScan.machine_id == machine.id).values(machine_id=None)
    )
    database.delete(machine)
    database.commit()


@router.get("/incoming")
def list_incoming(user: RecordKeeper, database: Database) -> list[IncomingInfo]:
    if user.clinic_id is None:
        return []
    scans = database.scalars(
        select(IncomingScan)
        .where(IncomingScan.clinic_id == user.clinic_id)
        .order_by(IncomingScan.received_at.desc())
    )
    return [IncomingInfo.model_validate(scan) for scan in scans]


@router.get("/incoming/{scan_id}/file", response_class=Response)
def open_incoming(scan_id: int, user: RecordKeeper, database: Database) -> Response:
    """The chosen slice, exactly as the machine sent it."""
    scan = find_incoming(database, user, scan_id)
    if scan.file is None:
        raise HTTPException(404, "No slice of this scan could be analyzed.")
    data = scan.file
    write_log(database, Action.SCAN_OPENED, user, f"Scan {scan.id}")
    database.commit()
    return Response(data, media_type="application/dicom")


@router.post("/incoming/{scan_id}/delete", status_code=204)
def remove_incoming(scan_id: int, user: RecordKeeper, database: Database) -> None:
    scan = find_incoming(database, user, scan_id)
    write_log(database, Action.SCAN_REMOVED, user, f"Scan {scan.id}")
    database.delete(scan)
    database.commit()
