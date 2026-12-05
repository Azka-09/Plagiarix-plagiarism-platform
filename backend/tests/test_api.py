from app.models import Role
from tests.conftest import FIXTURES, auth_headers, wait_for


def upload(client, headers, names, analysis_type="document", title="Test"):
    files = [("files", (n.split("/")[-1], (FIXTURES / n).read_bytes())) for n in names]
    return client.post(
        "/api/submissions/upload", headers=headers, files=files, data={"title": title, "analysis_type": analysis_type}
    )


def test_register_login_me(client):
    r = client.post(
        "/api/auth/register", json={"email": "new@uni.edu", "full_name": "New User", "password": "Secret123"}
    )
    assert r.status_code == 201 and r.json()["user"]["role"] == "student"
    assert (
        client.post(
            "/api/auth/register", json={"email": "NEW@uni.edu", "full_name": "Dup", "password": "Secret123"}
        ).status_code
        == 409
    )
    token = client.post("/api/auth/login", json={"email": "new@uni.edu", "password": "Secret123"}).json()[
        "access_token"
    ]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["email"] == "new@uni.edu"


def test_weak_password_and_bad_login(client):
    r = client.post("/api/auth/register", json={"email": "weak@uni.edu", "full_name": "Weak", "password": "password"})
    assert r.status_code == 422 and "letters and numbers" in r.json()["detail"]
    assert client.post("/api/auth/login", json={"email": "nobody@uni.edu", "password": "x"}).status_code == 401


def test_endpoints_require_auth(client):
    for path in ("/api/submissions", "/api/dashboard", "/api/reports", "/api/admin/users"):
        assert client.get(path).status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer forged.token.value"}).status_code == 401


def test_upload_validation(client):
    h = auth_headers(client, "val@uni.edu")
    r = client.post(
        "/api/submissions/upload", headers=h, files=[("files", ("x.exe", b"MZ"))], data={"analysis_type": "document"}
    )
    assert r.status_code == 422 and "Unsupported" in r.json()["detail"]
    r = upload(client, h, ["code/python_original.py"], "document")
    assert r.status_code == 422 and "combined" in r.json()["detail"]
    r = client.post(
        "/api/submissions/upload",
        headers=h,
        data={"analysis_type": "document"},
        files=[("files", ("a.txt", b"same text here")), ("files", ("b.txt", b"same text here"))],
    )
    assert r.status_code == 422 and "duplicate" in r.json()["detail"]


def test_full_document_workflow_and_report(client):
    h = auth_headers(client, "flow@uni.edu")
    r = upload(client, h, ["documents/en_original.txt", "documents/en_copied.txt"], "document")
    assert r.status_code == 201
    sid = r.json()["submission"]["id"]
    assert client.post("/api/analysis/start", headers=h, json={"submission_id": sid}).status_code == 202
    status = wait_for(client, sid, h)
    assert status["status"] == "completed"
    assert {a["agent"]: a["status"] for a in status["agents"]} == {
        "supervisor": "completed",
        "document": "completed",
        "code": "skipped",
        "integrity": "completed",
    }

    results = client.get(f"/api/analysis/{sid}/results", headers=h).json()
    scores = [f["semantic_score"] for f in results["report"]["files"]]
    assert min(scores) > 80
    match = results["report"]["files"][0]["analysis"]["matches"][0]
    assert match["match_type"] == "exact" and match["source_text"]

    pdf = client.get(f"/api/reports/{results['report_id']}/download", headers=h)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")

    assert client.post("/api/analysis/start", headers=h, json={"submission_id": sid}).status_code == 409
    assert client.post(f"/api/analysis/{sid}/retry", headers=h).status_code == 202
    assert wait_for(client, sid, h)["status"] == "completed"


def test_code_workflow(client):
    h = auth_headers(client, "coder@uni.edu")
    sid = upload(client, h, ["code/python_original.py", "code/python_renamed.py"], "code").json()["submission"]["id"]
    client.post("/api/analysis/start", headers=h, json={"submission_id": sid})
    assert wait_for(client, sid, h)["status"] == "completed"
    files = client.get(f"/api/analysis/{sid}/results", headers=h).json()["report"]["files"]
    assert all(f["code_score"] > 85 for f in files)
    assert files[0]["similarity"]["sources"][0]["function_matches"]


def test_students_isolated_and_sources_redacted(client):
    owner = auth_headers(client, "owner@uni.edu")
    other = auth_headers(client, "other@uni.edu")
    teacher = auth_headers(client, "teacher@uni.edu", Role.TEACHER)
    first = upload(client, owner, ["documents/en_original.txt"], "document").json()["submission"]["id"]
    client.post("/api/analysis/start", headers=owner, json={"submission_id": first})
    wait_for(client, first, owner)

    assert client.get(f"/api/submissions/{first}", headers=other).status_code == 404
    assert client.get(f"/api/analysis/{first}/results", headers=other).status_code == 404
    assert client.get(f"/api/submissions/{first}", headers=teacher).status_code == 200

    second = upload(client, other, ["documents/en_copied.txt"], "document").json()["submission"]["id"]
    client.post("/api/analysis/start", headers=other, json={"submission_id": second})
    wait_for(client, second, other)
    student_view = client.get(f"/api/analysis/{second}/results", headers=other).json()
    matches = student_view["report"]["files"][0]["analysis"]["matches"]
    assert matches and all("hidden" in m["source_text"] for m in matches if m["source_label"] == "Another submission")
    teacher_view = client.get(f"/api/analysis/{second}/results", headers=teacher).json()
    assert "Artificial intelligence" in teacher_view["report"]["files"][0]["analysis"]["matches"][0]["source_text"]


def test_role_based_admin_access(client):
    student = auth_headers(client, "stud@uni.edu")
    teacher = auth_headers(client, "teach@uni.edu", Role.TEACHER)
    admin = auth_headers(client, "boss@uni.edu", Role.ADMIN)
    assert client.get("/api/admin/dashboard", headers=student).status_code == 403
    assert client.get("/api/admin/dashboard", headers=teacher).status_code == 200
    assert client.get("/api/admin/users", headers=teacher).status_code == 403
    users = client.get("/api/admin/users", headers=admin).json()
    assert users["total"] >= 3
    target = next(u for u in users["items"] if u["email"] == "stud@uni.edu")
    assert (
        client.patch(f"/api/admin/users/{target['id']}", headers=admin, json={"role": "teacher"}).json()["role"]
        == "teacher"
    )
    me = next(u for u in users["items"] if u["email"] == "boss@uni.edu")
    assert client.patch(f"/api/admin/users/{me['id']}", headers=admin, json={"role": "student"}).status_code == 400
    assert client.get("/api/admin/agents", headers=admin).json()["total"] > 0
    assert client.get("/api/admin/statistics", headers=admin).status_code == 200


def test_settings_and_datasets(client):
    admin = auth_headers(client, "boss@uni.edu", Role.ADMIN)
    settings = client.get("/api/admin/settings", headers=admin).json()["runtime"]
    settings["semantic_threshold"] = 0.8
    assert (
        client.put("/api/admin/settings", headers=admin, json=settings).json()["runtime"]["semantic_threshold"] == 0.8
    )
    bad = {**settings, "semantic_threshold": 5}
    assert client.put("/api/admin/settings", headers=admin, json=bad).status_code == 422

    files = [("files", ("ref.txt", (FIXTURES / "documents/en_unrelated.txt").read_bytes()))]
    ds = client.post(
        "/api/admin/datasets", headers=admin, files=files, data={"name": "Reference set", "source_type": "document"}
    ).json()
    assert ds["items"][0]["filename"] == "ref.txt"
    assert (
        client.patch(f"/api/admin/datasets/{ds['id']}", headers=admin, json={"is_active": False}).json()["is_active"]
        is False
    )
    assert client.delete(f"/api/admin/datasets/{ds['id']}", headers=admin).status_code == 204


def test_compare_endpoints(client):
    h = auth_headers(client, "cmp@uni.edu")
    sub = upload(client, h, ["documents/en_original.txt", "documents/en_copied.txt"], "document").json()["submission"]
    left, right = (f["id"] for f in sub["files"])
    doc = client.post("/api/compare/documents", headers=h, json={"left_id": left, "right_id": right}).json()
    assert doc["semantic_score"] > 80 and doc["matches"]

    code = upload(client, h, ["code/python_original.py", "code/java_original.java"], "code").json()["submission"]
    py, java = (f["id"] for f in code["files"])
    assert client.post("/api/compare/code", headers=h, json={"left_id": py, "right_id": java}).status_code == 422

    stranger = auth_headers(client, "stranger@uni.edu")
    assert (
        client.post("/api/compare/documents", headers=stranger, json={"left_id": left, "right_id": right}).status_code
        == 404
    )
    candidates = client.get("/api/compare/candidates?kind=document", headers=stranger).json()
    assert all(c["id"] not in (left, right) for c in candidates)


def test_history_pagination_and_delete(client):
    h = auth_headers(client, "hist@uni.edu")
    ids = [
        upload(client, h, [f"documents/{n}"], "document", title=f"T{n}").json()["submission"]["id"]
        for n in ("en_original.txt", "en_unrelated.txt", "ur_translation.txt")
    ]
    page = client.get("/api/submissions?page=1&page_size=2", headers=h).json()
    assert page["total"] == 3 and len(page["items"]) == 2
    assert client.get("/api/submissions?q=Tur_translation.txt", headers=h).json()["total"] == 1
    assert client.delete(f"/api/submissions/{ids[0]}", headers=h).status_code == 204
    assert client.get(f"/api/submissions/{ids[0]}", headers=h).status_code == 404


def test_dashboard_and_capabilities(client):
    h = auth_headers(client, "flow@uni.edu")
    dash = client.get("/api/dashboard", headers=h).json()
    assert dash["scope"] == "personal" and dash["totals"]["submissions"] >= 1
    caps = client.get("/api/system/capabilities", headers=h).json()
    assert {lang["code"] for lang in caps["languages"]} == {"en", "ur", "ps", "pa", "bal", "skr", "ar"}


def test_login_rate_limit(client, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "login_rate_limit_per_minute", 3)
    codes = [
        client.post("/api/auth/login", json={"email": "x@uni.edu", "password": "bad"}).status_code for _ in range(4)
    ]
    assert codes[-1] == 429
