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


# Task A3 API with a Real Database

A small to-do list API. The tasks are saved in a PostgreSQL database that runs in Docker, so the whole thing starts with one command.

## Requirement

- Docker Desktop
- Git
- Python (only if you want to run the app without Docker)

## How to run it

1. Copy the example settings file:

   ```bash
   cp .env.Flyrank .env
   ```

2. Open `.env` and make sure the password is the same in both lines:

   ```
   POSTGRES_PASSWORD=...
   DATABASE_URL=postgresql://postgres:dev@localhost:5433/tasks
   ```

   The `.env` file holds secrets, so Git ignores it. Never share it.

3. Start everything:

   ```bash
   docker compose up --build -d
   ```

4. Check that it works:

   ```bash
   curl -i http://127.0.0.1:8000/tasks
   ```

To stop everything, run `docker compose down`. Your tasks are saved, so they will be there next time.

## The endpoints

| Method | Address | What it does |
|---|---|---|
| GET | `/tasks` | Show all tasks |
| GET | `/tasks/<id>` | Show one task |
| POST | `/tasks` | Add a task |
| PUT | `/tasks/<id>` | Change a task |
| DELETE | `/tasks/<id>` | Delete a task |
| GET | `/health` | Check that the API and database are working |

Swagger docs (click to try things): http://127.0.0.1:8000/apidocs/

## What I built, step by step

1. **Secrets:** the database password lives in `.env`, not in the code.
2. **Connecting:** the app connects to Postgres and creates the `tasks` table. It adds three example tasks, but only the first time.
3. **Reading:** the GET routes read tasks from Postgres.
4. **Changing:** the POST, PUT, and DELETE routes change tasks in Postgres.
5. **One command:** Docker Compose starts the API and the database together.

## Extras

- **Why volumes matter:** without a volume, deleting a container deletes its data. The `taskdata` volume keeps the data safe outside the container.
- **Health check:** `/health` asks the database a simple question (`SELECT 1`). If the database answers, you get `200`. If it doesn't, you get `503`.
- **Index speed test:** on a table of 500,000 tasks, searching for undone tasks was:
  - without an index: ___ ms
  - with an index: ___ ms

  An index makes searches faster, but it takes up space and slows down write




## Extras

### Volumes: why data survives (or doesn't)

Without a volume, Postgres stores its data inside the container's writable layer, so `docker rm` deletes every row. The named volume `taskdata` lives outside the container, so tasks survive container removal and `docker compose down`/`up`.

Proof: a scratch container without a volume lost its table after being removed and recreated.

### Health check: `GET /health`

`GET /health` runs `SELECT 1` against Postgres and reports whether the database is reachable.

- Database up: `200` with `{"status": "ok", "db": "ok"}`
- Database down: `503` with `{"status": "degraded", "db": "error"}`

Deploy gates use this kind of check: the API process can be running while the database is unreachable, and the health check reports that.

### Index on `done` with `EXPLAIN ANALYZE`

Tested on a 500,000-row table where about 1% of rows are not done.

| Query | Plan | Execution time |
|---|---|---|
| `WHERE done = false`, no index | Seq Scan | ___ ms |
| `WHERE done = false`, with `idx_tasks_big_done` | Bitmap Index Scan | ___ ms |

Indexes speed up reads on selective filters, but each one adds write cost and disk space, so index only the columns you actually filter on.
```

# Auth API

A FastAPI server that handles sign up, log in, and log out. It also protects some routes, so only signed-in users can open them.

Supabase Auth is the Identity Provider. Supabase stores user accounts, hashes passwords, and signs the access tokens. This code never stores or hashes a password. It sends credentials to Supabase and checks the tokens that Supabase returns.

## How it works

1. A client signs up or logs in through this API.
2. The API asks Supabase to check the credentials. Supabase returns an access token (a JWT).
3. The client sends that token in the header `Authorization: Bearer <token>`.
4. For protected routes, the API asks Supabase whether the token is valid. If it is, the route runs. If not, the API returns `401`.

## Requirements

- Python 3.10 or newer
- A free Supabase project (no credit card needed)

## Setup

1. Create a project at [supabase.com](https://supabase.com).
2. In the Supabase dashboard, go to **Authentication → Sign In / Providers → Email** and turn off **Confirm email**. This is for the practice project only. Keep it on in production.
3. Go to **Project Settings → API** and copy your **Project URL** and **anon key**.
4. Copy the example file:

   ```bash
   cp .env.example .env
   ```

5. Open `.env` and fill in your values:

   ```
   SUPABASE_URL=https://your-project-ref.supabase.co
   SUPABASE_KEY=your_anon_key_here
   PORT=8000
   ```

   Use only the anon key. Never use the `service_role` key. Never commit `.env`.

6. Create a virtual environment and install the packages:

   ```bash
   python -m venv venv
   source venv/bin/activate        # Windows Git Bash: source venv/Scripts/activate
   pip install fastapi uvicorn supabase python-dotenv
   ```

## Run

```bash
uvicorn main:app --reload --port 8000
```

Then open http://localhost:8000/docs.

## Endpoints

| Method | Route | Auth | Success | Failure |
|---|---|---|---|---|
| POST | `/auth/signup` | No | 201 | 400 |
| POST | `/auth/login` | No | 200 | 400, 401 |
| POST | `/auth/logout` | Bearer | 204 | 401 |
| GET | `/protected/profile` | Bearer | 200 | 401 |
| GET | `/protected/dashboard` | Bearer | 200 | 401 |
| GET | `/public/info` | No | 200 | None |

Every error returns JSON with an `error` message.

## Try it with curl

```bash
# Sign up
curl -i -X POST http://localhost:8000/auth/signup \
  -H "Content-Type: application/json" \
  -d '{"email":"you@example.com","password":"a-strong-password"}'

# Log in and save the token
TOKEN=$(curl -s -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"you@example.com","password":"a-strong-password"}' \
  | sed -E 's/.*"access_token":"([^"]+)".*/\1/')

# Call a protected route
curl -i http://localhost:8000/protected/profile \
  -H "Authorization: Bearer $TOKEN"

# Log out
curl -i -X POST http://localhost:8000/auth/logout \
  -H "Authorization: Bearer $TOKEN"
```

## Swagger UI

Open http://localhost:8000/docs. Protected routes show a padlock icon.

![Swagger UI showing padlocks on protected routes](docs/swagger-screenshot.png)

To test a protected route in the browser:

1. Log in with `POST /auth/login` and copy the `access_token` value.
2. Click **Authorize** at the top right.
3. Paste only the token. Don't type `Bearer` first, because Swagger adds it.
4. Click **Authorize**, then **Close**.
5. Open `GET /protected/profile`, click **Try it out**, then **Execute**.

Tokens expire after about one hour. If a request returns `401` after that, log in again and authorize with the new token.

## Limitations

- **Logout is stateless.** Access tokens are signed JSON Web Tokens, so the server doesn't keep a list of valid ones. After logout, the same token still works on protected routes until it expires, about one hour. Real apps handle this with short token lifetimes and a server-side token list.
- **Sign out isn't scoped per user.** The Supabase client is shared by the whole server, so `sign_out()` affects that shared client, not only the user who called it. This is acceptable for a practice project. A multi-user app needs a per-request client or another approach.
- **Email confirmation is off.** This makes testing easier. Turn it on for any real use.

## Project files

- `main.py`: the API routes and the auth guard
- `.env.example`: placeholder names for the required settings
- `.gitignore`: keeps `.env`, `venv/`, and `__pycache__/` out of Git

