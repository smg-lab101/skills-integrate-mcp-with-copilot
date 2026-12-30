"""
High School Management System API

A super simple FastAPI application that allows students to view and sign up
for extracurricular activities at Mergington High School.
"""

from dataclasses import dataclass
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import time

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

app = FastAPI(title="Mergington High School API",
              description="API for viewing and signing up for extracurricular activities")

ACCESS_TOKEN_COOKIE = "access_token"
ACCESS_TOKEN_TTL_SECONDS = int(os.getenv("ACCESS_TOKEN_TTL_SECONDS", "900"))
if not 60 <= ACCESS_TOKEN_TTL_SECONDS <= 3600:
    raise RuntimeError("ACCESS_TOKEN_TTL_SECONDS must be between 60 and 3600")

AUTH_COOKIE_SECURE = os.getenv("AUTH_COOKIE_SECURE", "true").lower()
if AUTH_COOKIE_SECURE not in {"true", "false"}:
    raise RuntimeError("AUTH_COOKIE_SECURE must be true or false")


@dataclass(frozen=True)
class AuthUser:
    email: str
    role: str
    salt: bytes
    password_hash: bytes


@dataclass(frozen=True)
class AuthSession:
    email: str
    role: str
    expires_at: float


def load_auth_users() -> dict[str, AuthUser]:
    try:
        configured_users = json.loads(os.getenv("AUTH_USERS", "[]"))
    except json.JSONDecodeError as error:
        raise RuntimeError("AUTH_USERS must be a JSON array") from error

    if not isinstance(configured_users, list):
        raise RuntimeError("AUTH_USERS must be a JSON array")

    users = {}
    allowed_roles = {"student", "teacher", "administrator"}
    for configured_user in configured_users:
        if not isinstance(configured_user, dict):
            raise RuntimeError("Each AUTH_USERS entry must be an object")

        email = configured_user.get("email")
        password = configured_user.get("password")
        role = configured_user.get("role")
        if not all(isinstance(value, str) for value in (email, password, role)):
            raise RuntimeError("Each AUTH_USERS entry needs string email, password, and role")

        email = email.strip().lower()
        if (
            email.count("@") != 1
            or email.startswith("@")
            or email.endswith("@")
            or len(password) < 12
            or len(password) > 1024
        ):
            raise RuntimeError("AUTH_USERS requires valid emails and passwords of 12 to 1024 characters")
        if role not in allowed_roles:
            raise RuntimeError(f"Unsupported role in AUTH_USERS: {role}")
        if email in users:
            raise RuntimeError(f"Duplicate email in AUTH_USERS: {email}")

        salt = secrets.token_bytes(16)
        password_hash = hashlib.scrypt(
            password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1
        )
        users[email] = AuthUser(email, role, salt, password_hash)

    return users


auth_users = load_auth_users()
active_sessions: dict[str, AuthSession] = {}


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=1024)


def get_session_user(request: Request) -> AuthSession | None:
    token = request.cookies.get(ACCESS_TOKEN_COOKIE)
    if not token:
        return None

    session = active_sessions.get(token)
    if session is None:
        return None
    if session.expires_at <= time.time():
        active_sessions.pop(token, None)
        return None
    return session


def require_staff(session: AuthSession | None = Depends(get_session_user)) -> AuthSession:
    if session is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    if session.role not in {"teacher", "administrator"}:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    return session


# Mount the static files directory
current_dir = Path(__file__).parent
app.mount("/static", StaticFiles(directory=os.path.join(Path(__file__).parent,
          "static")), name="static")

# In-memory activity database
activities = {
    "Chess Club": {
        "description": "Learn strategies and compete in chess tournaments",
        "schedule": "Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 12,
        "participants": ["michael@mergington.edu", "daniel@mergington.edu"]
    },
    "Programming Class": {
        "description": "Learn programming fundamentals and build software projects",
        "schedule": "Tuesdays and Thursdays, 3:30 PM - 4:30 PM",
        "max_participants": 20,
        "participants": ["emma@mergington.edu", "sophia@mergington.edu"]
    },
    "Gym Class": {
        "description": "Physical education and sports activities",
        "schedule": "Mondays, Wednesdays, Fridays, 2:00 PM - 3:00 PM",
        "max_participants": 30,
        "participants": ["john@mergington.edu", "olivia@mergington.edu"]
    },
    "Soccer Team": {
        "description": "Join the school soccer team and compete in matches",
        "schedule": "Tuesdays and Thursdays, 4:00 PM - 5:30 PM",
        "max_participants": 22,
        "participants": ["liam@mergington.edu", "noah@mergington.edu"]
    },
    "Basketball Team": {
        "description": "Practice and play basketball with the school team",
        "schedule": "Wednesdays and Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["ava@mergington.edu", "mia@mergington.edu"]
    },
    "Art Club": {
        "description": "Explore your creativity through painting and drawing",
        "schedule": "Thursdays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["amelia@mergington.edu", "harper@mergington.edu"]
    },
    "Drama Club": {
        "description": "Act, direct, and produce plays and performances",
        "schedule": "Mondays and Wednesdays, 4:00 PM - 5:30 PM",
        "max_participants": 20,
        "participants": ["ella@mergington.edu", "scarlett@mergington.edu"]
    },
    "Math Club": {
        "description": "Solve challenging problems and participate in math competitions",
        "schedule": "Tuesdays, 3:30 PM - 4:30 PM",
        "max_participants": 10,
        "participants": ["james@mergington.edu", "benjamin@mergington.edu"]
    },
    "Debate Team": {
        "description": "Develop public speaking and argumentation skills",
        "schedule": "Fridays, 4:00 PM - 5:30 PM",
        "max_participants": 12,
        "participants": ["charlotte@mergington.edu", "henry@mergington.edu"]
    }
}


@app.get("/")
def root():
    return RedirectResponse(url="/static/index.html")


@app.get("/activities")
def get_activities():
    return activities


@app.get("/auth/me")
def get_authentication_status(request: Request):
    session = get_session_user(request)
    if session is None:
        return {"authenticated": False, "role": "guest"}
    return {
        "authenticated": True,
        "email": session.email,
        "role": session.role,
    }


@app.post("/auth/login")
def login(credentials: LoginRequest, request: Request, response: Response):
    if not auth_users:
        raise HTTPException(
            status_code=503,
            detail="Authentication is not configured",
        )

    email = credentials.email.strip().lower()
    user = auth_users.get(email)
    salt = user.salt if user else bytes(16)
    expected_hash = user.password_hash if user else bytes(32)
    password_hash = hashlib.scrypt(
        credentials.password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1
    )
    if user is None or not hmac.compare_digest(password_hash, expected_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    old_token = request.cookies.get(ACCESS_TOKEN_COOKIE)
    if old_token:
        active_sessions.pop(old_token, None)

    now = time.time()
    for token, session in list(active_sessions.items()):
        if session.expires_at <= now:
            active_sessions.pop(token, None)

    access_token = secrets.token_urlsafe(32)
    active_sessions[access_token] = AuthSession(
        email=user.email,
        role=user.role,
        expires_at=now + ACCESS_TOKEN_TTL_SECONDS,
    )
    response.set_cookie(
        key=ACCESS_TOKEN_COOKIE,
        value=access_token,
        max_age=ACCESS_TOKEN_TTL_SECONDS,
        httponly=True,
        secure=AUTH_COOKIE_SECURE == "true",
        samesite="strict",
        path="/",
    )
    return {
        "authenticated": True,
        "email": user.email,
        "role": user.role,
        "expires_in": ACCESS_TOKEN_TTL_SECONDS,
    }


@app.post("/auth/logout")
def logout(request: Request, response: Response):
    token = request.cookies.get(ACCESS_TOKEN_COOKIE)
    if token:
        active_sessions.pop(token, None)
    response.delete_cookie(
        key=ACCESS_TOKEN_COOKIE,
        httponly=True,
        secure=AUTH_COOKIE_SECURE == "true",
        samesite="strict",
        path="/",
    )
    return {"authenticated": False}


@app.post("/activities/{activity_name}/signup")
def signup_for_activity(
    activity_name: str,
    email: str,
    session: AuthSession = Depends(require_staff),
):
    """Sign up a student for an activity"""
    # Validate activity exists
    if activity_name not in activities:
        raise HTTPException(status_code=404, detail="Activity not found")

    # Get the specific activity
    activity = activities[activity_name]

    # Validate student is not already signed up
    if email in activity["participants"]:
        raise HTTPException(
            status_code=400,
            detail="Student is already signed up"
        )

    # Add student
    activity["participants"].append(email)
    return {"message": f"Signed up {email} for {activity_name}", "actor": session.email}


@app.delete("/activities/{activity_name}/unregister")
def unregister_from_activity(
    activity_name: str,
    email: str,
    session: AuthSession = Depends(require_staff),
):
    """Unregister a student from an activity"""
    # Validate activity exists
    if activity_name not in activities:
        raise HTTPException(status_code=404, detail="Activity not found")

    # Get the specific activity
    activity = activities[activity_name]

    # Validate student is signed up
    if email not in activity["participants"]:
        raise HTTPException(
            status_code=400,
            detail="Student is not signed up for this activity"
        )

    # Remove student
    activity["participants"].remove(email)
    return {
        "message": f"Unregistered {email} from {activity_name}",
        "actor": session.email,
    }
