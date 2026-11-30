# Task API

This project is a simple API for a to-do list. You can create, read, update, and delete tasks. The app saves tasks in a SQLite database, so your data stays after you restart the server.

## Features

- Create, read, update, and delete tasks
- Save data in a local SQLite database
- Test every endpoint in the Swagger UI

## Requirements

- Python 3
- pip

## Quick Start

1. Clone the repository:
   ```bash
   git clone <your-repo-url>
   cd CRUDAPI

   Install the dependencies:

pip install -r requirements.txt
Start the server:

python app.py
The server runs at http://127.0.0.1:8000. Press Ctrl+C to stop it.

Why SQLite?
We chose SQLite for three reasons:

One file: The whole database lives in a single file.
No setup: You do not install or run a database server. Python includes the sqlite3 module.
Lasting data: Your tasks stay saved when the server restarts.
Where the Database Lives
The app stores data in tasks.db, in the project folder next to app.py.

The app creates tasks.db the first time you run it.
Git ignores tasks.db, so it never gets committed.
Each fresh clone starts with a new database.
What Happens on Startup
When the server starts, the app does two things:

Creates the tasks table if it does not exist.
Adds three example tasks if the table is empty.
You do not need to set up anything by hand.

Try the API
Method	Endpoint	What it does
GET	/tasks	List all tasks
GET	/tasks/<id>	Get one task
POST	/tasks	Create a task
PUT	/tasks/<id>	Update a task
DELETE	/tasks/<id>	Delete a task
GET	/health	Check that the server runs
Get the task list with curl:

curl http://127.0.0.1:8000/tasks
You should see the three example tasks: Buy milk, Walk the dog, and Do homework.

To test every endpoint, open the Swagger UI at http://127.0.0.1:8000/apidocs/.

Database Screenshot
tasks.db open in DB Browser for SQLite

Example SQL Query
Open tasks.db in DB Browser for SQLite and run this query:

SELECT * FROM tasks WHERE done = 1;
The query returns every task that you have not finished.

Project Structure
app.py: The API routes and database code
requirements.txt: The Python packages the project needs
screenshots/: Images for this README


## Run the database (Stage 0)

Start Postgres 17 in Docker. The host port is 5433 because a local PostgreSQL service already uses 5432.

Git Bash needs the `MSYS_NO_PATHCONV=1` prefix. Other shells can drop it.

```bash
MSYS_NO_PATHCONV=1 docker run --name taskdb -e POSTGRES_PASSWORD=dev -e POSTGRES_DB=tasks \
  -p 5433:5432 -v taskdata:/var/lib/postgresql/data -d postgres:17
```