"""Scans that arrive straight from an MRI machine. A small simulated machine sends them."""

import io
import json
import socket
from contextlib import contextmanager

import numpy as np
import pytest
from PIL import Image
from pypdf import PdfReader

from backend.services.receiver import FULL, NOT_ALLOWED, SUCCESS
from backend.services.simulator import make_scan, send
from tests.test_api import GLIOMA, NO_TUMOR, add_person, log_in, make_client
from tests.test_dicom import make_dicom
from tests.test_patients import DETAILS, join_clinic

HOST = "127.0.0.1"


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind((HOST, 0))
        return probe.getsockname()[1]


def picture(size: int = 60) -> np.ndarray:
    grey = np.zeros((180, 240), dtype=np.uint8)
    grey[90 - size : 90 + size, 60:180] = 90
    grey[80:100, 100:140] = 240
    return grey


@contextmanager
def make_hospital(logits=GLIOMA, **settings):
    """An app that listens for machines, a clinic with a manager and a doctor, and one machine."""
    port = free_port()
    with make_client(logits, signed_in=False, dicom_port=port, **settings) as client:
        join_clinic(client, "North", "Ann", "Bob", manager="Ann")
        log_in(client, "Ann")
        machine = client.post("/clinic/machines", json={"name": "Scanner 1"}).json()
        yield client, machine, port


def test_a_scan_becomes_one_line_in_the_inbox():
    with make_hospital() as (client, machine, port):
        blank = np.zeros((180, 240), dtype=np.uint8)
        slices = make_scan([blank, picture(), picture(50)], "MRN-9", "Asha Sample")
        assert send(slices, machine["receiver_name"], HOST, port) == [SUCCESS] * 3
        log_in(client, "Bob")
        [scan] = client.get("/incoming").json()
    assert (scan["patient_name"], scan["patient_number"]) == ("Asha Sample", "MRN-9")
    assert (scan["body_part"], scan["machine_name"]) == ("Brain", "Scanner 1")
    assert (scan["slices"], scan["analyzed"], scan["tumor_slices"]) == (3, 2, 2)
    assert scan["label"] == "glioma"


def test_repeated_slices_count_once_and_later_ones_join_the_scan():
    with make_hospital() as (client, machine, port):
        slices = make_scan([picture(), picture(50)], "MRN-9", "Asha Sample")
        send(slices[:1], machine["receiver_name"], HOST, port)
        send(slices, machine["receiver_name"], HOST, port)
        [scan] = client.get("/incoming").json()
    assert scan["slices"] == 2


def test_without_a_tumor_the_slice_with_most_brain_is_kept():
    with make_hospital(NO_TUMOR) as (client, machine, port):
        slices = make_scan([picture(30), picture(60), picture(40)], "MRN-9", "Asha Sample")
        send(slices, machine["receiver_name"], HOST, port)
        [scan] = client.get("/incoming").json()
        kept = client.get(f"/incoming/{scan['id']}/file").content
    assert scan["label"] == "notumor" and scan["tumor_slices"] == 0
    assert str(slices[1].SOPInstanceUID).encode() in kept


def test_another_body_part_is_named_but_not_analyzed():
    with make_hospital() as (client, machine, port):
        [knee] = make_scan([picture()], "MRN-9", "Asha Sample")
        knee.BodyPartExamined = "KNEE"
        send([knee], machine["receiver_name"], HOST, port)
        [scan] = client.get("/incoming").json()
        assert client.get(f"/incoming/{scan['id']}/file").status_code == 404
    assert scan["body_part"] == "Knee" and scan["label"] is None
    assert "only knows brains" in scan["problem"]


def test_unknown_machines_are_refused():
    with make_hospital() as (client, machine, port):
        slices = make_scan([picture()], "MRN-9", "Asha Sample")
        assert send(slices, "NSDX_WRONG", HOST, port) == [NOT_ALLOWED]
        assert send([], "NSDX_WRONG", HOST, port) == [NOT_ALLOWED]
        assert send([], machine["receiver_name"], HOST, port) == [SUCCESS]
        assert client.get("/clinic/machines").json()["machines"][0]["last_contact"]

        client.post(f"/clinic/machines/{machine['id']}/delete")
        assert send(slices, machine["receiver_name"], HOST, port) == [NOT_ALLOWED]
        assert client.get("/incoming").json() == []


def test_the_test_button_sends_a_scan_through_the_receiver(tmp_path):
    for number in (1, 2):
        Image.fromarray(picture()).save(tmp_path / f"{number}.png")
    with make_hospital(demo_scan_folder=tmp_path) as (client, machine, _):
        assert client.get("/clinic/machines").json()["can_test"] is True
        test = f"/clinic/machines/{machine['id']}/test"
        assert client.post(test).status_code == 204
        [scan] = client.get("/incoming").json()
        assert (scan["patient_name"], scan["slices"]) == ("Demo Patient", 2)
        log_in(client, "Bob")
        assert client.post(test).status_code == 403


def test_no_test_button_without_pictures(tmp_path):
    with make_hospital(demo_scan_folder=tmp_path / "missing") as (client, machine, _):
        assert client.get("/clinic/machines").json()["can_test"] is False
        assert client.post(f"/clinic/machines/{machine['id']}/test").status_code == 400


def test_removing_a_machine_keeps_its_waiting_scans():
    with make_hospital() as (client, machine, port):
        send(make_scan([picture()], "1", "Asha Sample"), machine["receiver_name"], HOST, port)
        assert client.post(f"/clinic/machines/{machine['id']}/delete").status_code == 204
        assert client.get("/incoming").json()[0]["machine_name"] == "Scanner 1"


def test_a_full_inbox_refuses_new_scans(monkeypatch):
    monkeypatch.setattr("backend.services.receiver.MAX_WAITING", 1)
    with make_hospital() as (client, machine, port):
        to = (machine["receiver_name"], HOST, port)
        assert send(make_scan([picture()], "1", "Asha Sample"), *to) == [SUCCESS]
        assert send(make_scan([picture()], "2", "Ravi Sample"), *to) == [FULL]


def test_saving_moves_the_scan_from_the_inbox_to_the_record():
    with make_hospital() as (client, machine, port):
        slices = make_scan([picture(), picture(50)], "MRN-001", "Asha Sample")
        send(slices, machine["receiver_name"], HOST, port)
        log_in(client, "Bob")
        [scan] = client.get("/incoming").json()
        data = client.get(f"/incoming/{scan['id']}/file").content

        def save(content):
            return client.post(
                "/patients/reports",
                files={"file": ("scan.dcm", content, "application/dicom")},
                data={"details": json.dumps(DETAILS), "incoming_id": scan["id"]},
            )

        stale = save(make_dicom())
        assert stale.status_code == 409 and "More slices" in stale.json()["detail"]
        reply = save(data)
        assert reply.status_code == 201
        assert client.get("/incoming").json() == []
        report = client.get(f"/reports/{reply.json()['report_id']}").content
    text = " ".join(PdfReader(io.BytesIO(report)).pages[0].extract_text().split())
    assert "Scanner 1. This is 1 of 2 slices. The model could use 2, and called 2" in text
    assert "Bob (doctor)" in text


def test_only_the_own_clinic_sees_machines_and_scans():
    with make_hospital() as (client, machine, port):
        send(make_scan([picture()], "1", "Asha Sample"), machine["receiver_name"], HOST, port)
        [scan] = client.get("/incoming").json()
        path = f"/incoming/{scan['id']}"
        join_clinic(client, "South", "Cid", manager="Cid")
        add_person(client, "Solo")
        add_person(client, "Stu", role="student")
        for name, status in (("Cid", 404), ("Solo", 404), ("Stu", 403)):
            log_in(client, name)
            assert client.get("/incoming").json() == [] or status == 403
            assert client.get(f"{path}/file").status_code == status
            assert client.post(f"{path}/delete").status_code == status
        log_in(client, "Cid")
        assert client.get("/clinic/machines").json()["machines"] == []
        assert client.post(f"/clinic/machines/{machine['id']}/delete").status_code == 404

        log_in(client, "Bob")
        assert client.get("/clinic/machines").status_code == 403
        assert client.post(f"{path}/delete").status_code == 204
        log_in(client, "Ann")
        log = client.get("/clinic/log").json()["lines"]
    received = next(line for line in log if line["action"] == "sent a scan")
    assert received["user_name"] == "Scanner 1"
    assert "Asha" not in json.dumps(log)


@pytest.mark.parametrize("path", ["/incoming", "/clinic/machines"])
def test_strangers_are_refused(path):
    with make_client(signed_in=False) as client:
        assert client.get(path).status_code == 401


def test_receiving_is_off_by_default():
    with make_client(signed_in=False) as client:
        join_clinic(client, "North", "Ann", manager="Ann")
        log_in(client, "Ann")
        assert client.get("/clinic/machines").json() == {
            "port": None,
            "can_test": False,
            "machines": [],
        }
