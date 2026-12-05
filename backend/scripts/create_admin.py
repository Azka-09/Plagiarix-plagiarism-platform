"""Create or promote an administrator account.

Usage:  python -m scripts.create_admin --email admin@example.edu --name "Admin"
The password is read from --password, the ADMIN_PASSWORD variable, or an interactive prompt.
"""

import argparse
import getpass
import os
import sys

from sqlalchemy import func, select

from app.core.security import hash_password
from app.database.session import SessionLocal
from app.models import Role, User


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", default="Administrator")
    parser.add_argument("--password")
    args = parser.parse_args()

    password = args.password or os.environ.get("ADMIN_PASSWORD") or getpass.getpass("Admin password: ")
    if len(password) < 8:
        print("Password must be at least 8 characters.", file=sys.stderr)
        return 1

    with SessionLocal() as db:
        user = db.scalar(select(User).where(func.lower(User.email) == args.email.lower()))
        if user:
            user.role, user.is_active, user.password_hash = Role.ADMIN, True, hash_password(password)
            action = "promoted"
        else:
            db.add(
                User(
                    email=args.email.lower(),
                    full_name=args.name,
                    password_hash=hash_password(password),
                    role=Role.ADMIN,
                )
            )
            action = "created"
        db.commit()
    print(f"Administrator {args.email} {action}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
