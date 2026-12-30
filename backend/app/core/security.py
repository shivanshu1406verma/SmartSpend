import bcrypt, jwt, secrets
from datetime import timedelta, timezone
from fastapi import HTTPException, Request, Response
from sqlalchemy import select
from app.models import User, AuthSession
from app.core.config import settings
from app.core.time import now

def hash_password(password):
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode()

def verify_password(password, password_hash):
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except (ValueError, TypeError):
        return False

# Constant-time dummy check for unknown users.
DUMMY_HASH = "$2b$12$C6UzMDM.H6dfI/f/IKcEe.5JFj9T9Onr0g9rYbFIsZtFRB6ro5W5K"

def create_session(db, user, response: Response):
    s = settings()
    jti = secrets.token_hex(32)
    expiration = now() + timedelta(minutes=s.token_minutes)
    db.add(AuthSession(id=jti,user_id=user.id,expires_at=expiration))
    db.commit()
    token = jwt.encode({"sub":str(user.id),"jti":jti,"iat":now(),"exp":expiration,"iss":"smartspend","aud":"smartspend-web"}, s.jwt_secret, algorithm="HS256")
    response.set_cookie("smartspend_session",token,httponly=True,secure=s.cookie_secure,samesite="strict",max_age=s.token_minutes*60,path="/api")

def clear_session(response: Response):
    response.delete_cookie("smartspend_session",path="/api",secure=settings().cookie_secure,httponly=True,samesite="strict")

def get_session(request: Request, db):
    token = request.cookies.get("smartspend_session")
    unauthorized = HTTPException(401,"Please sign in again.")
    if not token:
        raise unauthorized
    try:
        claims = jwt.decode(token, settings().jwt_secret, algorithms=["HS256"], issuer="smartspend", audience="smartspend-web", options={"require":["sub","jti","exp","iat"]})
        session = db.get(AuthSession, claims["jti"])
        user_id = int(claims["sub"])
        if not session or session.user_id != user_id or session.expires_at.replace(tzinfo=timezone.utc) <= now():
            raise unauthorized
        user = db.get(User,user_id)
        if not user:
            raise unauthorized
        return user, session
    except (jwt.PyJWTError,ValueError,KeyError,TypeError):
        raise unauthorized
