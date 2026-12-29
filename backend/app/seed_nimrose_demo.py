"""Add missing Nimrose sample charts to the local database.

Run from backend with: python -m app.seed_nimrose_demo
Measurements are illustrative garment circumferences in cm. Replace them
with actual garment measurements in the merchant portal before selling.
Existing products and charts are left untouched.
"""
from .database import SessionLocal
from .models import Product, SizeRow, Tenant, WidgetConfig

STORE_KEY = "rl_pwKzQ6i0x6xfCac-iyM"
PRODUCTS = [
    ("PK-SK-001", "Noor Embroidered Lawn Shalwar Kameez"),
    ("PK-SK-002", "Zariya Chikankari Cotton Suit"),
    ("PK-SK-003", "Gulbahar Printed Lawn Shalwar Kameez"),
]
SAMPLE_ROWS = [
    ("S", 96, 86, 104, 104),
    ("M", 104, 94, 112, 107),
    ("L", 112, 102, 120, 110),
    ("XL", 120, 110, 128, 113),
]


def main():
    with SessionLocal() as db:
        tenant = db.query(Tenant).filter_by(email="nimrose@gmail.com", active=True).first()
        if not tenant:
            raise SystemExit("Nimrose merchant account was not found. No changes made.")
        tenant.store_name = "NimroseAttire"
        tenant.full_name = "Nimra"
        tenant.domain = "localhost"
        tenant.allowed_origins = "localhost,127.0.0.1"
        config = db.query(WidgetConfig).filter_by(tenant_id=tenant.id).first()
        if not config:
            db.add(WidgetConfig(tenant_id=tenant.id, enabled=True))
        else:
            config.enabled = True
            config.categories = ""
        print(f"Local account linked. Store key: {tenant.store_key}")
        for sku, name in PRODUCTS:
            if db.query(Product).filter_by(tenant_id=tenant.id, sku=sku).first():
                print(f"{sku}: already exists, skipped")
                continue
            product = Product(tenant_id=tenant.id, sku=sku, name=name,
                              category="Shalwar Kameez", size_unit="cm",
                              cut="Regular", stretch=False,
                              description="Local demo chart. Replace sample measurements with actual garment measurements.")
            db.add(product)
            db.flush()
            for label, chest, waist, hip, length in SAMPLE_ROWS:
                db.add(SizeRow(product_id=product.id, label=label, chest=chest,
                               waist=waist, hip=hip, length=length))
            print(f"{sku}: added sample chart")
        db.commit()


if __name__ == "__main__":
    main()
