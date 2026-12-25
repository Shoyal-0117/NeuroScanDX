"""Accounts, approval, clinics, the usage log and the PDF: who may do what, and what is stored."""

import io
import re
from datetime import timedelta

import numpy as np
import pytest
from PIL import Image
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from backend.database import Clinic, LogEntry, Login, User, now
from backend.schemas.prediction import format_probability
from backend.services.access import COOKIE
from backend.services.passwords import hash_password, password_matches
from scripts.create_admin import create_admin
from tests.test_api import NO_TUMOR, PASSWORD, add_person, log_in, make_client, scan, send

__all__ = ["scan"]  # a fixture from the API tests


def sign_up(client, name="Asha", **changes):
    form = {
        "name": name,
        "email": f"{name}@Example.com",
        "password": PASSWORD,
        "role": "student",
        "id_number": "COLLEGE-22",
        "institution": "Demo College",
    }
    return client.post("/account/signup", json=form | changes)


def review(client, kind, number, status="approved"):
    return client.post(f"/admin/{kind}/{number}/review", json={"status": status})


@pytest.fixture
def client():
    with make_client(signed_in=False) as client:
        yield client


@pytest.fixture
def admin(client):
    add_person(client, "Boss", role="admin")
    return client


def test_password_is_salted_and_checked():
    first, second = hash_password(PASSWORD), hash_password(PASSWORD)
    assert first != second and PASSWORD not in first
    assert password_matches(PASSWORD, first)
    assert not password_matches("wrong", first)
    assert not password_matches(PASSWORD, None)


def test_nothing_works_without_a_login(client, scan):
    assert send(client, scan).status_code == 401
    for path in ("/account/me", "/history", "/clinic", "/clinic/log"):
        assert client.get(path).status_code == 401
    for path in ("/admin/users", "/admin/clinics", "/admin/log"):
        assert client.get(path).status_code == 401
    assert client.post("/report", files={"file": scan}).status_code == 401
    assert review(client, "users", 1).status_code == 401


def test_new_account_waits_until_an_admin_approves_it(admin, scan):
    reply = sign_up(admin)
    assert reply.status_code == 201
    assert reply.json()["status"] == "pending"
    assert reply.json()["email"] == "asha@example.com"
    assert "password" not in reply.text
    assert send(admin, scan).status_code == 403

    log_in(admin, "Boss")
    assert review(admin, "users", reply.json()["id"]).json()["can_analyze"]
    log_in(admin, "Asha")
    assert send(admin, scan).status_code == 200

    log_in(admin, "Boss")
    review(admin, "users", reply.json()["id"], "rejected")
    log_in(admin, "Asha")
    assert send(admin, scan).status_code == 403


def test_nobody_can_sign_up_as_admin_or_approve_themselves(admin):
    assert sign_up(admin, role="admin").status_code == 400
    account = sign_up(admin, status="approved", can_analyze=True).json()
    assert account["status"] == "pending"
    assert review(admin, "users", account["id"]).status_code == 403
    assert admin.get("/admin/users").status_code == 403
    assert admin.get("/clinic").status_code == 403


def test_bad_forms_are_refused_without_repeating_the_password(client):
    reply = sign_up(client, password="tooshort")
    assert reply.status_code == 400
    assert "password" in reply.json()["detail"] and "tooshort" not in reply.text
    assert sign_up(client, email="not an email").status_code == 400
    assert sign_up(client).status_code == 201
    assert sign_up(client).status_code == 409


def test_login_errors_do_not_reveal_which_part_is_wrong(admin):
    wrong_password = log_in(admin, "Boss", "wrong password")
    unknown_email = log_in(admin, "Nobody")
    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()


def test_password_guessing_is_slowed_down(admin):
    codes = [log_in(admin, "Boss", f"guess number {n}").status_code for n in range(11)]
    assert codes == [401] * 10 + [429]


def test_login_cookie_is_protected_and_logout_ends_it(admin):
    header = log_in(admin, "Boss").headers["set-cookie"].lower()
    assert "httponly" in header and "samesite=lax" in header and "secure" not in header
    token = admin.cookies[COOKIE]
    with Session(admin.app.state.engine) as database:
        assert database.scalar(select(Login)).token_hash != token

    assert admin.post("/account/logout").status_code == 204
    admin.cookies.set(COOKIE, token)  # a copied cookie must be dead too
    assert admin.get("/account/me").status_code == 401


def test_cookie_needs_https_when_hosted():
    with make_client(secure_cookies=True) as client:
        assert "secure" in log_in(client, "Reader").headers["set-cookie"].lower()


def test_login_expires(admin):
    log_in(admin, "Boss")
    with Session(admin.app.state.engine) as database:
        database.execute(update(Login).values(expires_at=now() - timedelta(seconds=1)))
        database.commit()
    assert admin.get("/account/me").status_code == 401


def test_clinic_from_registration_to_its_own_log(admin, scan):
    new_clinic = {"name": "Demo Clinic", "registration_number": "CL-77"}
    manager = sign_up(admin, "Meera", role="doctor", new_clinic=new_clinic).json()
    assert manager["manages_clinic"]
    log_in(admin, "Boss")
    review(admin, "users", manager["id"])
    log_in(admin, "Meera")
    # The person is approved, but the clinic is not yet.
    assert send(admin, scan).status_code == 403
    assert admin.get("/clinic").status_code == 403

    log_in(admin, "Boss")
    clinic = admin.get("/admin/clinics").json()[0]
    assert clinic["registered_by"] == "Meera"
    clinic_id = clinic["id"]
    review(admin, "clinics", clinic_id)
    log_in(admin, "Meera")
    code = admin.get("/clinic").json()["join_code"]

    member = sign_up(admin, "Ravi", role="radiologist", clinic_code=code.lower()).json()
    assert member["clinic"]["name"] == "Demo Clinic" and not member["manages_clinic"]
    assert admin.get("/clinic").status_code == 403  # Ravi is not the manager
    add_person(admin, "Outsider")
    log_in(admin, "Boss")
    review(admin, "users", member["id"])
    for name in ("Ravi", "Outsider"):
        log_in(admin, name)
        assert send(admin, scan).status_code == 200

    log_in(admin, "Meera")
    assert {person["name"] for person in admin.get("/clinic").json()["members"]} == {
        "Meera",
        "Ravi",
    }
    lines = admin.get("/clinic/log").json()["lines"]
    assert "analyzed a scan" in {line["action"] for line in lines if line["user_name"] == "Ravi"}
    assert "Outsider" not in {line["user_name"] for line in lines}


def test_wrong_or_unapproved_clinic_code_is_refused(client):
    new_clinic = {"name": "Demo Clinic", "registration_number": "CL-77"}
    sign_up(client, "Meera", new_clinic=new_clinic)
    with Session(client.app.state.engine) as database:
        code = database.scalar(select(Clinic)).join_code
    assert sign_up(client, "Ravi", clinic_code=code).status_code == 400
    assert sign_up(client, "Ravi", clinic_code="WRONG").status_code == 400
    both = {"clinic_code": code, "new_clinic": new_clinic | {"registration_number": "CL-78"}}
    assert sign_up(client, "Ravi", **both).status_code == 400


def test_log_shows_who_and_when_but_stores_no_scan_or_file_name(scan):
    with make_client() as client:
        file = {"file": ("Patient Kumar.png", scan, "image/png")}
        assert client.post("/predict", files=file).status_code == 200
        assert send(client, b"bad").status_code == 400
        page = client.get("/history").json()
        with client.app.state.engine.connect() as connection:
            tables = connection.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))
            stored = "".join(
                str(connection.execute(text(f"SELECT * FROM {name}")).all()) for (name,) in tables
            )
    actions = [line["action"] for line in page["lines"]]
    assert actions == ["analysis failed", "analyzed a scan", "logged in"]
    assert page["total"] == 3
    assert re.fullmatch(r"Glioma, \d+\.\d%", page["lines"][1]["detail"])
    assert page["lines"][1]["time"].endswith("Z")
    assert "Kumar" not in stored


def test_history_holds_only_your_own_lines(admin, scan):
    add_person(admin, "Reader")
    log_in(admin, "Reader")
    send(admin, scan)
    log_in(admin, "Boss")
    assert {line["user_name"] for line in admin.get("/history").json()["lines"]} == {"Boss"}
    assert {line["user_name"] for line in admin.get("/admin/log").json()["lines"]} == {
        "Boss",
        "Reader",
    }


def test_log_comes_in_pages(admin):
    log_in(admin, "Boss")
    with Session(admin.app.state.engine) as database:
        database.add_all([LogEntry(action="logged in", detail=str(n)) for n in range(60)])
        database.commit()
    first, second = (admin.get("/admin/log", params={"page": n}).json() for n in (1, 2))
    assert first["total"] == second["total"] == 61
    assert (len(first["lines"]), len(second["lines"])) == (50, 11)
    assert admin.get("/admin/log", params={"page": 0}).status_code == 400


def test_admin_reviews_are_logged_and_admins_cannot_lock_themselves_out(admin):
    account = sign_up(admin).json()
    log_in(admin, "Boss")
    review(admin, "users", account["id"])
    assert admin.get("/admin/log").json()["lines"][0]["detail"] == "Asha (student): approved"
    own_id = admin.get("/account/me").json()["id"]
    assert review(admin, "users", own_id, "rejected").status_code == 400
    assert review(admin, "users", 999).status_code == 404
    assert review(admin, "clinics", 999).status_code == 404


def test_create_admin_uses_the_sign_up_rules(client):
    with Session(client.app.state.engine) as database:
        create_admin(database, "Owner", "Owner@example.com", PASSWORD)
        with pytest.raises(ValueError, match="already exists"):
            create_admin(database, "Owner", "owner@example.com", PASSWORD)
        with pytest.raises(ValueError):
            create_admin(database, "Other", "other@example.com", "short")
        assert len(database.scalars(select(User)).all()) == 1
    assert log_in(client, "Owner").json()["role"] == "admin"


@pytest.mark.parametrize("logits", ([4.0, 0, 0, 0], NO_TUMOR))
def test_pdf_summary(scan, logits):
    with make_client(logits) as client:
        reply = client.post("/report", files={"file": ("a.png", scan, "image/png")})
        assert client.get("/history").json()["lines"][0]["action"] == "downloaded a PDF"
    assert reply.status_code == 200
    assert reply.headers["content-type"] == "application/pdf"
    assert "attachment" in reply.headers["content-disposition"]
    assert reply.content.startswith(b"%PDF")


def test_confidence_is_never_shown_as_certain():
    assert format_probability(0.996) == "99.6%"
    assert format_probability(0.99996) == "over 99.9%"
    assert format_probability(1.0) == "over 99.9%"


def test_pdf_works_for_names_and_shapes_the_font_does_not_expect():
    tall = np.zeros((900, 200), dtype=np.uint8)
    tall[200:700, 40:160] = 120
    buffer = io.BytesIO()
    Image.fromarray(tall).save(buffer, "PNG")
    with make_client(signed_in=False) as client:
        add_person(client, "Reader")
        with Session(client.app.state.engine) as database:
            database.scalar(select(User)).name = "शोयल"
            database.commit()
        log_in(client, "Reader")
        reply = client.post("/report", files={"file": ("a.png", buffer.getvalue(), "image/png")})
    assert reply.status_code == 200
