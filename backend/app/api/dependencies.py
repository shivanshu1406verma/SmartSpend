from typing import Annotated
from fastapi import Depends, Request, HTTPException
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.core.security import get_session
from app.models import User

DB = Annotated[Session, Depends(get_db)]

def current_user(request: Request, db: DB):
    return get_session(request, db)[0]

CurrentUser = Annotated[User, Depends(current_user)]

def owned(db, model, user_id, id):
    from sqlalchemy import select
    item = db.scalar(select(model).where(model.id == id, model.user_id == user_id))
    if item is None: 
        raise HTTPException(404, "Record not found.")
    return item
