"""Load the labelled sample fixtures as two reference datasets (documents and code) for demos."""

import argparse

from sqlalchemy import select

from app.analysis.extraction import extract
from app.core.config import PROJECT_ROOT
from app.database.session import SessionLocal
from app.models import DatasetSource, Role, User
from app.services import ingest

DATA = PROJECT_ROOT / "data" / "test_datasets"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--admin-email", required=True, help="Existing admin who will own the datasets")
    args = parser.parse_args()
    with SessionLocal() as db:
        admin = db.scalar(select(User).where(User.email == args.admin_email.lower(), User.role == Role.ADMIN))
        if admin is None:
            raise SystemExit("Admin not found. Create one with: python -m scripts.create_admin --email ...")
        for kind, folder, name in (
            ("document", "documents", "Sample multilingual documents"),
            ("code", "code", "Sample code files"),
        ):
            if db.scalar(select(DatasetSource).where(DatasetSource.name == name)):
                print(f"'{name}' already exists; skipping")
                continue
            files = [(p.name, p.read_bytes()) for p in sorted((DATA / folder).iterdir()) if p.is_file()]
            extracted = [(extract(n, data), data) for n, data in files]
            dataset = DatasetSource(
                name=name,
                source_type=kind,
                created_by=admin.id,
                description="Synthetic fixtures for demonstration (not real student work).",
            )
            db.add(dataset)
            db.flush()
            ingest.store_batch(db, extracted, admin.id, dataset_source_id=dataset.id)
            db.commit()
            print(f"Created '{name}' with {len(extracted)} files")


if __name__ == "__main__":
    main()
