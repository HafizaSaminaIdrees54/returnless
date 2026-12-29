"""Optional, server-side provider integrations. Credentials never leave the API."""
import hashlib
import hmac
import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, quote, urlparse
from urllib.request import Request as URLRequest, HTTPRedirectHandler, build_opener

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .database import get_db
from .models import CheckoutRecord, OrderLine, Product, RecommendationEvent, Tenant
from .security import current_user, rate_limit

router = APIRouter(prefix="/api/v1/integrations", tags=["Integrations"])


def required(name):
    value = os.getenv(name, "")
    if not value:
        raise HTTPException(503, "This integration is not configured.")
    return value


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


provider_opener = build_opener(NoRedirect())
PROVIDER_HOSTS = {"generativelanguage.googleapis.com", "maps.googleapis.com", "api.resend.com", "api.stripe.com"}


def fetch_json(url, *, headers=None, data=None):
    target = urlparse(url)
    if target.scheme != "https" or target.hostname not in PROVIDER_HOSTS or target.port not in (None, 443):
        raise HTTPException(503, "Invalid provider configuration.")
    try:
        request = URLRequest(url, data=data, headers=headers or {})
        with provider_opener.open(request, timeout=12) as response:
            return json.loads(response.read(2_000_000))
    except (HTTPError, URLError, TimeoutError, ValueError, OSError):
        raise HTTPException(502, "The external provider is temporarily unavailable.")


def json_body(value):
    return json.dumps(value).encode()


def merchant_metrics(db, tenant_id):
    return {
        "products": db.query(Product).filter_by(tenant_id=tenant_id).count(),
        "orders": db.query(OrderLine).filter_by(tenant_id=tenant_id).count(),
        "returns": db.query(OrderLine).filter_by(tenant_id=tenant_id, returned=True).count(),
        "recommendations": db.query(RecommendationEvent).filter_by(tenant_id=tenant_id).count(),
    }


@router.get("/status")
def status(user: Tenant = Depends(current_user)):
    return {
        "gemini": bool(os.getenv("GEMINI_API_KEY")),
        "email": bool(os.getenv("RESEND_API_KEY") and os.getenv("RETURNLESS_EMAIL_FROM")),
        "maps": bool(os.getenv("GOOGLE_MAPS_API_KEY")),
        "payments": bool(os.getenv("STRIPE_SECRET_KEY") and os.getenv("STRIPE_PRICE_ID")
                         and os.getenv("STRIPE_WEBHOOK_SECRET") and os.getenv("RETURNLESS_PORTAL_URL")),
    }


@router.post("/insights")
def insights(request: Request, user: Tenant = Depends(current_user), db: Session = Depends(get_db)):
    rate_limit(request, "gemini", 10)
    key = required("GEMINI_API_KEY")
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    if not model.replace("-", "").replace(".", "").isalnum():
        raise HTTPException(503, "Invalid Gemini model configuration.")
    metrics = merchant_metrics(db, user.id)
    prompt = ("Summarize these aggregate apparel store metrics in three short actionable sentences. "
              "Do not invent causes or statistics. Metrics: " + json.dumps(metrics))
    data = fetch_json(
        f"https://generativelanguage.googleapis.com/v1beta/models/{quote(model)}:generateContent",
        headers={"Content-Type":"application/json", "x-goog-api-key":key},
        data=json_body({"contents":[{"parts":[{"text":prompt}]}]}),
    )
    try:
        summary = " ".join(part["text"] for part in data["candidates"][0]["content"]["parts"] if "text" in part)
    except (KeyError, IndexError, TypeError):
        summary = ""
    if not summary:
        raise HTTPException(502, "Gemini did not return a summary.")
    return {"summary":summary, "metrics":metrics}


class AddressIn(BaseModel):
    address: str = Field(min_length=5, max_length=250)


@router.post("/geocode")
def geocode(payload: AddressIn, request: Request, user: Tenant = Depends(current_user)):
    rate_limit(request, "maps", 20)
    key = required("GOOGLE_MAPS_API_KEY")
    query = urlencode({"address":payload.address, "key":key})
    data = fetch_json("https://maps.googleapis.com/maps/api/geocode/json?" + query)
    if data.get("status") == "ZERO_RESULTS":
        raise HTTPException(404, "Address not found.")
    if data.get("status") != "OK" or not data.get("results"):
        raise HTTPException(502, "Maps could not resolve this address.")
    result = data["results"][0]
    return {"address":result["formatted_address"], **result["geometry"]["location"]}


@router.post("/email-summary")
def email_summary(request: Request, user: Tenant = Depends(current_user), db: Session = Depends(get_db)):
    rate_limit(request, "email", 5)
    key, sender = required("RESEND_API_KEY"), required("RETURNLESS_EMAIL_FROM")
    metrics = merchant_metrics(db, user.id)
    data = fetch_json("https://api.resend.com/emails",
        headers={"Authorization":f"Bearer {key}", "Content-Type":"application/json"},
        data=json_body({"from":sender, "to":[user.email], "subject":"ReturnLess store summary",
                        "text":"Your store totals\n" + "\n".join(f"{k}: {v}" for k,v in metrics.items())}))
    return {"sent":bool(data.get("id"))}


@router.post("/checkout")
def checkout(request: Request, user: Tenant = Depends(current_user), db: Session = Depends(get_db)):
    rate_limit(request, "checkout", 10)
    key, price = required("STRIPE_SECRET_KEY"), required("STRIPE_PRICE_ID")
    required("STRIPE_WEBHOOK_SECRET")
    portal = required("RETURNLESS_PORTAL_URL").rstrip("/")
    if not portal.startswith("https://"):
        raise HTTPException(503, "A public HTTPS portal URL is required.")
    form = urlencode({"mode":"payment", "line_items[0][price]":price, "line_items[0][quantity]":1,
                      "success_url":portal + "/app/integrations?checkout=success",
                      "cancel_url":portal + "/app/integrations?checkout=cancelled",
                      "client_reference_id":str(user.id), "customer_email":user.email}).encode()
    data = fetch_json("https://api.stripe.com/v1/checkout/sessions",
                      headers={"Authorization":f"Bearer {key}", "Content-Type":"application/x-www-form-urlencoded"},
                      data=form)
    if not data.get("id") or not data.get("url"):
        raise HTTPException(502, "Stripe did not return a checkout session.")
    db.add(CheckoutRecord(tenant_id=user.id, session_id=data["id"], status="pending"))
    db.commit()
    return {"url":data["url"]}


def verify_stripe_signature(raw, signature, secret, now=None):
    try:
        parts = [part.split("=", 1) for part in signature.split(",")]
        timestamp = next(value for key,value in parts if key == "t")
        signatures = [value for key,value in parts if key == "v1"]
        if abs((time.time() if now is None else now) - int(timestamp)) > 300:
            return False
        expected = hmac.new(secret.encode(), timestamp.encode() + b"." + raw, hashlib.sha256).hexdigest()
        return any(hmac.compare_digest(expected, value) for value in signatures)
    except (ValueError, StopIteration, TypeError):
        return False


@router.post("/stripe-webhook", include_in_schema=False)
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    secret = required("STRIPE_WEBHOOK_SECRET")
    raw = await request.body()
    if len(raw) > 1_000_000 or not verify_stripe_signature(raw, request.headers.get("stripe-signature", ""), secret):
        raise HTTPException(400, "Invalid webhook signature.")
    try:
        event = json.loads(raw)
        if event.get("type") in {"checkout.session.completed", "checkout.session.async_payment_succeeded"}:
            session = event["data"]["object"]
            record = db.query(CheckoutRecord).filter_by(session_id=session["id"]).first()
            if record and session.get("payment_status") == "paid":
                record.status = "paid"
                db.commit()
    except (ValueError, KeyError, TypeError):
        raise HTTPException(400, "Invalid webhook payload.")
    return {"received":True}


@router.get("/payments")
def payments(user: Tenant = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.query(CheckoutRecord).filter_by(tenant_id=user.id).order_by(CheckoutRecord.id.desc()).limit(50)
    return [{"status":row.status, "created_at":row.created_at.isoformat()} for row in rows]
