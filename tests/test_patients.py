"""Patient records: saving, finding, who may see what. All patients are invented."""

import io
import json

import pytest
from pypdf import PdfReader
from sqlalchemy.orm import Session

from backend.database import Clinic, LogEntry, User
from tests.test_api import GLIOMA, add_person, log_in, make_client, send
from tests.test_dicom import make_dicom, make_pixels

DETAILS = {
    "number": "MRN-001",
    "name": "Asha Sample",
    "sex": "female",
    "age": 46,
    "weight_kg": 61.5,
    "conditions": "Pacemaker",
    "referred_by": "Dr Ravi Example",
    "scan_date": "2025-03-10",
}


def save(client, data=None, **changes):
    return client.post(
        "/patients/reports",
        files={"file": ("scan.dcm", data or make_dicom(), "application/dicom")},
        data={"details": json.dumps(DETAILS | changes)},
    )


def join_clinic(client, name: str, *people: str, manager: str = "") -> None:
    """Add people who work in the same clinic."""
    for person in people:
        add_person(client, person, "doctor")
    with Session(client.app.state.engine) as database:
        clinic = Clinic(name=name, registration_number=name, join_code=name, status="approved")
        for user in database.query(User).filter(User.name.in_(people)):
            user.clinic = clinic
            user.manages_clinic = user.name == manager
        database.commit()


def test_predict_returns_the_details_of_a_dicom_file(scan):
    with make_client() as client:
        details = send(client, make_dicom()).json()["details"]
        assert send(client, scan).json()["details"] is None
    assert details == DETAILS | {
        "conditions": "Pacemaker; Headaches since 2023",
        "body_part": "Brain",
    }


def test_history_grows_and_old_reports_can_be_opened():
    with make_client(GLIOMA) as client:
        first = save(client, scan_date="2023-01-05", age=44)
        second = save(client)
        assert first.status_code == second.status_code == 201
        assert first.json()["earlier"] == []
        earlier = second.json()["earlier"]
        assert [report["exam_date"] for report in earlier] == ["2023-01-05"]
        assert earlier[0]["label"] == "glioma"

        patient = client.get(f"/patients/{second.json()['patient_id']}").json()
        assert [report["exam_date"] for report in patient["reports"]] == [
            "2025-03-10",
            "2023-01-05",
        ]
        assert [report["age"] for report in patient["reports"]] == [46, 44]
        assert patient["reports"][0]["analyzed_by"] == "Reader (radiologist)"
        assert patient["reports"][0]["body_part"] == "Brain"

        pdf = client.get(f"/reports/{first.json()['report_id']}")
        assert pdf.content.startswith(b"%PDF") and pdf.headers["cache-control"] == "no-store"
        assert pdf.content == client.get(f"/reports/{first.json()['report_id']}").content


def test_a_scan_added_late_only_mentions_scans_before_it():
    with make_client() as client:
        save(client)
        assert save(client, scan_date="2020-01-01").json()["earlier"] == []


def test_same_file_is_not_saved_twice():
    data = make_dicom()
    with make_client() as client:
        assert save(client, data).status_code == 201
        again = save(client, data)
        assert again.status_code == 409 and "already saved" in again.json()["detail"]


def test_a_number_never_mixes_two_people():
    with make_client() as client:
        save(client)
        assert save(client, name="asha  sample").status_code == 201
        reply = save(client, name="Someone Else")
        assert reply.status_code == 409 and "belongs to Asha Sample" in reply.json()["detail"]


def test_search_finds_names_and_numbers():
    with make_client() as client:
        save(client)
        save(client, number="A%7", name="शोयल Sample")
        found = [
            [
                line["number"]
                for line in client.get("/patients", params={"search": s}).json()["patients"]
            ]
            for s in ("", "asha", "शोयल", "%", "nobody")
        ]
        line = client.get("/patients", params={"search": "asha"}).json()["patients"][0]
    assert found == [["A%7", "MRN-001"], ["MRN-001"], ["A%7"], ["A%7"], []]
    assert (line["reports"], line["last_exam"], line["last_label"]) == (1, "2025-03-10", "glioma")


@pytest.mark.parametrize(
    "changes",
    [
        {"number": " "},
        {"name": ""},
        {"age": 130},
        {"weight_kg": -1},
        {"scan_date": "2999-01-01"},
        {"sex": "x"},
        {"conditions": "x" * 501},
    ],
)
def test_wrong_details_are_refused(changes):
    with make_client() as client:
        reply = save(client, **changes)
        assert reply.status_code == 400
        assert next(iter(changes)).replace("_", " ") in reply.json()["detail"]
        assert client.get("/patients").json()["total"] == 0


def test_an_unusable_scan_leaves_no_patient_behind():
    with make_client() as client:
        assert save(client, make_dicom(make_pixels() * 0)).status_code == 400
        assert client.get("/patients").json()["total"] == 0


def test_clinics_share_patients_inside_but_not_outside():
    with make_client(signed_in=False) as client:
        join_clinic(client, "North", "Ann", "Bob", manager="Ann")
        join_clinic(client, "South", "Cid", manager="Cid")
        add_person(client, "Root", role="admin")
        log_in(client, "Bob")
        saved = save(client).json()
        patient, report = f"/patients/{saved['patient_id']}", f"/reports/{saved['report_id']}"
        assert client.post(f"{patient}/delete").status_code == 403  # not the manager

        for outsider in ("Cid", "Root"):
            log_in(client, outsider)
            assert client.get("/patients").json()["total"] == 0
            assert client.get(patient).status_code == 404
            assert client.get(report).status_code == 404
            assert client.post(f"{patient}/delete").status_code == 404
        # The same number in another clinic is another person.
        assert save(client, name="Another Person").status_code == 201

        log_in(client, "Ann")
        assert client.get(patient).json()["can_delete"] is True
        assert client.get(report).status_code == 200
        assert client.post(f"{patient}/delete").status_code == 204
        assert client.get(patient).status_code == client.get(report).status_code == 404


def test_students_strangers_and_waiting_people_are_refused():
    with make_client(signed_in=False) as client:
        assert client.get("/patients").status_code == 401
        assert save(client).status_code == 401
        add_person(client, "Stu", role="student")
        add_person(client, "New", status="pending")
        for name in ("Stu", "New"):
            log_in(client, name)
            replies = [client.get("/patients"), client.get("/patients/1"), client.get("/reports/1")]
            assert {reply.status_code for reply in [*replies, save(client)]} == {403}


def test_usage_log_never_names_a_patient():
    with make_client() as client:
        saved = save(client).json()
        client.get(f"/patients/{saved['patient_id']}")
        client.get(f"/reports/{saved['report_id']}")
        client.post(f"/patients/{saved['patient_id']}/delete")
        with Session(client.app.state.engine) as database:
            entries = [(entry.action, entry.detail) for entry in database.query(LogEntry)]
    text = str(entries)
    for part in ("saved a patient report", "opened a patient report", "deleted a patient record"):
        assert part in text
    assert "Asha" not in text and "MRN" not in text


def test_report_text_names_patient_doctors_and_earlier_result():
    with make_client() as client:
        save(client, scan_date="2023-01-05")
        report = client.get(f"/reports/{save(client).json()['report_id']}").content
    text = " ".join(page.extract_text() for page in PdfReader(io.BytesIO(report)).pages)
    for part in ("Asha Sample", "MRN-001", "46 years", "61.5 kg", "Dr Ravi Example", "Pacemaker"):
        assert part in text
    assert "Reader (radiologist)" in text and "05 Jan 2023: Glioma" in text
    assert "not confirmed diagnoses" in text and "not a diagnostic tool" in text
