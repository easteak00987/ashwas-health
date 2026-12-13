"""Admin commands.

    uv run python -m app.admin create-admin --phone 01XXXXXXXXX --name "Full Name"

Creates the first admin (or promotes an existing account). The admin then signs in at /admin with a code
sent to that phone, and approves doctors there.
"""
import argparse

from fastapi import HTTPException
from sqlalchemy import select

from app import audit, config
from app.auth import normalize_phone
from app.db.models import User
from app.db.session import init_db, session


def create_admin(phone: str, name: str) -> User:
    init_db()
    with session() as s:
        user = s.scalar(select(User).where(User.phone == phone))
        if user:
            user.role, user.status = "admin", "approved"
            user.name = name or user.name
        else:
            user = User(role="admin", name=name, phone=phone, status="approved", is_sandbox=config.SANDBOX)
            s.add(user)
        audit.log(s, "system", f"admin account set up for {user.name}", actor="cli")
        s.commit()
        return user


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m app.admin")
    sub = parser.add_subparsers(dest="command", required=True)
    ca = sub.add_parser("create-admin", help="create the first admin account")
    ca.add_argument("--phone", required=True)
    ca.add_argument("--name", default="")
    args = parser.parse_args(argv)
    try:
        phone = normalize_phone(args.phone)
    except HTTPException as e:
        parser.error(e.detail)
    user = create_admin(phone, args.name.strip())
    print(f"Admin ready: {user.name or '(no name)'} ({phone[:3]}*****{phone[-3:]}). Sign in at /admin.")


if __name__ == "__main__":
    main()
