import base64
import hashlib
import hmac
import os
import secrets
import time

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.models import AdminUser

# Without SECRET_KEY, staff are signed out whenever the server restarts.
SECRET_KEY = (os.getenv("SECRET_KEY") or secrets.token_hex(32)).encode()
TOKEN_LIFETIME = 12 * 60 * 60

STAFF = [
    # username, role, department, environment variable holding the password
    ("dean", "dean_staff", "dean", "DEAN_PASSWORD"),
    ("printing", "printing_staff", "printing", "PRINTING_PASSWORD"),
    ("cafe", "cafe_staff", "cafe", "CAFE_PASSWORD"),
]


def hash_password(password: str, salt: str = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000)
    return f"{salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt = stored.split("$")[0]
    return "$" in stored and hmac.compare_digest(hash_password(password, salt), stored)


def sync_staff(db: Session):
    """Passwords come from the environment. An account with no password set cannot sign in."""
    # Remove any other account, such as the old all-access "admin"
    names = [username for username, *_ in STAFF]
    db.query(AdminUser).filter(AdminUser.username.not_in(names)).delete()
    for username, role, department, env in STAFF:
        user = db.query(AdminUser).filter(AdminUser.username == username).first()
        if not user:
            user = AdminUser(username=username, role=role, department=department)
            db.add(user)
        password = os.getenv(env)
        user.hashed_password = hash_password(password) if password else "!"
    db.commit()


def _sign(payload: str, user: AdminUser) -> str:
    return hmac.new(SECRET_KEY, f"{payload}|{user.hashed_password}".encode(), hashlib.sha256).hexdigest()


def create_token(user: AdminUser) -> str:
    payload = f"{user.username}:{int(time.time()) + TOKEN_LIFETIME}"
    encoded = base64.urlsafe_b64encode(payload.encode()).decode()
    return f"{encoded}.{_sign(payload, user)}"


def current_staff(authorization: str = Header(None), db: Session = Depends(get_db)) -> AdminUser:
    error = HTTPException(status_code=401, detail="Please sign in again")
    try:
        encoded, signature = authorization.removeprefix("Bearer ").split(".")
        payload = base64.urlsafe_b64decode(encoded).decode()
        username, expires = payload.split(":")
        expired = int(expires) < time.time()
    except (AttributeError, ValueError):
        raise error
    user = db.query(AdminUser).filter(AdminUser.username == username).first()
    if expired or not user or not hmac.compare_digest(signature, _sign(payload, user)):
        raise error
    return user


def require_department(user: AdminUser, service_id: str):
    if user.department != service_id:
        raise HTTPException(status_code=403, detail="Not allowed for this department")


def cancel_code(token) -> str:
    """Secret given only to whoever took the token, so others cannot cancel it."""
    data = f"cancel|{token.id}|{token.created_at.isoformat()}"
    return hmac.new(SECRET_KEY, data.encode(), hashlib.sha256).hexdigest()
