import os
import hashlib
import hmac
import time
from datetime import datetime, timedelta, timezone
import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from passlib.context import CryptContext
from sqlalchemy.orm import Session
from .database import get_db, engine
from .models import Tenant, RateLimitCounter

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer = HTTPBearer()
SECRET = os.getenv("JWT_SECRET", "development-only-change-me")
if (os.getenv("VERCEL") == "1" or os.getenv("RETURNLESS_ENV") == "production") and (
    len(SECRET) < 32 or SECRET == "development-only-change-me"
):
    raise RuntimeError("Set JWT_SECRET to a random secret of at least 32 characters.")

def hash_password(value: str): return pwd_context.hash(value)
def verify_password(value: str, hashed: str):
    if len(value.encode("utf-8")) > 72:
        return False
    return pwd_context.verify(value, hashed)

def rate_limit(request: Request, scope: str, limit: int):
    """A database-backed fixed window shared by serverless instances."""
    from sqlalchemy import case
    if engine.dialect.name == "postgresql":
        from sqlalchemy.dialects.postgresql import insert
    elif engine.dialect.name == "sqlite":
        from sqlalchemy.dialects.sqlite import insert
    else:
        raise RuntimeError("Unsupported rate-limit database")
    address = request.client.host if request.client else "unknown"
    digest = hmac.new(SECRET.encode(), address.encode(), hashlib.sha256).hexdigest()
    key = f"{scope}:{digest}"
    window = int(time.time()) // 60
    table = RateLimitCounter.__table__
    statement = insert(table).values(key=key, window=window, count=1)
    statement = statement.on_conflict_do_update(
        index_elements=[table.c.key],
        set_={"window": window, "count": case((table.c.window == window, table.c.count + 1), else_=1)},
    ).returning(table.c.count)
    with engine.begin() as connection:
        count = connection.execute(statement).scalar_one()
    if count > limit:
        raise HTTPException(429, "Too many requests. Try again in a minute.", headers={"Retry-After":"60"})
def create_token(tenant: Tenant):
    payload = {"sub": str(tenant.id), "role": tenant.role, "exp": datetime.now(timezone.utc) + timedelta(minutes=int(os.getenv("ACCESS_TOKEN_MINUTES", "15")))}
    return jwt.encode(payload, SECRET, algorithm="HS256")
def current_user(credentials: HTTPAuthorizationCredentials = Depends(bearer), db: Session = Depends(get_db)):
    try: payload = jwt.decode(credentials.credentials, SECRET, algorithms=["HS256"])
    except jwt.PyJWTError: raise HTTPException(status_code=401, detail="Invalid or expired session")
    tenant = db.get(Tenant, int(payload["sub"]))
    if not tenant or not tenant.active: raise HTTPException(status_code=403, detail="Account is unavailable")
    return tenant
def admin_user(user: Tenant = Depends(current_user)):
    if user.role != "admin": raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator access required")
    return user
