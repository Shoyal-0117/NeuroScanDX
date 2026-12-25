"""Receive scans straight from MRI machines, through DICOM, the language that they speak.

Every MRI machine can send its images to an address, a port and a receiver name (the "AE title").
Each connected machine gets its own secret receiver name, which also tells us its clinic.

A scan arrives as many slices, one after the other. Each one is analyzed at once. Only one slice is
kept: the one with the surest tumor, or without any tumor the one that shows the most brain. It
waits in the clinic's inbox until a doctor or radiologist checks it. Nothing enters a patient's
record without a person.

DICOM itself has no passwords and no encryption. The receiver must only be reachable inside the
hospital's own network, which is why it is off by default and then listens on this computer only.
"""

import logging
import threading

import numpy as np
from pydicom.uid import ExplicitVRLittleEndian, ImplicitVRLittleEndian
from pynetdicom import AE, evt
from pynetdicom.sop_class import MRImageStorage, Verification
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from backend.database import Action, IncomingScan, LogEntry, Machine, Status, now
from backend.services.dicom import read_header
from backend.services.inference import Pipeline
from backend.services.preprocessing import InvalidImageError
from backend.services.uploads import read_upload

logger = logging.getLogger("uvicorn.error")

# Reply codes from the DICOM standard. Machines show anything but success as a failed transfer.
SUCCESS, NOT_ALLOWED, FULL, UNREADABLE = 0x0000, 0x0124, 0xA700, 0xC000
# Uncompressed formats only. A machine unpacks its images before sending when we ask for this.
SYNTAXES = [ExplicitVRLittleEndian, ImplicitVRLittleEndian]
MAX_WAITING = 100  # scans in one clinic's inbox
MAX_SLICES = 1000  # of one scan
VISIBLE = 40  # brightness from which a pixel counts as part of the head


class Receiver:
    def __init__(self, engine: Engine, pipeline: Pipeline, slots: threading.Semaphore) -> None:
        self.engine, self.pipeline, self.slots = engine, pipeline, slots
        self.lock = threading.Lock()  # one slice at a time, so two never update the same scan

    def start(self, host: str, port: int):
        """Listen in the background. Call shutdown() on the result to stop."""
        entity = AE(ae_title="NEUROSCANDX")
        entity.maximum_associations = 4
        entity.add_supported_context(Verification)
        entity.add_supported_context(MRImageStorage, SYNTAXES)
        handlers = [(evt.EVT_C_ECHO, self._on_echo), (evt.EVT_C_STORE, self._on_store)]
        server = entity.start_server((host, port), block=False, evt_handlers=handlers)
        logger.info("Waiting for MRI machines on %s, port %s", host, port)
        return server

    def _on_echo(self, event: evt.Event) -> int:
        """The connection test that every machine offers."""
        with Session(self.engine) as database:
            machine = find_machine(database, called_name(event))
            if machine is None:
                return NOT_ALLOWED
            machine.last_contact = now()
            database.commit()
        return SUCCESS

    def _on_store(self, event: evt.Event) -> int:
        try:
            with self.lock, Session(self.engine) as database:
                machine = find_machine(database, called_name(event))
                if machine is None:
                    return NOT_ALLOWED
                machine.last_contact = now()
                status = self.receive(database, machine, event.encoded_dataset())
                database.commit()
                return status
        except InvalidImageError:
            return UNREADABLE
        except Exception:
            # The machine gets a plain failure. The details go to the server log only.
            logger.exception("A scan from an MRI machine failed")
            return UNREADABLE

    def receive(self, database: Session, machine: Machine, data: bytes) -> int:
        """Analyze one slice and add it to its scan in the inbox. The caller commits."""
        header = read_header(data)
        scan = database.scalar(
            select(IncomingScan).where(
                IncomingScan.machine_id == machine.id, IncomingScan.study_id == header.study_id
            )
        )
        if scan is None:
            waiting = select(func.count()).where(IncomingScan.clinic_id == machine.clinic_id)
            if database.scalar(waiting) >= MAX_WAITING:
                logger.warning("The inbox of clinic %s is full", machine.clinic_id)
                return FULL
            scan = add_scan(database, machine, header)
        if header.slice_id in scan.slice_ids:
            return SUCCESS  # machines repeat a slice when a reply got lost
        if len(scan.slice_ids) >= MAX_SLICES:
            return FULL
        scan.slice_ids = [*scan.slice_ids, header.slice_id]
        scan.received_at = now()
        try:
            grey = read_upload(data).grey
        except InvalidImageError as error:
            # Normal for the slices above and below the head. Kept in case no slice works.
            scan.problem = str(error)
            return SUCCESS
        with self.slots:
            result = self.pipeline.run_pipeline(grey)
        has_tumor = result.label != "notumor"
        scan.analyzed += 1
        scan.tumor_slices += has_tumor
        rank = 1 + result.confidence if has_tumor else float(np.mean(grey > VISIBLE))
        if scan.label is None or rank > scan.rank:
            scan.rank, scan.file = rank, data
            scan.label, scan.confidence = result.label, result.confidence
        return SUCCESS


def called_name(event: evt.Event) -> str:
    return event.assoc.requestor.primitive.called_ae_title.strip()


def find_machine(database: Session, receiver_name: str) -> Machine | None:
    machine = database.scalar(select(Machine).where(Machine.receiver_name == receiver_name))
    if machine is None or machine.clinic.status != Status.APPROVED:
        logger.warning("Refused an unknown MRI machine")
        return None
    return machine


def add_scan(database: Session, machine: Machine, header) -> IncomingScan:
    details = header.details
    scan = IncomingScan(
        clinic_id=machine.clinic_id,
        machine_id=machine.id,
        machine_name=machine.name,
        study_id=header.study_id,
        patient_number=details.number,
        patient_name=details.name,
        body_part=details.body_part,
        scan_date=details.scan_date,
        slice_ids=[],
        analyzed=0,
        tumor_slices=0,
        rank=0,
        problem="",
    )
    database.add(scan)
    database.flush()
    # The log names the machine, never the patient.
    database.add(
        LogEntry(
            action=Action.SCAN_RECEIVED,
            detail=f"Scan {scan.id}",
            user_name=machine.name,
            role="machine",
            clinic_id=machine.clinic_id,
            clinic_name=machine.clinic.name,
        )
    )
    return scan
