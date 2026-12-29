import os
from datetime import datetime, timedelta, timezone
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from passlib.context import CryptContext
from sqlalchemy.orm import Session
from .database import get_db
from .models import Tenant

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer = HTTPBearer()
SECRET = os.getenv("JWT_SECRET", "development-only-change-me")
if (os.getenv("VERCEL") == "1" or os.getenv("RETURNLESS_ENV") == "production") and (
    len(SECRET) < 32 or SECRET == "development-only-change-me"
):
    raise RuntimeError("Set JWT_SECRET to a random secret of at least 32 characters.")

def hash_password(value: str): return pwd_context.hash(value)
def verify_password(value: str, hashed: str): return pwd_context.verify(value, hashed)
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
