import hashlib
import hmac
import io
import json

import pytest


@pytest.fixture(scope="module")
def api(tmp_path_factory):
    from fastapi.testclient import TestClient
    env = pytest.MonkeyPatch()
    database = tmp_path_factory.mktemp("api") / "test.db"
    env.setenv("DATABASE_URL", "sqlite:///" + database.as_posix())
    env.setenv("JWT_SECRET", "test-secret-for-automated-tests-only")
    env.setenv("CRON_SECRET", "test-cron-secret")
    env.setenv("STRIPE_WEBHOOK_SECRET", "test-webhook-secret")
    env.delenv("VERCEL", raising=False)
    env.delenv("RETURNLESS_ENV", raising=False)
    from app.main import app
    from app.database import engine
    with TestClient(app) as client:
        yield client
    engine.dispose()
    env.undo()


def signup(api, suffix):
    response = api.post("/api/v1/auth/signup", json={
        "store_name":"Store " + suffix, "domain":suffix + ".example.com",
        "full_name":"Store Owner", "email":suffix + "@example.com", "password":"test-password-123",
    })
    assert response.status_code == 201, response.text
    data = response.json()
    return data["user"], {"Authorization":"Bearer " + data["access_token"]}


def test_auth_and_tenant_isolation(api):
    first, a = signup(api, "alpha")
    second, b = signup(api, "beta")
    assert api.get("/health").status_code == 200
    assert api.get("/api/v1/products").status_code in (401, 403)
    assert api.get("/api/v1/admin/overview", headers=a).status_code == 403
    products = api.get("/api/v1/products", headers=a).json()
    other = api.get("/api/v1/products", headers=b).json()
    assert products and other and products[0]["id"] != other[0]["id"]
    assert api.delete("/api/v1/products/" + str(other[0]["id"]), headers=a).status_code == 404
    assert api.post("/api/v1/auth/login", json={"email":first["email"],"password":"wrong"}).status_code == 401
    assert api.post("/api/v1/auth/login", json={"email":first["email"],"password":"test-password-123"}).status_code == 200
    assert api.get("/api/v1/auth/me", headers={"Authorization":"Bearer invalid"}).status_code == 401


def test_recommendation_vertical_slice(api):
    user, headers = signup(api, "gamma")
    payload = {"store_key":user["store_key"],"product_sku":"OXF-001","height_cm":175,
               "fit_preference":"Regular","body_measurements":{"chest":98},"session_id":"test-session"}
    assert api.post("/api/v1/recommendations", json=payload, headers={"Origin":"https://evil.example"}).status_code == 403
    response = api.post("/api/v1/recommendations", json=payload, headers={"Origin":"https://gamma.example.com"})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["recommended_size"] in ["S","M","L","XL"]
    assert result["event_id"]
    assert api.post(f"/api/v1/recommendations/{result['event_id']}/accept",
                    params={"store_key":user["store_key"]}).status_code == 200
    assert api.post("/api/v1/recommendations", json={**payload,"height_cm":5}).status_code == 422
    assert api.get("/api/v1/analytics", headers=headers).status_code == 200


def test_import_validation_and_cron(api):
    _, headers = signup(api, "delta")
    file = ("orders.csv", io.BytesIO(b"order_id,sku,size,return_flag\n1,OXF-001,M,true\n2,UNKNOWN,M,false\n"), "text/csv")
    response = api.post("/api/v1/orders/import", headers=headers, files={"file":file})
    assert response.status_code == 200
    assert response.json()["accepted"] == 1
    assert response.json()["rejected"] == 1
    assert api.get("/api/cron/train").status_code == 401
    assert api.get("/api/cron/train", headers={"Authorization":"Bearer test-cron-secret"}).status_code == 200


def test_integrations_and_webhook(api, monkeypatch):
    _, headers = signup(api, "epsilon")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert api.get("/api/v1/integrations/status", headers=headers).status_code == 200
    assert api.post("/api/v1/integrations/insights", headers=headers).status_code == 503
    raw = json.dumps({"type":"unhandled"}).encode()
    import time
    stamp = str(int(time.time()))
    signature = hmac.new(b"test-webhook-secret", stamp.encode() + b"." + raw, hashlib.sha256).hexdigest()
    assert api.post("/api/v1/integrations/stripe-webhook", content=raw).status_code == 400
    assert api.post("/api/v1/integrations/stripe-webhook", content=raw,
                    headers={"Stripe-Signature":f"t={stamp},v1={signature}"}).status_code == 200


def test_provider_signature_expiry():
    from app.integrations import verify_stripe_signature
    assert not verify_stripe_signature(b"{}", "t=1,v1=bad", "secret", now=500)
    assert not verify_stripe_signature(b"{}", "invalid", "secret", now=1)


def test_configured_providers(api, monkeypatch):
    import app.integrations as providers
    _, headers = signup(api, "zeta")
    for name in ("GEMINI_API_KEY", "RESEND_API_KEY", "RETURNLESS_EMAIL_FROM",
                 "GOOGLE_MAPS_API_KEY", "STRIPE_SECRET_KEY", "STRIPE_PRICE_ID",
                 "STRIPE_WEBHOOK_SECRET", "RETURNLESS_PORTAL_URL"):
        monkeypatch.setenv(name, "https://portal.example.com" if name == "RETURNLESS_PORTAL_URL" else "test")
    def fake_fetch(url, **kwargs):
        if "generativelanguage" in url:
            return {"candidates":[{"content":{"parts":[{"text":"Review imported returns."}]}}]}
        if "maps.googleapis" in url:
            return {"status":"OK","results":[{"formatted_address":"Test Street","geometry":{"location":{"lat":1,"lng":2}}}]}
        if "resend" in url:
            return {"id":"email-test"}
        return {"id":"cs_test","url":"https://checkout.stripe.com/test"}
    monkeypatch.setattr(providers, "fetch_json", fake_fetch)
    assert all(api.get("/api/v1/integrations/status", headers=headers).json().values())
    assert api.post("/api/v1/integrations/insights", headers=headers).json()["summary"]
    assert api.post("/api/v1/integrations/geocode", headers=headers, json={"address":"Test Street"}).json()["lat"] == 1
    assert api.post("/api/v1/integrations/email-summary", headers=headers).json()["sent"]
    assert api.post("/api/v1/integrations/checkout", headers=headers).json()["url"].startswith("https://")
    assert api.get("/api/v1/integrations/payments", headers=headers).json()[0]["status"] == "pending"


def test_rate_limit(api):
    from fastapi import HTTPException
    from starlette.requests import Request
    from app.security import rate_limit
    request = Request({"type":"http","client":("rate-limit-test", 1234),"headers":[]})
    rate_limit(request, "test", 1)
    with pytest.raises(HTTPException) as error:
        rate_limit(request, "test", 1)
    assert error.value.status_code == 429


def test_domain_validation(api):
    data = {"store_name":"Domain Store", "domain":"https://domain.example.com/",
            "full_name":"Domain Owner", "email":"domain@example.com", "password":"test-password-123"}
    response = api.post("/api/v1/auth/signup", json=data)
    assert response.status_code == 201
    assert response.json()["user"]["domain"] == "domain.example.com"
    assert api.post("/api/v1/auth/signup", json={**data, "domain":"domain.example.com"}).status_code == 409
    assert api.post("/api/v1/auth/signup", json={**data, "domain":"https://example.com/path"}).status_code == 422
