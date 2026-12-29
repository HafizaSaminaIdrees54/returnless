# Live demonstration runbook

## Local setup

Install the backend requirements in a virtual environment and start the API with `uvicorn app.main:app --reload --port 8000` from `backend`. Start the portal from `frontend/merchant-portal` with `npm ci` and `npm run dev`. The development proxy targets port 8000.

## Demonstration sequence

1. Open the portal and create a merchant account using a unique domain.
2. Open Products and inspect the seeded Oxford shirt and its size chart.
3. Open Account and integration to obtain the widget snippet. Use a local product page or the widget API to request a recommendation with height 175 cm, regular fit and chest 98 cm.
4. Show the recommended size and explanation. Submit fit feedback when the widget is available.
5. Import a CSV with the columns `order_id,sku,size,return_flag,return_reason`. Use SKU `OXF-001` and sizes present in the chart.
6. Open Analytics and review the imported return rates. Show the administrator's audit and merchant screens using a provisioned administrator account.
7. Run the automated tests if a live service is unavailable. Record the actual results and any limitations for the supervisor.

## Automated verification

From `backend` run `python -m pip install -r requirements-dev.txt` followed by `python -m pytest tests --cov=app.recommendation --cov-report=term-missing --cov-fail-under=70`.

From `frontend/merchant-portal` run `npm ci` and `npm run build`. The portal build also builds or uses the bundled customer widget.

## Production verification

Use the Vercel setup in `VERCEL.md`. In GitHub Actions, run **Production health** with the public HTTPS API and portal origins. Check signup, login, recommendation and imports in the deployed portal. Record the deployment URLs and results in the final report.

## Defense questions

Explain how ease is calculated, why tenant filters are required, how JWT expiration works and why confidence is heuristic. Explain the difference between verified training feedback and unverified feedback. Discuss the limitations of sample data.
