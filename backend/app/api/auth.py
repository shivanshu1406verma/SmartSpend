from datetime import timedelta, timezone
import hashlib, secrets
from fastapi import APIRouter, HTTPException, Response, Request, BackgroundTasks
from sqlalchemy import select, delete
from sqlalchemy.exc import IntegrityError
from app.api.dependencies import DB, CurrentUser
from app.models import User, AuthSession, PasswordReset
from app.schemas import Register, Login, UserRead, Forgot, Reset, ProfileUpdate, ChangePassword, ClearFinancialData, DeleteAccount
from app.core.security import create_session, clear_session, hash_password, verify_password, get_session, DUMMY_HASH
from app.core.time import now
from app.core.config import settings
from app.services.email import send_reset_email
from app.services.accounts import lock_account, confirm_password, clear_financial_data

router = APIRouter()
@router.post("/auth/register", response_model=UserRead,status_code=201)
def register(data: Register, db: DB, response: Response):
    name = data.name.strip()
    if not name:
        raise HTTPException(422,"Name is required.")
    user = User(name=name,email=data.email.lower(),password_hash=hash_password(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409,"Email already registered.")
    create_session(db,user,response)
    return user

@router.post("/auth/login", response_model=UserRead)
def login(data: Login, db: DB, response: Response):
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    valid = verify_password(data.password,user.password_hash if user else DUMMY_HASH)
    if not user or not valid:
        raise HTTPException(401,"Email or password is incorrect.")
    create_session(db,user,response)
    return user

@router.post("/auth/logout")
def logout(request: Request,response: Response,db: DB):
    try:
        _, session = get_session(request,db)
        db.delete(session)
        db.commit()
    except HTTPException:
        pass
    clear_session(response)
    return {"message":"Signed out."}

@router.post("/auth/forgot-password")
def forgot(data: Forgot,db: DB, tasks: BackgroundTasks):
    user = db.scalar(select(User).where(User.email == data.email.lower()).with_for_update())
    if user:
        # At most one outstanding request per account; preserve the previous valid link.
        existing = db.scalar(select(PasswordReset).where(PasswordReset.user_id == user.id,PasswordReset.expires_at > now()))
        if not existing:
            db.execute(delete(PasswordReset).where(PasswordReset.user_id == user.id))
            token = secrets.token_urlsafe(48)
            db.add(PasswordReset(token_hash=hashlib.sha256(token.encode()).hexdigest(), user_id=user.id,expires_at=now()+timedelta(minutes=30)))
            db.commit()
            if settings().vercel:
                # Complete delivery before returning from the serverless function.
                send_reset_email(user.email,token)
            else:
                tasks.add_task(send_reset_email,user.email,token)
    return {"message":"If that address is registered, a reset link will be sent."}

@router.post("/auth/reset-password")
def reset(data: Reset,db: DB,response: Response):
    digest = hashlib.sha256(data.token.encode()).hexdigest()
    candidate = db.get(PasswordReset,digest)
    if not candidate:
        raise HTTPException(400,"Invalid or expired reset link.")
    user = db.scalar(select(User).where(User.id == candidate.user_id).with_for_update())
    token = db.scalar(select(PasswordReset).where(PasswordReset.token_hash == digest).with_for_update().execution_options(populate_existing=True))
    if not token or token.expires_at.replace(tzinfo=timezone.utc) <= now():
        raise HTTPException(400,"Invalid or expired reset link.")
    user.password_hash = hash_password(data.password)
    db.execute(delete(PasswordReset).where(PasswordReset.user_id == user.id))
    db.execute(delete(AuthSession).where(AuthSession.user_id == user.id))
    db.commit()
    clear_session(response)
    return {"message":"Password updated. Sign in with your new password."}

@router.get("/users/me",response_model=UserRead)
def profile(user: CurrentUser):
    return user

@router.put("/users/me",response_model=UserRead)
def update_profile(data: ProfileUpdate, db: DB, user: CurrentUser):
    user = lock_account(db,user.id)
    if data.email.lower() != user.email and not verify_password(data.current_password or "",user.password_hash):
        raise HTTPException(403,"Current password required to change email.")
    if data.email.lower() != user.email:
        db.execute(delete(PasswordReset).where(PasswordReset.user_id == user.id))
    user.name,user.email = data.name,data.email.lower()
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409,"Email already registered.")
    return user

@router.put("/users/me/password")
def change_password(data: ChangePassword,db: DB,user: CurrentUser,response: Response):
    user = lock_account(db,user.id)
    if not verify_password(data.current_password,user.password_hash):
        raise HTTPException(403,"Current password is incorrect.")
    user.password_hash = hash_password(data.password)
    db.execute(delete(AuthSession).where(AuthSession.user_id == user.id))
    db.execute(delete(PasswordReset).where(PasswordReset.user_id == user.id))
    db.commit()
    create_session(db,user,response)
    return {"message":"Password changed. Other sessions have been signed out."}


@router.delete("/users/me/financial-data")
def reset_financial_data(data:ClearFinancialData, db:DB, user:CurrentUser):
    user = confirm_password(db, user.id, data.current_password.get_secret_value())
    counts = clear_financial_data(db, user.id)
    return {"message":"Financial data cleared. Your account has been kept.", "removed": counts, "finance_version": user.finance_version}

@router.delete("/users/me")
def permanently_delete_account(data:DeleteAccount, db:DB, user:CurrentUser, response:Response):
    user = confirm_password(db, user.id, data.current_password.get_secret_value())
    # Foreign keys cascade to all financial records, sessions and reset tokens.
    clear_financial_data(db, user.id, commit=False)
    db.delete(user)
    db.commit()
    clear_session(response)
    return {"message":"Account permanently deleted."}
