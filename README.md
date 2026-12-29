# ReturnLess

ReturnLess is a multi-tenant fit and returns platform for fashion merchants.

## Applications

- `backend/` — FastAPI API, SQLite local database, verified brand-size references, measurement-based recommendations, outcome feedback, and optional supervised size ranking.
- `frontend/merchant-portal/` — React merchant and administrator portal.
- `frontend/customer-widget/` — independent Shadow DOM widget for product pages.

For Vercel deployment, see [Vercel deployment guide](documentation/VERCEL.md).

For milestone evidence and outstanding actions, see the [Week 5–12 status](documentation/WEEK-5-12-STATUS.md). The [demo runbook](documentation/DEMO-RUNBOOK.md), [provider setup](documentation/PROVIDERS.md) and [reports and slides](documentation/reports/) support the final defense.

## Run locally

1. Start the API in PowerShell:

   ```powershell
   cd backend
   py -3.13 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   Copy-Item .env.example .env
   uvicorn app.main:app --reload --port 8000
   ```

   The default database is `backend/returnless.db`. Set `DATABASE_URL` in the environment to use PostgreSQL; the models and additive schema migration support both SQLite and PostgreSQL. Set a private `JWT_SECRET` before using the portal outside local development. New model artifacts are stored in the database.

2. In a second terminal, run `npm install` and `npm run dev` in `frontend/merchant-portal`.
3. Build or preview the customer widget independently with `npm install` and `npm run build` in `frontend/customer-widget`. The compiled script is `frontend/customer-widget/dist/returnless-widget.js`.

The seeded local administrator is `admin@returnless.local` / `AdminPass!2026`. Change the password and credentials before deployment. New merchant accounts receive their own demo catalogue and API keys.

## Recommendation data and operation

- Recommendations compare verified brand body-size ranges (or customer-entered measurements) with the merchant's saved garment measurements, fit preference, product cut, stretch, and available length data. The engine only recommends sizes present in that product's chart.
- Brand charts are reference data and are not guessed. An administrator can add source-backed rows or import CSV/JSON under **Admin → Brand size charts**. Verify the source before enabling a row. The customer widget lists only verified charts that match product category, gender, and region; when no chart is available, it offers manual body measurements.
- Customers can report whether a suggestion was too small, right, or too large. Merchants can review feedback under **Fit feedback**. Feedback is training-eligible when linked to an imported order or marked verified by a merchant. For automatic order linkage, include `recommendation_id` in the order-import CSV alongside `order_id,sku,size,return_flag,return_reason`.
- The transparent measurement-based ranker stays active until there are at least 30 distinct verified recommendation outcomes. The weekly job trains a versioned scikit-learn ranking model, evaluates it on a held-out set against the current rule baseline, and activates it only when it does not score worse. Insufficient data, unavailable training dependencies, or a rejected evaluation leaves the current engine active. Administrators can review versions and request an evaluation under **Admin → Model management**.
- Existing products and size charts are preserved by additive startup migrations. Product measurements are stored in their existing size-chart rows; recommendation events retain the body ranges and candidate features needed for evaluation and model training.

The recommender uses the merchant's category and size-chart data. Keep chart measurements and units accurate, and use official brand sizing sources when adding reference mappings.
