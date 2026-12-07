from pathlib import Path
from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).resolve().parent / ".env")

import logging
import os
import json
import sqlite3
import threading
from contextlib import contextmanager

from flask import Flask, jsonify, request
from flasgger import Swagger

from db import init_db as init_postgres
import db as repo
from politescrapper.scraper.src.main import OUTPUT_DIR, run_pipeline
from src.routes.classify import bp as classify_bp

logging.basicConfig(level=logging.INFO, format="%(message)s")

app = Flask(__name__)
app.register_blueprint(classify_bp)
swagger = Swagger(app)

MAX_TITLE_LENGTH = 200
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tasks.db')

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@contextmanager
def db():
    """Commit on success, roll back on error, always close the connection."""
    conn = get_conn()
    try:
        with conn:
            yield conn
    finally:
        conn.close()

def row_to_task(row):
    """Convert a database row to the API shape (done as true/false)."""
    return {'id': row['id'], 'title': row['title'], 'done': bool(row['done'])}

def init_db():
    with db() as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                done INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1))
            )
        ''')
        count = conn.execute('SELECT COUNT(*) FROM tasks').fetchone()[0]
        if count == 0:  # seed only on an empty table
            conn.executemany(
                'INSERT INTO tasks (title, done) VALUES (?, ?)',
                [('Buy milk', 0), ('Walk the dog', 1), ('Do homework', 0)],
            )

init_db()

init_postgres()
@app.route('/')
def home():
    """
    Get API information
    ---
    responses:
      200:
        description: API information
        schema:
          type: object
          properties:
            name:
              type: string
            version:
              type: string
            endpoints:
              type: array
              items:
                type: string
    """
    return jsonify({
        "name": "Task API",
        "version": "1.0",
        "endpoints": ["/tasks"]
    })


@app.route('/health')
def health():
    """
    Health check endpoint
    ---
    responses:
      200:
        description: Server is healthy
        schema:
          type: object
          properties:
            status:
              type: string
    """
    db_ok = repo.ping_db()
    if db_ok:
        return jsonify({"status": "ok", "db": "ok"}), 200
    return jsonify({"status": "degraded", "db": "error"}), 503


@app.route('/tasks', methods=['GET'])
def get_all_tasks():
    """
    Get all tasks
    ---
    responses:
      200:
        description: List of all tasks
        schema:
          type: array
          items:
            type: object
            properties:
              id:
                type: integer
              title:
                type: string
              done:
                type: boolean
            example:
              id: 1
              title: "Buy milk"
              done: false
    """
    tasks = repo.list_tasks()
    return jsonify(tasks), 200
  
  
@app.route('/tasks/<int:task_id>', methods=['GET'])
def get_task(task_id):
    """
    Get a single task by ID
    ---
    parameters:
      - name: task_id
        in: path
        type: integer
        required: true
        description: The task ID
    responses:
      200:
        description: A single task
        schema:
          type: object
          properties:
            id:
              type: integer
            title:
              type: string
            done:
              type: boolean
          example:
            id: 1
            title: "Buy milk"
            done: false
      404:
        description: Task not found
        schema:
          type: object
          properties:
            error:
              type: string
          example:
            error: "Task not found"
    """
    task = repo.get_task(task_id)
    if task is None:
        return jsonify({"error": "Task not found"}), 404
    return jsonify(task), 200




@app.route('/tasks', methods=['POST'])
def create_task():
    """
    Create a new task and insert into database
    ---
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          required:
            - title
          properties:
            title:
              type: string
              description: The task title (required, max 200 characters)
              example: "Buy groceries"
            done:
              type: boolean
              description: Task completion status (optional, defaults to false)
              example: false
    responses:
      201:
        description: Task created successfully and inserted into database
        schema:
          type: object
          properties:
            id:
              type: integer
              description: Unique task ID (auto-generated)
            title:
              type: string
              description: Task title
            done:
              type: boolean
              description: Task completion status
          example:
            id: 4
            title: "Buy groceries"
            done: false
      400:
        description: Bad request - invalid input
        schema:
          type: object
          properties:
            error:
              type: string
          example:
            error: "Title is required"
      500:
        description: Database error
        schema:
          type: object
          properties:
            error:
              type: string
    """
    data = request.get_json(silent=True) or {}
    title = data.get('title')
    if not isinstance(title, str) or not title.strip():
        return jsonify({"error": "Title is required"}), 400
    title = title.strip()
    if len(title) > MAX_TITLE_LENGTH:
        return jsonify({"error": f"Title must be {MAX_TITLE_LENGTH} characters or fewer"}), 400

    task = repo.create_task(title, False)
    return jsonify(task), 201

@app.route('/tasks/<int:task_id>', methods=['PUT'])
def update_task(task_id):
    """
    Update a task by ID
    ---
    parameters:
      - name: task_id
        in: path
        type: integer
        required: true
        description: The task ID
      - name: body
        in: body
        required: true
        schema:
          type: object
          properties:
            title:
              type: string
              description: The task title
              example: "Buy milk"
            done:
              type: boolean
              description: Task completion status
              example: true
    responses:
      200:
        description: Task updated successfully
        schema:
          type: object
          properties:
            id:
              type: integer
            title:
              type: string
            done:
              type: boolean
          example:
            id: 1
            title: "Buy milk"
            done: true
      400:
        description: Bad request - invalid input
        schema:
          type: object
          properties:
            error:
              type: string
          example:
            error: "Title cannot be empty"
      404:
        description: Task not found
        schema:
          type: object
          properties:
            error:
              type: string
          example:
            error: "Task 999 not found"
    """
    current = repo.get_task(task_id)
    if current is None:
        return jsonify({"error": "Task not found"}), 404

    data = request.get_json(silent=True)
    if not data or not isinstance(data, dict):
        return jsonify({"error": "Request body must be JSON"}), 400

    # Partial update: start from the current values, change only what was sent
    new_title = current["title"]
    new_done = current["done"]

    if 'title' in data:
        title = data['title']
        if not isinstance(title, str) or not title.strip():
            return jsonify({"error": "Title cannot be empty or whitespace"}), 400
        new_title = title.strip()

    if 'done' in data:
        if not isinstance(data['done'], bool):
            return jsonify({"error": "Done must be a boolean (true/false)"}), 400
        new_done = data['done']

    task = repo.update_task(task_id, new_title, new_done)
    return jsonify(task), 200


@app.route('/tasks/<int:task_id>', methods=['DELETE'])
def delete_task(task_id):
    """
    Delete a task by ID
    ---
    parameters:
      - name: task_id
        in: path
        type: integer
        required: true
        description: The task ID
    responses:
      204:
        description: Task deleted successfully (no content)
      404:
        description: Task not found
        schema:
          type: object
          properties:
            error:
              type: string
          example:
            error: "Task 999 not found"
    """
    if not repo.delete_task(task_id):
            return jsonify({"error": "Task not found"}), 404
    return '', 204


# PoliteScrapper integration 
# Only one scrape at a time: the rate limiter and stats are module-level state.
_scrape_lock = threading.Lock()


def _background_scrape():
    try:
        run_pipeline()
    finally:
        _scrape_lock.release()


@app.route('/scrape', methods=['POST'])
def start_scrape():
    """
    Start a books scrape in the background
    ---
    responses:
      202:
        description: Scrape started. Poll /scrape/report for progress.
        schema:
          type: object
          properties:
            status:
              type: string
              example: "started"
      409:
        description: A scrape is already running
        schema:
          type: object
          properties:
            error:
              type: string
    """
    if not _scrape_lock.acquire(blocking=False):
        return jsonify({"error": "A scrape is already running"}), 409
    threading.Thread(target=_background_scrape, daemon=True).start()
    return jsonify({"status": "started"}), 202


@app.route('/scrape/books', methods=['GET'])
def get_scraped_books():
    """
    Get the books from the most recent scrape
    ---
    responses:
      200:
        description: List of scraped books
      404:
        description: No scrape has been run yet
        schema:
          type: object
          properties:
            error:
              type: string
    """
    path = OUTPUT_DIR / "books.json"
    if not path.exists():
        return jsonify({"error": "No results yet. POST /scrape first."}), 404
    return jsonify(json.loads(path.read_text(encoding="utf-8"))), 200


@app.route('/scrape/report', methods=['GET'])
def get_scrape_report():
    """
    Get the report from the most recent scrape
    ---
    responses:
      200:
        description: Run report (counts, timing, failures)
      404:
        description: No scrape has been run yet
        schema:
          type: object
          properties:
            error:
              type: string
    """
    path = OUTPUT_DIR / "run-report.json"
    if not path.exists():
        return jsonify({"error": "No report yet. POST /scrape first."}), 404
    return jsonify(json.loads(path.read_text(encoding="utf-8"))), 200
  
  
  

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=8000)