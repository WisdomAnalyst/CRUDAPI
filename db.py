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
            # Seed only when the table is empty
            cur.execute("SELECT COUNT(*) FROM tasks")
            if cur.fetchone()[0] == 0:
                cur.executemany(
                    "INSERT INTO tasks (title, done) VALUES (%s, %s)",
                    SEED_TASKS,
                )