"""The demo data: it fills the pages, is never added twice, and leaves nothing behind."""

from itertools import cycle

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.database import Base, Clinic, User
from scripts.demo_data import IMAGE_LIST, MAIL, add_demo_data, find_images, remove_demo_data
from tests.test_api import PASSWORD, add_person, log_in, make_client
from tests.test_patients import save


@pytest.fixture
def images(scan, tmp_path):
    path = tmp_path / "scan.png"
    path.write_bytes(scan)
    return {label: cycle([path]) for label in ("glioma", "meningioma", "notumor", "pituitary")}


def count_rows(client) -> dict[str, int]:
    with Session(client.app.state.engine) as database:
        tables = Base.metadata.sorted_tables
        return {t.name: database.scalar(select(func.count()).select_from(t)) for t in tables}


def fill(client, images) -> None:
    with Session(client.app.state.engine) as database:
        add_demo_data(database, client.app.state.pipeline, images, PASSWORD)


def test_demo_data_fills_the_pages_for_admin_and_clinic(images):
    with make_client(signed_in=False) as client:
        add_person(client, "Boss", role="admin")
        fill(client, images)
        log_in(client, "Boss")
        assert len(client.get("/admin/clinics").json()) == 3
        [*_, asha] = client.get("/patients").json()["patients"]
        assert (asha["name"], asha["reports"]) == ("Asha Sample", 3)
        report = client.get(f"/patients/{asha['id']}").json()["reports"][0]
        assert client.get(f"/reports/{report['id']}").content.startswith(b"%PDF")

        login = {"email": f"meera{MAIL}", "password": PASSWORD}
        assert client.post("/account/login", json=login).status_code == 200
        assert client.get("/patients").json()["total"] == 4
        assert len(client.get("/clinic/machines").json()["machines"]) == 1


def test_running_twice_adds_nothing_and_removing_keeps_everything_else(images):
    with make_client(signed_in=False) as client:
        add_person(client, "Boss", role="admin")
        log_in(client, "Boss")
        assert save(client).status_code == 201  # the admin's own patient
        before = count_rows(client)
        fill(client, images)
        filled = count_rows(client)
        fill(client, images)
        assert count_rows(client) == filled
        with Session(client.app.state.engine) as database:
            remove_demo_data(database)
        after = count_rows(client)
        assert client.get("/patients").json()["total"] == 1
    assert after == before


def test_removing_spares_real_accounts_and_patients(images):
    with make_client(signed_in=False) as client:
        add_person(client, "Boss", role="admin")
        add_person(client, "Real")
        fill(client, images)
        with Session(client.app.state.engine) as database:
            real = database.scalar(select(User).where(User.name == "Real"))
            real.clinic = database.scalar(select(Clinic))
            database.commit()
        log_in(client, "Boss")
        assert save(client, number="DEMO-900", name="My Patient").status_code == 201
        reports = client.get("/patients/9").json()["reports"]
        assert reports[0]["analyzed_by"] == "Demo script (radiologist)"
        with Session(client.app.state.engine) as database:
            remove_demo_data(database)
        assert [one["name"] for one in client.get("/patients").json()["patients"]] == ["My Patient"]
        assert log_in(client, "Real").json()["clinic"] is None


def test_only_validation_images_are_used():
    images = find_images(IMAGE_LIST, IMAGE_LIST.parent)
    assert set(images) == {"glioma", "meningioma", "notumor", "pituitary"}
    assert all("/train/" in path.as_posix() for paths in images.values() for path in paths)
