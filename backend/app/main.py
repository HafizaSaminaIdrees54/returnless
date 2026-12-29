import asyncio, csv, io, json, os, secrets
from hmac import compare_digest
from urllib.parse import urlparse
from datetime import datetime, timedelta
from pathlib import Path
from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy import func, inspect, text
from sqlalchemy.orm import Session, selectinload
from .database import Base, engine, get_db, SessionLocal, schema_lock
from .models import AuditLog, BrandSizeMapping, OrderLine, Product, RecommendationEvent, RecommendationFeedback, RecommendationModel, SizeRow, Tenant, WidgetConfig
from .recommendation import score_recommendation
from .schemas import BrandSizeMappingIn, LoginIn, ProductIn, RecommendationFeedbackIn, RecommendationIn, SignupIn, TokenOut, WidgetConfigIn
from .security import admin_user, create_token, current_user, hash_password, verify_password, rate_limit
from .training import load_active_model, model_status, train_and_evaluate
from .integrations import router as integrations_router

app = FastAPI(title="ReturnLess API", version="1.0.0", description="Tenant-isolated recommendation and returns analytics API.")
app.include_router(integrations_router)
# The public widget has no cookies. Its recommendation request validates the
# requesting store's configured domain below; wildcard CORS permits a widget
# hosted on an external fashion storefront to complete its preflight request.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if request.url.path.startswith("/api/v1/auth/"):
        response.headers["Cache-Control"] = "no-store"
    return response

def serialize_product(p: Product):
    return {"id":p.id,"name":p.name,"sku":p.sku,"category":p.category,"description":p.description,"cut":p.cut,"stretch":p.stretch,"size_unit":p.size_unit or "cm","custom_measurements":p.custom_measurements or [],"size_rows":[{"id":r.id,"label":r.label,"chest":r.chest,"waist":r.waist,"hip":r.hip,"length":r.length,"inseam":r.inseam,"shoulder":r.shoulder,"measurements":r.measurements or {}} for r in p.size_rows]}
def user_out(t: Tenant): return {"id":t.id,"store_name":t.store_name,"domain":t.domain,"email":t.email,"full_name":t.full_name,"role":t.role,"store_key":t.store_key,"active":t.active}
def audit(db, tenant_id, actor, action, detail=None): db.add(AuditLog(tenant_id=tenant_id,actor=actor,action=action,detail=detail or {}))

@app.on_event("startup")
def startup():
    with schema_lock():
        initialize_database()
    if os.getenv("VERCEL") != "1":
        asyncio.get_running_loop().create_task(weekly_training_loop())

def initialize_database():
    Base.metadata.create_all(engine)
    migrate_size_chart_columns()
    db = SessionLocal()
    try:
        production = os.getenv("VERCEL") == "1" or os.getenv("RETURNLESS_ENV") == "production"
        admin_email = os.getenv("RETURNLESS_ADMIN_EMAIL") or ("" if production else "admin@returnless.local")
        admin_password = os.getenv("RETURNLESS_ADMIN_PASSWORD") or ("" if production else "AdminPass!2026")
        if bool(admin_email) != bool(admin_password):
            raise RuntimeError("Set both RETURNLESS_ADMIN_EMAIL and RETURNLESS_ADMIN_PASSWORD.")
        if admin_email and not db.query(Tenant).filter_by(email=admin_email.lower()).first():
            admin = Tenant(store_name="ReturnLess Admin", domain="returnless.local", full_name="System Administrator", email=admin_email.lower(), password_hash=hash_password(admin_password), role="admin", store_key="rl_admin", api_key_hash=hash_password(secrets.token_urlsafe(24)))
            db.add(admin); db.commit()
        refresh_default_widget_colors(db)
    finally: db.close()

def refresh_default_widget_colors(db):
    """Move stores still on the original teal defaults to the current palette.

    Stores that have ever saved their widget settings keep their colours.
    """
    customised = {tenant_id for (tenant_id,) in db.query(AuditLog.tenant_id).filter_by(action="widget.config_updated").distinct()}
    for config in db.query(WidgetConfig).filter_by(primary_color="#0f766e", background_color="#ffffff"):
        if config.tenant_id not in customised:
            config.primary_color, config.background_color = "#FF5A36", "#FFF6EC"
    db.commit()

def migrate_size_chart_columns():
    """Additive migration for existing SQLite/PostgreSQL catalogs."""
    with engine.begin() as connection:
        inspector = inspect(connection)
        model_columns = {column["name"] for column in inspector.get_columns("recommendation_models")}
        if "artifact_data" not in model_columns:
            binary_type = "BYTEA" if engine.dialect.name == "postgresql" else "BLOB"
            connection.execute(text(f"ALTER TABLE recommendation_models ADD COLUMN artifact_data {binary_type}"))
        product_columns = {column["name"] for column in inspector.get_columns("products")}
        size_columns = {column["name"] for column in inspector.get_columns("size_rows")}
        if "size_unit" not in product_columns:
            connection.execute(text("ALTER TABLE products ADD COLUMN size_unit VARCHAR(2) NOT NULL DEFAULT 'cm'"))
        if "custom_measurements" not in product_columns:
            connection.execute(text("ALTER TABLE products ADD COLUMN custom_measurements JSON"))
        if "measurements" not in size_columns:
            connection.execute(text("ALTER TABLE size_rows ADD COLUMN measurements JSON"))
        order_columns = {column["name"] for column in inspect(connection).get_columns("order_lines")}
        if "recommendation_event_id" not in order_columns:
            connection.execute(text("ALTER TABLE order_lines ADD COLUMN recommendation_event_id INTEGER"))
        event_columns = {column["name"] for column in inspect(connection).get_columns("recommendation_events")}
        additions = {
            "reference_gender": "VARCHAR(20) NOT NULL DEFAULT 'Unisex'",
            "reference_region": "VARCHAR(24) NOT NULL DEFAULT 'US'",
            "brand_mapping_id": "INTEGER",
            "body_ranges": "JSON",
            "candidate_features": "JSON",
            "engine_version": "VARCHAR(80) NOT NULL DEFAULT 'rule-based-v2'",
        }
        for name, definition in additions.items():
            if name not in event_columns:
                connection.execute(text(f"ALTER TABLE recommendation_events ADD COLUMN {name} {definition}"))

async def weekly_training_loop():
    while True:
        await asyncio.sleep(6 * 60 * 60)
        db = SessionLocal()
        try:
            latest = db.query(RecommendationModel).order_by(RecommendationModel.created_at.desc()).first()
            if latest is None or datetime.utcnow() - latest.created_at >= timedelta(days=7):
                train_and_evaluate(db)
        except Exception as exc:
            print(f"ReturnLess weekly model evaluation failed: {exc}")
        finally:
            db.close()

@app.get("/health")
def health(): return {"status":"healthy","service":"returnless-api"}

@app.get("/api/cron/train", include_in_schema=False)
def scheduled_training(request: Request, db: Session = Depends(get_db)):
    secret = os.getenv("CRON_SECRET", "")
    if not secret or not compare_digest(request.headers.get("authorization", ""), f"Bearer {secret}"):
        raise HTTPException(401, "Unauthorized")
    latest = db.query(RecommendationModel).order_by(RecommendationModel.created_at.desc()).first()
    if latest and datetime.utcnow() - latest.created_at < timedelta(days=7):
        return {"status": "not_due"}
    return train_and_evaluate(db)

@app.post("/api/v1/auth/signup", response_model=TokenOut, status_code=201)
def signup(payload: SignupIn, request: Request, db: Session = Depends(get_db)):
    rate_limit(request, "signup", 10)
    if db.query(Tenant).filter((Tenant.email == payload.email.lower()) | (Tenant.domain == payload.domain)).first(): raise HTTPException(409, "Email or store domain is already registered")
    tenant = Tenant(store_name=payload.store_name, domain=payload.domain.lower().replace("https://", "").replace("http://", "").rstrip("/"), full_name=payload.full_name, email=payload.email.lower(), password_hash=hash_password(payload.password), store_key="rl_"+secrets.token_urlsafe(14), api_key_hash=hash_password(secrets.token_urlsafe(32)), allowed_origins=payload.domain)
    db.add(tenant); db.flush(); db.add(WidgetConfig(tenant_id=tenant.id)); seed_catalogue(db, tenant); audit(db,tenant.id,tenant.email,"merchant.signup"); db.commit(); db.refresh(tenant)
    return {"access_token":create_token(tenant),"user":user_out(tenant)}

@app.post("/api/v1/auth/login", response_model=TokenOut)
def login(payload: LoginIn, request: Request, db: Session = Depends(get_db)):
    rate_limit(request, "login", 20)
    tenant = db.query(Tenant).filter(Tenant.email == payload.email.lower()).first()
    if not tenant or not verify_password(payload.password, tenant.password_hash): raise HTTPException(401, "Incorrect email or password")
    if not tenant.active: raise HTTPException(403, "This account has been suspended")
    audit(db, tenant.id, tenant.email, "auth.login"); db.commit()
    return {"access_token":create_token(tenant),"user":user_out(tenant)}

@app.get("/api/v1/auth/me")
def me(user: Tenant = Depends(current_user)): return user_out(user)

@app.get("/api/v1/products")
def products(q: str = "", category: str = "", user: Tenant = Depends(current_user), db: Session = Depends(get_db)):
    query = db.query(Product).options(selectinload(Product.size_rows)).filter(Product.tenant_id == user.id)
    if q: query = query.filter((Product.name.ilike(f"%{q}%")) | (Product.sku.ilike(f"%{q}%")))
    if category: query = query.filter(Product.category == category)
    return [serialize_product(p) for p in query.order_by(Product.id.desc()).all()]

@app.post("/api/v1/products", status_code=201)
def create_product(payload: ProductIn, user: Tenant = Depends(current_user), db: Session = Depends(get_db)):
    if db.query(Product).filter_by(tenant_id=user.id, sku=payload.sku).first(): raise HTTPException(409,"SKU already exists")
    product = Product(tenant_id=user.id, **payload.model_dump(exclude={"size_rows"})); db.add(product); db.flush()
    for row in payload.size_rows: db.add(SizeRow(product_id=product.id, **row.model_dump(exclude={"id"})))
    audit(db,user.id,user.email,"product.created",{"sku":product.sku}); db.commit(); db.refresh(product); return serialize_product(product)

@app.put("/api/v1/products/{product_id}")
def update_product(product_id: int, payload: ProductIn, user: Tenant = Depends(current_user), db: Session = Depends(get_db)):
    product = db.query(Product).options(selectinload(Product.size_rows)).filter_by(id=product_id,tenant_id=user.id).first()
    if not product: raise HTTPException(404,"Product not found")
    for key,value in payload.model_dump(exclude={"size_rows"}).items(): setattr(product,key,value)
    existing = {row.id: row for row in product.size_rows}
    retained_ids = set()
    for row_data in payload.size_rows:
        values = row_data.model_dump(exclude={"id"})
        current = existing.get(row_data.id) if row_data.id is not None else None
        if current is not None:
            for key, value in values.items(): setattr(current, key, value)
            retained_ids.add(current.id)
        else:
            db.add(SizeRow(product_id=product.id, **values))
    for row_id, current in existing.items():
        if row_id not in retained_ids: db.delete(current)
    audit(db,user.id,user.email,"product.updated",{"sku":product.sku}); db.commit(); db.expire(product,["size_rows"]); db.refresh(product); return serialize_product(product)

@app.delete("/api/v1/products/{product_id}", status_code=204)
def delete_product(product_id: int, user: Tenant = Depends(current_user), db: Session = Depends(get_db)):
    product = db.query(Product).filter_by(id=product_id,tenant_id=user.id).first()
    if not product: raise HTTPException(404,"Product not found")
    db.delete(product); audit(db,user.id,user.email,"product.deleted",{"id":product_id}); db.commit()

@app.post("/api/v1/products/import")
async def import_products(file: UploadFile = File(...), user: Tenant = Depends(current_user), db: Session = Depends(get_db)):
    rows = await parse_upload(file); accepted=[]; errors=[]
    for i, row in enumerate(rows, start=2):
        try:
            sku=str(row.get("sku","")).strip(); name=str(row.get("name","")).strip()
            if not sku or not name: raise ValueError("sku and name are required")
            if db.query(Product).filter_by(tenant_id=user.id,sku=sku).first(): raise ValueError("SKU already exists")
            p=Product(tenant_id=user.id,sku=sku,name=name,category=row.get("category","Apparel"),cut=row.get("cut","Regular"),stretch=str(row.get("stretch","")).lower() in {"true","yes","1"},description=row.get("description", "")); db.add(p); accepted.append(sku)
        except Exception as e: errors.append({"row":i,"error":str(e)})
    audit(db,user.id,user.email,"products.imported",{"accepted":len(accepted),"rejected":len(errors)}); db.commit(); return {"accepted":len(accepted),"rejected":len(errors),"errors":errors}

@app.get("/api/v1/widget-config")
def get_config(user: Tenant = Depends(current_user), db: Session = Depends(get_db)):
    return config_out(get_config_for(db,user.id))
@app.put("/api/v1/widget-config")
def put_config(payload: WidgetConfigIn, user: Tenant = Depends(current_user), db: Session = Depends(get_db)):
    config=get_config_for(db,user.id)
    for key,value in payload.model_dump().items(): setattr(config,key,value)
    audit(db,user.id,user.email,"widget.config_updated"); db.commit(); db.refresh(config); return config_out(config)

@app.get("/api/v1/public/widget-config/{store_key}")
def public_config(store_key:str, db:Session=Depends(get_db)):
    tenant=db.query(Tenant).filter_by(store_key=store_key,active=True).first()
    if not tenant: raise HTTPException(404,"Store not found")
    return config_out(get_config_for(db,tenant.id))

def request_origin_allowed(tenant: Tenant, request: Request):
    origin = request.headers.get("origin")
    # Local storefronts can use a merchant's chart during development.
    # Disable this exception in deployed environments with RETURNLESS_LOCAL_DEV=0.
    local_default = "0" if os.getenv("VERCEL") == "1" or os.getenv("RETURNLESS_ENV") == "production" else "1"
    if origin and os.getenv("RETURNLESS_LOCAL_DEV", local_default) == "1" and urlparse(origin).hostname in {"localhost", "127.0.0.1", "::1"}:
        return
    allowed = {entry.strip().replace("https://", "").replace("http://", "").rstrip("/").split(":")[0].lower() for entry in tenant.allowed_origins.split(",") if entry.strip()}
    if origin and origin != "null" and urlparse(origin).hostname not in allowed:
        raise HTTPException(403, "This origin is not allowed for the selected store")

def mapping_out(mapping: BrandSizeMapping):
    return {"id":mapping.id,"brand":mapping.brand,"gender":mapping.gender,"category":mapping.category,"region":mapping.region,"size_label":mapping.size_label,"chest_min":mapping.chest_min,"chest_max":mapping.chest_max,"waist_min":mapping.waist_min,"waist_max":mapping.waist_max,"hip_min":mapping.hip_min,"hip_max":mapping.hip_max,"measurement_unit":mapping.measurement_unit,"source":mapping.source,"source_url":mapping.source_url,"verified":mapping.verified,"created_at":mapping.created_at.isoformat() if mapping.created_at else None}

@app.get("/api/v1/public/product-context/{store_key}/{product_sku}")
def public_product_context(store_key:str, product_sku:str, db:Session=Depends(get_db)):
    tenant=db.query(Tenant).filter_by(store_key=store_key,active=True).first()
    if not tenant: raise HTTPException(404,"Store not found")
    product=db.query(Product).options(selectinload(Product.size_rows)).filter_by(tenant_id=tenant.id,sku=product_sku).first()
    if not product: raise HTTPException(404,"Product not found")
    return {"category":product.category,"available_sizes":[row.label for row in product.size_rows],"size_unit":product.size_unit or "cm"}

@app.get("/api/v1/public/brand-options/{store_key}/{product_sku}")
def public_brand_options(store_key:str, product_sku:str, gender:str="Unisex", region:str="US", db:Session=Depends(get_db)):
    tenant=db.query(Tenant).filter_by(store_key=store_key,active=True).first()
    if not tenant: raise HTTPException(404,"Store not found")
    product=db.query(Product).filter_by(tenant_id=tenant.id,sku=product_sku).first()
    if not product: raise HTTPException(404,"Product not found")
    charts=db.query(BrandSizeMapping).filter(BrandSizeMapping.verified.is_(True),func.lower(BrandSizeMapping.gender)==gender.lower(),func.lower(BrandSizeMapping.region)==region.lower(),func.lower(BrandSizeMapping.category)==product.category.lower()).order_by(BrandSizeMapping.brand,BrandSizeMapping.size_label).all()
    options={}
    for chart in charts: options.setdefault(chart.brand,[]).append(chart.size_label)
    return {"category":product.category,"brands":[{"brand":brand,"sizes":list(dict.fromkeys(sizes))} for brand,sizes in options.items()]}

@app.post("/api/v1/recommendations")
@app.post("/v1/recommendations")
def recommendation(payload: RecommendationIn, request: Request, db: Session = Depends(get_db)):
    rate_limit(request, "recommendation", 120)
    tenant=db.query(Tenant).filter_by(store_key=payload.store_key,active=True).first()
    if not tenant: raise HTTPException(404,"Store not found")
    request_origin_allowed(tenant,request)
    config=get_config_for(db,tenant.id)
    if not config.enabled: raise HTTPException(403,"Size recommendations are disabled")
    product=db.query(Product).options(selectinload(Product.size_rows)).filter_by(tenant_id=tenant.id,sku=payload.product_sku).first()
    if not product: raise HTTPException(404,"Product or size chart not found")
    if config.categories and product.category not in [x.strip() for x in config.categories.split(",")]: raise HTTPException(404,"Widget is unavailable for this category")
    mapping=None
    if payload.reference_brand:
        if not payload.reference_size: raise HTTPException(422,"Choose your usual size for the selected brand")
        mapping=db.query(BrandSizeMapping).filter(BrandSizeMapping.verified.is_(True),func.lower(BrandSizeMapping.brand)==payload.reference_brand.lower(),func.lower(BrandSizeMapping.gender)==payload.reference_gender.lower(),func.lower(BrandSizeMapping.region)==payload.reference_region.lower(),func.lower(BrandSizeMapping.category)==product.category.lower(),func.lower(BrandSizeMapping.size_label)==payload.reference_size.lower()).first()
        if not mapping: raise HTTPException(422,"No verified brand size chart matches this product category, gender, region, and size. Choose another brand or use body measurements.")
    elif not payload.body_measurements:
        raise HTTPException(422,"No verified brand chart is available. Enter body measurements to continue.")
    active_model,active_version=load_active_model(db)
    try: result=score_recommendation(product,payload.height_cm,payload.fit_preference,payload.reference_size,brand_mapping=mapping,body_measurements=payload.body_measurements,body_unit=payload.body_measurement_unit,model=active_model,model_version=active_version)
    except ValueError as e: raise HTTPException(422,str(e))
    event=RecommendationEvent(tenant_id=tenant.id,product_id=product.id,session_id=payload.session_id,height_cm=payload.height_cm,fit_preference=payload.fit_preference,reference_brand=payload.reference_brand or "Manual measurements",reference_size=payload.reference_size or "Manual",reference_gender=payload.reference_gender,reference_region=payload.reference_region,brand_mapping_id=mapping.id if mapping else None,body_ranges=result["body_ranges"],candidate_features=result["candidate_features"],recommended_size=result["recommended_size"],confidence=result["confidence"],engine_version=result["engine_version"])
    db.add(event); db.commit(); result["event_id"]=event.id; result["fit_note"]=result["explanation"]; return result

@app.post("/api/v1/recommendations/{event_id}/feedback")
def recommendation_feedback(event_id:int, store_key:str, payload:RecommendationFeedbackIn, request:Request, db:Session=Depends(get_db)):
    tenant=db.query(Tenant).filter_by(store_key=store_key,active=True).first()
    if not tenant: raise HTTPException(404,"Store not found")
    request_origin_allowed(tenant,request)
    event=db.query(RecommendationEvent).filter_by(id=event_id,tenant_id=tenant.id).first()
    if not event: raise HTTPException(404,"Recommendation not found")
    if db.query(RecommendationFeedback).filter_by(recommendation_event_id=event.id,source="customer").first(): raise HTTPException(409,"Feedback was already submitted for this recommendation")
    verified=False
    if payload.order_id:
        product=db.query(Product).filter_by(id=event.product_id,tenant_id=tenant.id).first()
        line=db.query(OrderLine).filter_by(tenant_id=tenant.id,order_id=payload.order_id.strip(),sku=product.sku,size=event.recommended_size).first() if product else None
        if not line: raise HTTPException(422,"No matching imported order was found for that order number and recommended size")
        verified=True
        line.recommendation_event_id=event.id
    feedback=RecommendationFeedback(tenant_id=tenant.id,recommendation_event_id=event.id,product_id=event.product_id,recommended_size=event.recommended_size,fit_preference=event.fit_preference,reference_brand=event.reference_brand,reference_size=event.reference_size,result=payload.result,source="customer",verified=verified,order_id=payload.order_id.strip() if payload.order_id else None)
    db.add(feedback); db.commit()
    return {"ok":True,"verified":verified,"message":"Thank you for your fit feedback."}

@app.post("/api/v1/recommendations/{event_id}/accept")
def accept(event_id:int, store_key:str, db:Session=Depends(get_db)):
    event=db.query(RecommendationEvent).join(Tenant).filter(RecommendationEvent.id==event_id,Tenant.store_key==store_key).first()
    if not event: raise HTTPException(404,"Recommendation not found")
    event.accepted=True; db.commit(); return {"ok":True}

@app.post("/api/v1/orders/import")
async def import_orders(file: UploadFile = File(...), user: Tenant = Depends(current_user), db: Session = Depends(get_db)):
    rows=await parse_upload(file); accepted=0; errors=[]
    known={sku for (sku,) in db.query(Product.sku).filter_by(tenant_id=user.id).all()}
    for i,row in enumerate(rows,start=2):
        try:
            oid=str(row.get("order_id","")).strip(); sku=str(row.get("sku","")).strip(); size=str(row.get("size","")).strip()
            if not oid or not sku or not size: raise ValueError("order_id, sku and size are required")
            if sku not in known: raise ValueError("unknown SKU")
            duplicate=db.query(OrderLine).filter_by(tenant_id=user.id,order_id=oid,sku=sku,size=size).first()
            if duplicate: raise ValueError("duplicate order line")
            flag=str(row.get("return_flag",row.get("returned",False))).lower() in {"true","yes","1"}
            reason=(row.get("return_reason") or "").strip()
            recommendation_id=str(row.get("recommendation_id") or "").strip()
            event=None
            if recommendation_id:
                event=db.query(RecommendationEvent).filter_by(id=int(recommendation_id),tenant_id=user.id).first()
                if not event: raise ValueError("recommendation_id does not belong to this store")
                product=db.query(Product).filter_by(id=event.product_id,tenant_id=user.id).first()
                if not product or product.sku!=sku: raise ValueError("recommendation_id does not match this product SKU")
            db.add(OrderLine(tenant_id=user.id,order_id=oid,sku=sku,size=size,returned=flag,return_reason=reason or None,recommendation_event_id=event.id if event else None)); accepted+=1
            result="too_small" if reason.lower() in {"too small","small","tight"} else "too_large" if reason.lower() in {"too large","large","loose"} else "perfect" if event and not flag and size==event.recommended_size else None
            if event and result and not db.query(RecommendationFeedback).filter_by(recommendation_event_id=event.id,source="merchant_order").first():
                db.add(RecommendationFeedback(tenant_id=user.id,recommendation_event_id=event.id,product_id=event.product_id,recommended_size=event.recommended_size,fit_preference=event.fit_preference,reference_brand=event.reference_brand,reference_size=event.reference_size,result=result,source="merchant_order",verified=True,order_id=oid))
        except Exception as e: errors.append({"row":i,"error":str(e)})
    audit(db,user.id,user.email,"orders.imported",{"accepted":accepted,"rejected":len(errors)}); db.commit(); return {"accepted":accepted,"rejected":len(errors),"errors":errors}

@app.get("/api/v1/analytics")
def analytics(user:Tenant=Depends(current_user),db:Session=Depends(get_db)):
    lines=db.query(OrderLine).filter_by(tenant_id=user.id).all(); events=db.query(RecommendationEvent).filter_by(tenant_id=user.id).all(); products=db.query(Product).filter_by(tenant_id=user.id).all()
    total=len(lines); returned=sum(x.returned for x in lines); size_returns=sum(x.returned and (x.return_reason or "").lower() in {"too small","too large","size","fit"} for x in lines)
    acceptance=[x for x in events if x.accepted is not None]
    product_rates=[]
    for p in products:
        subset=[x for x in lines if x.sku==p.sku]; rate=round(100*sum(x.returned for x in subset)/len(subset),1) if subset else None
        product_rates.append({"name":p.name,"sku":p.sku,"category":p.category,"orders":len(subset),"return_rate":rate})
    by_size={}; by_category={}
    for line in lines:
        by_size.setdefault(line.size,[0,0]); by_size[line.size][0]+=1; by_size[line.size][1]+=int(line.returned)
        category=next((p.category for p in products if p.sku==line.sku),"Uncategorised"); by_category.setdefault(category,[0,0]); by_category[category][0]+=1; by_category[category][1]+=int(line.returned)
    return {"kpis":{"total_products":len(products),"total_orders":total,"overall_return_rate":round(100*returned/total,1) if total else None,"size_return_rate":round(100*size_returns/total,1) if total else None,"recommendation_count":len(events),"acceptance_rate":round(100*sum(x.accepted for x in acceptance)/len(acceptance),1) if acceptance else None,"recommendation_accuracy":None},"product_rates":product_rates,"by_size":[{"label":k,"return_rate":round(100*v[1]/v[0],1)} for k,v in by_size.items()],"by_category":[{"label":k,"return_rate":round(100*v[1]/v[0],1)} for k,v in by_category.items()],"problematic":[x for x in product_rates if x["return_rate"] is not None and x["return_rate"]>=25]}

@app.get("/api/v1/analytics/export")
def export_csv(user:Tenant=Depends(current_user),db:Session=Depends(get_db)):
    data=analytics(user,db); buffer=io.StringIO(); writer=csv.writer(buffer); writer.writerow(["SKU","Product","Category","Orders","Return rate"])
    def safe_cell(value):
        if isinstance(value, str) and (value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(("=", "+", "-", "@"))):
            return "'" + value
        return value
    for item in data["product_rates"]: writer.writerow([safe_cell(v) for v in [item["sku"],item["name"],item["category"],item["orders"],item["return_rate"] if item["return_rate"] is not None else "Unavailable"]])
    audit(db,user.id,user.email,"analytics.exported"); db.commit(); return StreamingResponse(iter([buffer.getvalue()]),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=returnless-analytics.csv"})

@app.get("/api/v1/integration")
def integration(request:Request,user:Tenant=Depends(current_user),db:Session=Depends(get_db)):
    api_url = (os.getenv("RETURNLESS_PUBLIC_API_URL") or f"{str(request.base_url).rstrip('/')}/api/v1").rstrip("/")
    widget_url = os.getenv("RETURNLESS_WIDGET_URL") or "http://localhost:5173/returnless-widget.js"
    return {"store_key":user.store_key,"domain":user.domain,"allowed_origins":user.allowed_origins,"embed_code":f'<script async src="{widget_url}"></script>\n<returnless-fit store-key="{user.store_key}" product-sku="YOUR-SKU" api-url="{api_url}"></returnless-fit>'}

@app.get("/api/v1/feedback")
def merchant_feedback(user:Tenant=Depends(current_user),db:Session=Depends(get_db)):
    rows=db.query(RecommendationFeedback).filter_by(tenant_id=user.id).order_by(RecommendationFeedback.created_at.desc()).limit(500).all()
    products={product.id:product for product in db.query(Product).filter_by(tenant_id=user.id).all()}
    return [{"id":item.id,"recommendation_event_id":item.recommendation_event_id,"product_id":item.product_id,"product_name":products[item.product_id].name if item.product_id in products else "Deleted product","sku":products[item.product_id].sku if item.product_id in products else "","recommended_size":item.recommended_size,"fit_preference":item.fit_preference,"reference_brand":item.reference_brand,"reference_size":item.reference_size,"result":item.result,"source":item.source,"verified":item.verified,"order_id":item.order_id,"created_at":item.created_at.isoformat()} for item in rows]

@app.patch("/api/v1/feedback/{feedback_id}/verify")
def verify_merchant_feedback(feedback_id:int,user:Tenant=Depends(current_user),db:Session=Depends(get_db)):
    item=db.query(RecommendationFeedback).filter_by(id=feedback_id,tenant_id=user.id).first()
    if not item: raise HTTPException(404,"Feedback not found")
    item.verified=True; audit(db,user.id,user.email,"feedback.verified",{"feedback_id":feedback_id,"source":item.source}); db.commit()
    return {"ok":True,"verified":True}

@app.get("/api/v1/admin/brand-mappings")
def admin_brand_mappings(q:str="",admin:Tenant=Depends(admin_user),db:Session=Depends(get_db)):
    query=db.query(BrandSizeMapping)
    if q: query=query.filter((BrandSizeMapping.brand.ilike(f"%{q}%")) | (BrandSizeMapping.category.ilike(f"%{q}%")) | (BrandSizeMapping.region.ilike(f"%{q}%")))
    return [mapping_out(item) for item in query.order_by(BrandSizeMapping.brand,BrandSizeMapping.gender,BrandSizeMapping.category,BrandSizeMapping.region,BrandSizeMapping.size_label).limit(2000).all()]

@app.post("/api/v1/admin/brand-mappings",status_code=201)
def create_brand_mapping(payload:BrandSizeMappingIn,admin:Tenant=Depends(admin_user),db:Session=Depends(get_db)):
    item=BrandSizeMapping(**payload.model_dump()); db.add(item)
    try: db.commit()
    except Exception as exc: db.rollback(); raise HTTPException(409,"A mapping with this brand, gender, category, region, and size already exists") from exc
    audit(db,None,admin.email,"brand_mapping.created",{"brand":item.brand,"size":item.size_label}); db.commit(); return mapping_out(item)

@app.put("/api/v1/admin/brand-mappings/{mapping_id}")
def update_brand_mapping(mapping_id:int,payload:BrandSizeMappingIn,admin:Tenant=Depends(admin_user),db:Session=Depends(get_db)):
    item=db.query(BrandSizeMapping).filter_by(id=mapping_id).first()
    if not item: raise HTTPException(404,"Brand mapping not found")
    for key,value in payload.model_dump().items(): setattr(item,key,value)
    try: db.commit()
    except Exception as exc: db.rollback(); raise HTTPException(409,"This brand chart row already exists") from exc
    audit(db,None,admin.email,"brand_mapping.updated",{"id":mapping_id}); db.commit(); return mapping_out(item)

@app.delete("/api/v1/admin/brand-mappings/{mapping_id}",status_code=204)
def delete_brand_mapping(mapping_id:int,admin:Tenant=Depends(admin_user),db:Session=Depends(get_db)):
    item=db.query(BrandSizeMapping).filter_by(id=mapping_id).first()
    if not item: raise HTTPException(404,"Brand mapping not found")
    audit(db,None,admin.email,"brand_mapping.deleted",{"id":mapping_id}); db.delete(item); db.commit()

@app.post("/api/v1/admin/brand-mappings/import")
async def import_brand_mappings(file:UploadFile=File(...),admin:Tenant=Depends(admin_user),db:Session=Depends(get_db)):
    rows=await parse_upload(file); accepted=0; errors=[]
    numeric={"chest_min","chest_max","waist_min","waist_max","hip_min","hip_max"}
    for index,row in enumerate(rows,start=2):
        try:
            data=dict(row)
            for key in numeric:
                if data.get(key) in {"",None}: data[key]=None
                elif data.get(key) is not None: data[key]=float(data[key])
            data["verified"]=str(data.get("verified","")).strip().lower() in {"true","yes","1","verified"}
            payload=BrandSizeMappingIn(**data)
            if db.query(BrandSizeMapping).filter_by(brand=payload.brand,gender=payload.gender,category=payload.category,region=payload.region,size_label=payload.size_label).first(): raise ValueError("duplicate brand/category/region/size row")
            db.add(BrandSizeMapping(**payload.model_dump())); accepted+=1
        except Exception as exc: errors.append({"row":index,"error":str(exc)})
    audit(db,None,admin.email,"brand_mappings.imported",{"accepted":accepted,"rejected":len(errors)}); db.commit()
    return {"accepted":accepted,"rejected":len(errors),"errors":errors}

@app.get("/api/v1/admin/model")
def admin_model_status(admin:Tenant=Depends(admin_user),db:Session=Depends(get_db)):
    status=model_status(db)
    status["versions"]=[{"version":row.version,"algorithm":row.algorithm,"status":row.status,"accuracy":row.accuracy,"sample_count":row.sample_count,"metrics":row.metrics,"created_at":row.created_at.isoformat(),"activated_at":row.activated_at.isoformat() if row.activated_at else None} for row in db.query(RecommendationModel).order_by(RecommendationModel.created_at.desc()).limit(20).all()]
    return status

@app.post("/api/v1/admin/model/retrain")
def admin_retrain_model(admin:Tenant=Depends(admin_user),db:Session=Depends(get_db)):
    result=train_and_evaluate(db); audit(db,None,admin.email,"model.training_attempt",result); db.commit(); return result

@app.get("/api/v1/admin/overview")
def admin_overview(admin:Tenant=Depends(admin_user),db:Session=Depends(get_db)):
    tenants=db.query(Tenant).filter(Tenant.role=="merchant").all(); return {"total_merchants":len(tenants),"active_stores":sum(t.active for t in tenants),"total_recommendations":db.query(RecommendationEvent).count(),"api_error_rate":0,"model":{"version":"rule-based-v1","status":"ready","accuracy":None}}
@app.get("/api/v1/admin/merchants")
def admin_merchants(admin:Tenant=Depends(admin_user),db:Session=Depends(get_db)): return [user_out(x) for x in db.query(Tenant).filter(Tenant.role=="merchant").order_by(Tenant.created_at.desc()).all()]
@app.patch("/api/v1/admin/merchants/{tenant_id}/status")
def toggle_merchant(tenant_id:int, admin:Tenant=Depends(admin_user),db:Session=Depends(get_db)):
    tenant=db.query(Tenant).filter_by(id=tenant_id,role="merchant").first()
    if not tenant: raise HTTPException(404,"Merchant not found")
    tenant.active=not tenant.active; audit(db,admin.id,admin.email,"admin.merchant_status",{"merchant":tenant.email,"active":tenant.active}); db.commit(); return user_out(tenant)
@app.get("/api/v1/admin/audit-logs")
def logs(admin:Tenant=Depends(admin_user),db:Session=Depends(get_db)):
    return [{"id":x.id,"actor":x.actor,"action":x.action,"detail":x.detail,"created_at":x.created_at} for x in db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(100)]

def get_config_for(db, tenant_id):
    config=db.query(WidgetConfig).filter_by(tenant_id=tenant_id).first()
    if not config: config=WidgetConfig(tenant_id=tenant_id); db.add(config); db.flush()
    return config
def config_out(c): return {"primary_color":c.primary_color,"background_color":c.background_color,"font":c.font,"radius":c.radius,"language":c.language,"units":c.units,"confidence_threshold":c.confidence_threshold,"enabled":c.enabled,"categories":c.categories,"ab_enabled":c.ab_enabled,"traffic_percentage":c.traffic_percentage}
async def parse_upload(file):
    content=await file.read(20*1024*1024+1)
    if len(content)>20*1024*1024: raise HTTPException(413,"Files must be smaller than 20 MB")
    filename=(file.filename or "").lower()
    try:
        if filename.endswith(".json"):
            data=json.loads(content)
            rows=data if isinstance(data,list) else data.get("rows") if isinstance(data,dict) else None
        elif filename.endswith(".csv"):
            rows=list(csv.DictReader(io.StringIO(content.decode("utf-8-sig"))))
        else:
            raise HTTPException(415,"Please upload a CSV or JSON file")
        if not isinstance(rows,list) or len(rows)>10000 or not all(isinstance(row,dict) for row in rows):
            raise HTTPException(422,"Upload must contain at most 10,000 object rows")
        return rows
    except (UnicodeDecodeError,json.JSONDecodeError,csv.Error): raise HTTPException(422,"Invalid CSV or JSON upload")
    raise HTTPException(415,"Please upload a CSV or JSON file")
def seed_catalogue(db, tenant):
    product=Product(tenant_id=tenant.id,name="Essential Cotton Oxford",sku="OXF-001",category="Shirts",description="A breathable everyday Oxford shirt.",cut="Regular",stretch=False); db.add(product); db.flush()
    for label,chest,length in [("S",96,70),("M",104,72),("L",112,74),("XL",120,76)]: db.add(SizeRow(product_id=product.id,label=label,chest=chest,length=length,shoulder=44+(chest-96)/8))
