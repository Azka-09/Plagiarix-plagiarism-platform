"""Test configuration. Uses TEST_DATABASE_URL (PostgreSQL recommended) or a temporary SQLite file.

The lexical engine is forced so tests never download models; semantic/cross-lingual logic is
exercised with a deterministic test encoder (see ``ConceptEncoder``).
"""

import os
import sys
import tempfile
import time
from pathlib import Path

_tmp = Path(tempfile.mkdtemp(prefix="mpd-tests-"))
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", f"sqlite:///{_tmp / 'test.db'}")
os.environ["EMBEDDING_BACKEND"] = "lexical"
os.environ["UPLOAD_DIRECTORY"] = str(_tmp / "uploads")
os.environ["REPORT_DIRECTORY"] = str(_tmp / "reports")
os.environ["CACHE_DIRECTORY"] = str(_tmp / "cache")
os.environ["OPENAI_API_KEY"] = ""
os.environ["JWT_SECRET"] = "test-secret-key-that-is-long-enough-1234"
os.environ["LOGIN_RATE_LIMIT_PER_MINUTE"] = "1000"
os.environ["UPLOAD_RATE_LIMIT_PER_MINUTE"] = "1000"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import PROJECT_ROOT  # noqa: E402
from app.core.rate_limit import limiter  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.database.session import Base, SessionLocal, engine  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import Role, User  # noqa: E402

FIXTURES = PROJECT_ROOT / "data" / "test_datasets"


def fixture_text(relative: str) -> str:
    return (FIXTURES / relative).read_text(encoding="utf-8")


class ConceptEncoder:
    """TEST DOUBLE for a multilingual embedding model.

    Maps words from a small hand-written English/Urdu lexicon onto shared concept dimensions,
    so translated sentences receive similar vectors. It exists only to test the pipeline logic
    (classification, scoring, reliability flags); it says nothing about real model quality.
    """

    name = "test-concept-encoder"
    kind = "transformer"
    cross_lingual = True
    threshold = 0.6

    LEXICON = {
        "artificial": 0,
        "مصنوعی": 0,
        "intelligence": 1,
        "ذہانت": 1,
        "education": 2,
        "تعلیم": 2,
        "modern": 3,
        "جدید": 3,
        "students": 4,
        "طلبہ": 4,
        "teachers": 5,
        "اساتذہ": 5,
        "data": 6,
        "ڈیٹا": 6,
        "schools": 7,
        "اسکولوں": 7,
        "support": 8,
        "مدد": 8,
        "cricket": 9,
        "کرکٹ": 9,
        "rivers": 10,
        "floods": 11,
    }

    def encode(self, texts):
        vectors = np.zeros((len(texts), 16), dtype=np.float32)
        for i, text in enumerate(texts):
            for word in text.lower().replace(".", " ").replace("۔", " ").split():
                if word in self.LEXICON:
                    vectors[i, self.LEXICON[word]] += 1
            vectors[i, 15] += 0.05
            vectors[i] /= np.linalg.norm(vectors[i])
        return vectors


@pytest.fixture(scope="session", autouse=True)
def database():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture()
def client():
    limiter.reset()
    with TestClient(create_app(warm_models=False)) as c:
        yield c


def make_user(email: str, role: Role = Role.STUDENT, password: str = "Password123") -> User:
    with SessionLocal() as db:
        user = db.query(User).filter_by(email=email).first()
        if not user:
            user = User(
                email=email, full_name=email.split("@")[0].title(), password_hash=hash_password(password), role=role
            )
            db.add(user)
            db.commit()
        return user


def auth_headers(client: TestClient, email: str, role: Role = Role.STUDENT, password: str = "Password123") -> dict:
    make_user(email, role, password)
    token = client.post("/api/auth/login", json={"email": email, "password": password}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def wait_for(client: TestClient, submission_id: int, headers: dict, timeout: float = 60) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        status = client.get(f"/api/analysis/{submission_id}/status", headers=headers).json()
        if status["status"] in ("completed", "failed"):
            return status
        time.sleep(0.3)
    raise TimeoutError("analysis did not finish")
