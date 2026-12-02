import argparse
from getpass import getpass

from sqlalchemy import func, select

from app.database import Base, SessionLocal, engine
from app.models import User
from app.security import hash_password


def create_admin() -> None:
    Base.metadata.create_all(bind=engine)
    username = input("Administrator username: ").strip()
    if len(username) < 3:
        raise SystemExit("Username must contain at least 3 characters")
    password = getpass("Password (minimum 12 characters): ")
    confirmation = getpass("Confirm password: ")
    if len(password) < 12:
        raise SystemExit("Password must contain at least 12 characters")
    if password != confirmation:
        raise SystemExit("Passwords do not match")
    with SessionLocal.begin() as db:
        exists = db.scalar(select(User).where(func.lower(User.username) == username.casefold()))
        if exists:
            raise SystemExit("That username already exists")
        db.add(User(username=username, password_hash=hash_password(password), role="administrator"))
    print("Administrator account created.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Pfleger platform administration")
    parser.add_argument("command", choices=["create-admin"])
    args = parser.parse_args()
    if args.command == "create-admin":
        create_admin()


if __name__ == "__main__":
    main()
