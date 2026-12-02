import os
from dotenv import load_dotenv
from fastapi import FastAPI
from supabase import create_client, Client
from typing import Optional
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from fastapi import Request

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise RuntimeError("Missing SUPABASE_URL or SUPABASE_KEY in .env")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

app = FastAPI(title="wisakano Auth API")

@app.get("/")
def root():
    return {"status": "Server running, Supabase client initialized"}

# signup and login routes
class Credentials(BaseModel):
    email: Optional[str] = None
    password: Optional[str] = None


def error(status: int, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": message})


@app.post("/auth/signup", status_code=201)
def signup(body: Credentials):
    if not body.email or not body.password:
        return error(400, "Email and password are required")
    try:
        res = supabase.auth.sign_up({"email": body.email, "password": body.password})
    except Exception as e:
        return error(400, str(e))
    if res.user is None:
        return error(400, "Signup failed")
    return res.user.model_dump(mode="json")


@app.post("/auth/login")
def login(body: Credentials):
    if not body.email or not body.password:
        return error(400, "Email and password are required")
    try:
        res = supabase.auth.sign_in_with_password(
            {"email": body.email, "password": body.password}
        )
    except Exception:
        return error(401, "Invalid login credentials")
    if res.session is None:
        return error(401, "Invalid login credentials")
    return {
        "access_token": res.session.access_token,
        "refresh_token": res.session.refresh_token,
        "token_type": "bearer",
    }


@app.get("/public/info")
def public_info():
    return {"message": "Welcome stranger! This info is public."}


@app.get("/protected/profile")
def protected_profile(request: Request):
    header = request.headers.get("authorization", "")
    parts = header.split()
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1]:
        return error(401, "Access token required")

    token = parts[1]
    try:
        # Network call to Supabase. It checks the signature and expiry.
        res = supabase.auth.get_user(token)
    except Exception:
        return error(401, "Invalid or expired token")
    if res is None or res.user is None:
        return error(401, "Invalid or expired token")

    user = res.user
    # Return only safe fields
    return {
        "id": str(user.id),
        "email": user.email,
        "created_at": str(user.created_at),
    }