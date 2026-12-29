# External integrations

All integrations are optional and run on the backend. The merchant portal shows their configuration status under **External integrations**. The core recommendation engine works without provider credentials.

## Gemini

Set `GEMINI_API_KEY` and optionally `GEMINI_MODEL` in the API environment. The summary action sends aggregate counts only. Review generated text before using it in decisions.

## Email

Set `RESEND_API_KEY` and `RETURNLESS_EMAIL_FROM` using a verified sender domain. The email summary action sends to the signed-in merchant's account email.

## Maps

Set `GOOGLE_MAPS_API_KEY` with the Geocoding API enabled and appropriate restrictions. The lookup action sends the entered store address to Google and returns coordinates.

## Payments

Set `STRIPE_SECRET_KEY`, `STRIPE_PRICE_ID`, `STRIPE_WEBHOOK_SECRET` and `RETURNLESS_PORTAL_URL`. Use a Stripe test-mode price and key for demonstrations. Configure the webhook endpoint at `https://YOUR-API/api/v1/integrations/stripe-webhook` for checkout session completion and asynchronous payment success. The API verifies signatures and records paid sessions. A redirect alone never marks a payment paid.

## Operations

Store secrets only in server environment settings. Never prefix secrets with `VITE_`. Provider requests can incur charges. Set provider budgets and quotas, use test mode where available, and confirm your account's limits before enabling live services. Provider tests in the repository use mocks and do not establish live credentials.
