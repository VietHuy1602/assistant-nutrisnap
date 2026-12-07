"""
scripts/encrypt_messages.py
Chuyển dữ liệu tin nhắn sang dạng mã hóa (chạy một lần sau khi bật mã hóa).

  python scripts/encrypt_messages.py                 # mã hóa tin nhắn cũ còn ở dạng chữ thường
  python scripts/encrypt_messages.py --purge-ai-chat # XÓA VĨNH VIỄN toàn bộ chat AI + hành động chờ, rồi mã hóa phần còn lại

Đọc/ghi qua SQL thô để thấy đúng giá trị trong CSDL; mã hóa bằng src/backend/core/crypto.py.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text  # noqa: E402

from src.backend.core.crypto import encrypt_text, is_encrypted  # noqa: E402
from src.backend.models.database import engine, init_db  # noqa: E402

TARGETS = [("chat_messages", "id", "content"), ("pending_actions", "id", "payload"), ("buddy_messages", "id", "body")]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--purge-ai-chat", action="store_true", help="xóa vĩnh viễn chat_messages, chat_sessions, pending_actions")
    args = parser.parse_args()

    init_db(engine)  # đảm bảo buddy_messages.body đã là TEXT
    print(f"CSDL: {engine.dialect.name}")
    with engine.begin() as conn:
        if args.purge_ai_chat:
            for table in ("chat_messages", "pending_actions", "chat_sessions"):
                n = conn.execute(text(f"DELETE FROM {table}")).rowcount
                print(f"Đã xóa {n} dòng trong {table}")
        for table, pk, column in TARGETS:
            rows = conn.execute(text(f"SELECT {pk}, {column} FROM {table}")).all()
            plain = [(rid, val) for rid, val in rows if val is not None and not is_encrypted(val)]
            for rid, val in plain:
                conn.execute(text(f"UPDATE {table} SET {column} = :v WHERE {pk} = :id"), {"v": encrypt_text(val), "id": rid})
            print(f"{table}.{column}: {len(rows)} dòng, mã hóa thêm {len(plain)}")
    with engine.connect() as conn:
        for table, _, column in TARGETS:
            left = conn.execute(text(f"SELECT COUNT(*) FROM {table} WHERE {column} NOT LIKE 'enc:v1:%'")).scalar()
            print(f"Kiểm tra {table}: còn {left} dòng chưa mã hóa")


if __name__ == "__main__":
    main()
