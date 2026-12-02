import os
from dotenv import load_dotenv
from fastapi import FastAPI
from supabase import create_client, Client
from typing import Optional
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from fastapi import Request
from fastapi import Depends, Request, Response
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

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



class AuthError(Exception):
    def __init__(self, message: str):
        self.message = message


@app.exception_handler(AuthError)
async def auth_error_handler(request: Request, exc: AuthError):
    return JSONResponse(status_code=401, content={"error": exc.message})

# auto_error=False lets us return our own JSON 401 instead of FastAPI's default
bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
):
    """Reusable guard: reads the bearer token and verifies it with Supabase."""
    if credentials is None or not credentials.credentials:
        raise AuthError("Access token required")

    token = credentials.credentials
    try:
        res = supabase.auth.get_user(token)
    except Exception:
        raise AuthError("Invalid or expired token")
    if res is None or res.user is None:
        raise AuthError("Invalid or expired token")

    return {"token": token, "user": res.user}


@app.get("/protected/profile")
def protected_profile(auth=Depends(get_current_user)):
    user = auth["user"]
    return {
        "id": str(user.id),
        "email": user.email,
        "created_at": str(user.created_at),
    }


@app.get("/protected/dashboard")
def protected_dashboard(auth=Depends(get_current_user)):
    return {"message": f"Welcome to your dashboard, {auth['user'].email}"}


@app.post("/auth/logout", status_code=204)
def logout(auth=Depends(get_current_user)):
    try:
        supabase.auth.sign_out()
    except Exception:
        return error(400, "Logout failed")
    return Response(status_code=204)