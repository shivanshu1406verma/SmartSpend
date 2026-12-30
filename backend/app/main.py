from fastapi import FastAPI,Request,HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError,SQLAlchemyError
from sqlalchemy import text
from app.api import auth,transactions,planning,recurring,analytics,personal
from app.database.session import SessionLocal
from app.core.config import settings
import logging
from secrets import compare_digest
from collections import defaultdict,deque
from time import monotonic
from threading import Lock

app=FastAPI(title="SmartSpend API",version="1.0.0",docs_url="/api/docs",openapi_url="/api/openapi.json",redoc_url="/api/redoc")
logger=logging.getLogger(__name__)
attempts=defaultdict(deque)
lock=Lock()
@app.middleware("http")
async def protect(request:Request,call_next):
    path=request.url.path
    if request.method in {"POST","PUT","PATCH","DELETE"}:
        # Same-origin cookie auth: block cross-site form/fetch requests; API clients may omit Origin.
        origin=request.headers.get("origin")
        if origin and origin.rstrip("/")!=settings().app_url.rstrip("/"):
            return JSONResponse({"detail":"Request origin is not allowed."},403)
        if request.headers.get("sec-fetch-site")=="cross-site":
            return JSONResponse({"detail":"Cross-site request denied."},403)
        if path in {"/api/auth/register","/api/auth/login","/api/auth/forgot-password","/api/auth/reset-password"} or (request.method=="DELETE" and path in {"/api/users/me","/api/users/me/financial-data"}):
            key=(request.client.host if request.client else "unknown",path)
            stamp=monotonic()
            with lock:
                if len(attempts)>10000:
                    for k in list(attempts):
                        if not attempts[k] or stamp-attempts[k][-1]>300:
                            del attempts[k]
                q=attempts[key]
                while q and stamp-q[0]>300: q.popleft()
                if len(q)>=20:
                    return JSONResponse({"detail":"Too many attempts. Please try again later."},429)
                q.append(stamp)
    response=await call_next(request)
    response.headers["Cache-Control"]="no-store"
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="no-referrer"
    return response

@app.exception_handler(IntegrityError)
async def conflict(request,exc):
    return JSONResponse({"detail":"Conflicting or invalid record."},409)

@app.exception_handler(SQLAlchemyError)
async def database_error(request,exc):
    logger.error("Database request failed",exc_info=exc)
    return JSONResponse({"detail":"Database unavailable. Try again later."},503)

@app.get("/api/health")
def health():
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
    return {"status":"ok"}

for router in (auth.router,transactions.router,planning.router,recurring.router,analytics.router,personal.router):
    app.include_router(router,prefix="/api")


@app.get("/api/cron/recurring", include_in_schema=False)
def recurring_job(request: Request):
    # Vercel's scheduler sends the secret as a Bearer header.
    secret = settings().cron_secret
    if not secret or len(secret.get_secret_value()) < 16 or not compare_digest(
        request.headers.get("authorization", "").encode(),
        ("Bearer " + secret.get_secret_value()).encode(),
    ):
        raise HTTPException(401, "Unauthorized.")
    from app.worker import run_once
    try:
        return {"status": "ok", "created": run_once(strict=True)}
    except Exception:
        logger.exception("Scheduled recurring job failed")
        raise HTTPException(503, "Scheduled job failed.")
