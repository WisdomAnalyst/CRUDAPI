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


def create_task(title, done=False):
    with get_connection() as conn:
        with conn.cursor() as cur:
            # RETURNING hands back the new row, including its id
            cur.execute(
                "INSERT INTO tasks (title, done) VALUES (%s, %s) RETURNING id, title, done",
                (title, done),
            )
            return _row_to_task(cur.fetchone())


def update_task(task_id, title, done):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE tasks SET title = %s, done = %s WHERE id = %s RETURNING id, title, done",
                (title, done, task_id),
            )
            row = cur.fetchone()
    return _row_to_task(row) if row else None


def delete_task(task_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM tasks WHERE id = %s", (task_id,))
            # rowcount is 1 if a row was deleted, 0 if the id did not exist
            return cur.rowcount == 1
        
        
        
def ping_db():
    # Returns True only if the database answers SELECT 1
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
        return True
    except Exception:
        return False