"""Command line.

    python -m slt_chat_api                         start the API on port 8000
    python -m slt_chat_api create-admin EMAIL      create the first admin (asks for the password)
    python -m slt_chat_api load-file PATH          load a document into the knowledge base
"""

import argparse
import asyncio
import getpass
import os
import sys
from pathlib import Path


def run_server() -> None:
    import uvicorn

    uvicorn.run(
        "slt_chat_api.main:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
        access_log=False,  # main.py logs requests without the query string
        proxy_headers=True,
        forwarded_allow_ips="*",
    )


def create_admin(email: str) -> None:
    from sqlalchemy import select

    from .db import SessionLocal, init_db
    from .models import User
    from .security import hash_password

    password = os.getenv("ADMIN_PASSWORD") or getpass.getpass("Password (10 to 72 characters): ")
    if not 10 <= len(password) <= 72:
        sys.exit("The password must have 10 to 72 characters.")
    init_db()
    with SessionLocal() as db, db.begin():
        if db.scalar(select(User).where(User.email == email.lower())):
            sys.exit(f"{email} already has an account.")
        db.add(User(email=email.lower(), full_name="Admin", role="admin", password_hash=hash_password(password)))
    print(f"Created the admin account {email}.")


def load_file(path: str) -> None:
    from .db import SessionLocal, in_thread, init_db
    from .ingest import read_file, save_document
    from .models import Document

    init_db()
    file = Path(path)
    file_type, text = read_file(file.name, file.read_bytes())

    async def go() -> None:
        def create() -> int:
            with SessionLocal() as db, db.begin():
                doc = Document(title=file.name, source_type="upload", file_type=file_type)
                db.add(doc)
                db.flush()
                return doc.id

        document_id = await in_thread(create)
        result = await save_document(document_id, text)
        print(f"Loaded {file.name}: {result.chunks_added} chunks.")

    asyncio.run(go())


def main() -> None:
    parser = argparse.ArgumentParser(prog="slt_chat_api")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("serve")
    admin = sub.add_parser("create-admin")
    admin.add_argument("email")
    load = sub.add_parser("load-file")
    load.add_argument("path")
    args = parser.parse_args()
    if args.command == "create-admin":
        create_admin(args.email)
    elif args.command == "load-file":
        load_file(args.path)
    else:
        run_server()


if __name__ == "__main__":
    main()
