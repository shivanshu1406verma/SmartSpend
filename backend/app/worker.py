import logging,time
from sqlalchemy import select,delete
from app.models import RecurringTransaction,AuthSession,PasswordReset
from app.database.session import SessionLocal
from app.services.recurring import process_due
from app.core.time import today,now

logging.basicConfig(level=logging.INFO)
logger=logging.getLogger(__name__)

def run_once(strict=False):
    created = 0
    failed = False
    with SessionLocal() as db:
        users=db.scalars(select(RecurringTransaction.user_id).where(RecurringTransaction.active.is_(True),RecurringTransaction.next_due_date<=today()).distinct()).all()
        db.execute(delete(AuthSession).where(AuthSession.expires_at<=now()))
        db.execute(delete(PasswordReset).where(PasswordReset.expires_at<=now()))
        db.commit()
    for user in users:
        try:
            with SessionLocal() as db:
                count=process_due(db,user)
                created += count
                if count: logger.info("Processed %s recurring occurrences",count)
        except Exception:
            failed = True
            logger.exception("Recurring processing failed")
    if strict and failed:
        raise RuntimeError("One or more recurring accounts failed")
    return created

if __name__=="__main__":
    while True:
        try: run_once()
        except Exception: logger.exception("Worker run failed")
        time.sleep(60)
