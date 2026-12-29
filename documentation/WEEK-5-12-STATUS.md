# Week 5–12 delivery status

This matrix records repository evidence and external actions. A completed code change does not establish a live deployment or faculty approval.

| Week | Repository evidence | Status |
| --- | --- | --- |
| 5 | Separate applications, SQLAlchemy schema, bcrypt signup/login, JWT, tenant and role checks, API isolation tests | Implemented and locally tested. GitHub branch rules require repository-admin configuration. |
| 6 | Measurement ranking in `backend/app/recommendation.py`, validated API, merchant portal and widget | Implemented and locally tested. |
| 7 | API smoke tests, demo runbook, mid-term report and slides in `documentation/reports` | Materials prepared. Live faculty demonstration and evaluation remain pending. |
| 8 | Gemini summaries, Resend email, Maps geocoding, Stripe Checkout and signed webhook, scheduled training, search and CSV/JSON imports | Implemented. Provider responses tested with mocks. Live API credentials and provider verification remain pending. |
| 9 | Protected admin workstation, audit logs, merchant status, analytics charts, responsive layouts and integration notifications | Implemented. Browser and device acceptance review remains recommended. |
| 10 | 20 passing automated tests, 100% statement coverage of the recommendation module, Bandit and dependency audits | Locally verified. CI enforces 70% core coverage. Full security assurance requires ongoing review. |
| 11 | Vercel configuration, PostgreSQL support, GitHub Actions CI and manual production health workflow | Configured in source. Live deployment and production checks remain pending until URLs and credentials are configured. |
| 12 | Final engineering report and viva slides in `documentation/reports` | Draft deliverables prepared. Add team details, align with the institution's rubric and complete the live defense. |

## Verification evidence

The local run used Python 3.13 and SQLite. All 20 tests passed. Coverage is statement coverage for `app.recommendation` alone. The portal and widget production builds passed.

The backend dependency audit initially identified vulnerable versions of FastAPI's Starlette dependency, PyJWT, python-multipart and pytest. The dependency versions were updated. A subsequent audit of the local virtual environment reported no known vulnerabilities. Both npm projects reported zero vulnerabilities. Bandit reported one low-severity finding for the local-only JWT default and no medium or high findings. Production rejects the default secret.

These results describe the local environment at the time of testing. CI must rerun the checks for each change. Live PostgreSQL, Vercel and provider credentials were unavailable for verification.

## GitHub branch protection

In the repository settings, open **Rules → Rulesets** and create a branch ruleset targeting `main`. Require pull requests and the `backend` and `frontend` checks from the ReturnLess CI workflow. Enable the ruleset after the checks have run at least once. Repository permissions and plan determine available controls.

## Deliverables

- `reports/Week-05-Report.docx`
- `reports/Mid-Term-Progress-Report.docx`
- `reports/Mid-Term-Progress-Slides.pptx`
- `reports/Final-Project-Report.docx`
- `reports/Final-Viva-Slides.pptx`

The reports use a general engineering structure because an institutional rubric and student details were not supplied. Add names, IDs, supervisor details and actual deployment URLs before submission.
