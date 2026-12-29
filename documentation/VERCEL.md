# Deploy ReturnLess on Vercel

Deploy two projects from the same GitHub repository. Use a separate PostgreSQL database for production and previews. Existing local SQLite data is not copied automatically.

## 1. Database

Provision a hosted PostgreSQL database and obtain its connection string. A pooled SQLAlchemy-compatible URL is recommended. The database user needs permission to create and alter tables during startup. Require TLS using your provider's connection settings.

## 2. API project

Import the repository into Vercel with these settings.

- Root Directory `backend`
- Framework Preset FastAPI
- Build and output settings left at defaults

Set these environment variables before deploying.

| Variable | Value |
| --- | --- |
| `DATABASE_URL` | Hosted PostgreSQL connection string |
| `JWT_SECRET` | Random secret of at least 32 characters |
| `CRON_SECRET` | Separate random secret of at least 32 characters |
| `RETURNLESS_ADMIN_EMAIL` | Your administrator email |
| `RETURNLESS_ADMIN_PASSWORD` | A strong unique administrator password |

The administrator is created on first startup when both admin variables are set. Existing passwords are unchanged. Remove the bootstrap password after the account has been created. Never use the local demo credentials in production.

Deploy and check the API deployment URL at `/health`. Note the stable production API URL.

## 3. Portal project

Import the same repository again with these settings.

- Root Directory `frontend/merchant-portal`
- Framework Preset Vite
- The portal includes a bundled customer widget. Enabling **Include source files outside of the Root Directory in the Build Step** lets the build refresh it from the sibling widget source.
- Build Command `npm run build`
- Output Directory `dist`

Set `VITE_API_URL` to the API URL followed by `/api/v1`, for example `https://your-api.vercel.app/api/v1`. This value is public and is embedded at build time. Redeploy the portal after changing it.

## 4. Widget URLs

In the API project's environment variables, set `RETURNLESS_PUBLIC_API_URL` to the API URL including `/api/v1` and `RETURNLESS_WIDGET_URL` to the portal URL followed by `/returnless-widget.js`. Redeploy the API. The merchant account page will then generate the correct embed snippet.

## 5. Verify

Open the portal, create a merchant account, and test login, product charts, analytics and the widget preview. Sign in with the bootstrap administrator to check administration. The API has a weekly scheduled training request at 04:00 UTC Sunday, protected by `CRON_SECRET`. Scheduled execution depends on your Vercel plan and production deployment. Training can also be triggered from the administrator page.

Model artifacts are stored in PostgreSQL for persistence across function instances. For large training datasets, monitor function duration and bundle size in Vercel. Run training on a dedicated worker if it exceeds your plan's function limits. Schema changes currently run at startup. Review migrations and back up the database before upgrading an existing production installation.
