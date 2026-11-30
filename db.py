import os

import psycopg
from dotenv import load_dotenv

# Read DATABASE_URL from .env into the environment
load_dotenv()

# Same three example tasks as A2, inserted only on the first run
SEED_TASKS = [
    ("Buy milk", False),
    ("Walk the dog", True),
    ("Do homework", False),
]


def get_connection():
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set. Copy .env.Flyrank to .env.")
    return psycopg.connect(url)


def init_db():
    # The with-block commits on success and closes the connection
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id SERIAL PRIMARY KEY,
                    title TEXT,
                    done BOOLEAN
                )
                """
            )
            cur.execute("SELECT COUNT(*) FROM tasks")
            if cur.fetchone()[0] == 0:
                cur.executemany(
                    "INSERT INTO tasks (title, done) VALUES (%s, %s)",
                    SEED_TASKS,
                )


def _row_to_task(row):
    # Turn a (id, title, done) tuple into the API shape
    return {"id": row[0], "title": row[1], "done": row[2]}


def list_tasks():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, title, done FROM tasks ORDER BY id")
            return [_row_to_task(r) for r in cur.fetchall()]


def get_task(task_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, title, done FROM tasks WHERE id = %s", (task_id,))
            row = cur.fetchone()
    return _row_to_task(row) if row else None