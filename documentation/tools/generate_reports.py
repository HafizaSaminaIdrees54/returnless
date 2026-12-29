"""Generate editable academic reports. Run with python-docx installed."""
from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

OUT = Path(__file__).resolve().parents[1] / "reports"
OUT.mkdir(parents=True, exist_ok=True)

def report(title, subtitle):
    d = Document()
    section = d.sections[0]
    section.top_margin = section.bottom_margin = Inches(1)
    section.left_margin = section.right_margin = Inches(1)
    style = d.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(12)
    style.paragraph_format.space_after = Pt(6)
    for name in ("Title", "Heading 1", "Heading 2"):
        d.styles[name].font.name = "Times New Roman"
        d.styles[name].font.color.rgb = RGBColor.from_string("14453D")
    d.add_heading(title, 0)
    d.add_paragraph(subtitle)
    d.add_paragraph("ReturnLess | Final Year Project")
    footer = section.footer.paragraphs[0]
    footer.alignment = 1
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer._p.append(field)
    return d

def section(d, title, body):
    d.add_heading(title, level=1)
    for paragraph in body:
        d.add_paragraph(paragraph)

def table(d, rows):
    t = d.add_table(rows=0, cols=len(rows[0]))
    t.style = "Table Grid"
    for row in rows:
        cells = t.add_row().cells
        for cell, text in zip(cells, row):
            cell.text = text

week5 = report("Week 5 Report", "Project scaffolding and core authentication")
section(week5, "Objective", [
    "ReturnLess helps apparel merchants recommend sizes using garment charts and shopper measurements. This milestone establishes the application structure and tenant-aware authentication.",
    "The repository separates the FastAPI service, React merchant portal and independent customer widget. Git tracks source and lockfiles while excluding local databases, environment secrets and the separate NimroseAttire demo."
])
section(week5, "Implementation", [
    "Signup validates merchant details, hashes passwords with bcrypt and creates a tenant with its own store key. Login verifies the password and issues a time-limited signed JWT. Protected endpoints resolve the current tenant from the token and enforce administrator access separately.",
    "SQLAlchemy supports local SQLite and hosted PostgreSQL. Startup creates tables and applies additive schema changes. Production requires a private JWT secret and a persistent database. Database-backed request limits protect login and signup."
])
section(week5, "Verification and handoff", [
    "The API test suite exercises signup, login, invalid tokens, tenant isolation and administrator denial for merchant accounts. Run the tests from the backend directory using the commands in the deployment and testing guide.",
    "GitHub branch protection must be enabled by a repository administrator. The CI workflow supplies checks that can be required for merges. Faculty submission and approval remain manual."
])
week5.save(OUT / "Week-05-Report.docx")

mid = report("Mid-Term Progress Report", "Week 7 milestone and prototype demonstration")
section(mid, "Problem and scope", [
    "Online apparel shoppers often lack a reliable way to compare their measurements with a merchant's size chart. ReturnLess provides a fit recommendation and gives merchants visibility into imported returns.",
    "The prototype includes merchant authentication, product charts, a storefront widget and analytics. Recommendations rank sizes present in the merchant's chart."
])
section(mid, "Vertical slice", [
    "A merchant creates an account and receives a demo catalogue. A shopper supplies height, fit preference and measurements or a verified brand size. The API validates the input, ranks chart rows and stores a recommendation event.",
    "The shopper can submit fit feedback. Merchants can import order records and review return rates by size and product. Tenant identifiers constrain merchant queries."
])
section(mid, "Demonstration procedure", [
    "Start the API and portal using the README instructions. Create a merchant account, inspect the Oxford shirt chart, and run a recommendation through the widget or API. Show the recorded recommendation and import a small order file.",
    "Show the analytics page and explain how the rule-based score uses ease, cut, stretch and available length. Confidence is a heuristic. The optional trained model requires verified outcomes.",
    "Automated smoke tests cover the API journey. A faculty live demonstration and evaluation must be conducted and recorded by the project team."
])
mid.save(OUT / "Mid-Term-Progress-Report.docx")

final = report("ReturnLess Final Project Report", "Engineering report and viva preparation")
section(final, "Abstract", [
    "ReturnLess is a multi-tenant apparel fit and returns platform. It connects a merchant portal, a customer widget and a FastAPI service through a relational database. The system provides explainable size recommendations and summarizes imported return records.",
    "The implementation includes optional provider integrations and an automated delivery workflow. Live provider credentials, cloud deployment and faculty evaluation require separate verification."
])
section(final, "1. Introduction and objectives", [
    "The project addresses uncertainty in online apparel sizing. Its objectives are to compare garment measurements with shopper preferences, preserve merchant data isolation and make return patterns visible.",
    "The system is an academic prototype. Its recommendation confidence is a heuristic and its effectiveness requires evaluation using real verified outcomes."
])
final.add_page_break()
section(final, "2. Requirements and architecture", [
    "Merchants manage products, size charts, order imports and widget settings. Administrators manage merchants, verified brand mappings and model evaluation. Shoppers request recommendations and can provide fit feedback.",
    "The React portal and standalone widget call the FastAPI JSON API. SQLAlchemy persists tenants, products, size rows, recommendation events, feedback and audit records. Local development uses SQLite. Vercel requires hosted PostgreSQL.",
    "JWT bearer tokens identify authenticated users. The API resolves tenant membership from the database and checks the administrator role on protected routes."
])
final.add_page_break()
section(final, "3. Recommendation method", [
    "The engine converts measurements to centimetres and estimates a body range from a verified chart or direct measurements. For each available garment size it compares garment ease with the requested fit and adjusts for cut and stretch.",
    "The score decreases as measurement error grows. Length information contributes when comparable chart values exist. Rows without matching dimensions are excluded. The selected size comes from the actual product chart.",
    "A logistic regression ranker can be evaluated after sufficient verified feedback. The training process compares held-out performance with a baseline and records accepted or rejected versions."
])
final.add_page_break()
section(final, "4. Secondary modules", [
    "CSV and JSON imports support product and order workflows. Search and category filtering help merchants browse products. The administrator workstation exposes merchant status, audit records and model management.",
    "Optional integrations provide Gemini summaries of aggregate metrics, Google Maps address lookup, Resend email summaries and Stripe hosted checkout. Provider keys are held on the server. Stripe payment status is updated through a signed webhook.",
    "Scheduled model evaluation is configured for Vercel. Local development also runs a periodic check. Provider calls return controlled errors when unavailable."
])
final.add_page_break()
section(final, "5. Testing and security", [
    "The automated suite covers measurement conversion, ranking, incomplete charts, model fallback, authentication, tenant isolation, input validation, imports, cron authorization and webhook signatures.",
    "The local test run measured 100% statement coverage of app/recommendation.py. This is coverage of the core module, not the entire backend. The CI workflow enforces a 70% minimum for that module.",
    "Security controls include bcrypt password hashing, expiring JWTs, tenant filters, role checks, request limits and provider signature verification. Static scanning and dependency audits are included in CI. Security review remains an ongoing activity."
])
final.add_page_break()
section(final, "6. Deployment and operations", [
    "The portal and API deploy as separate Vercel projects. The API uses a hosted PostgreSQL connection string and private secrets. The portal build compiles the customer widget and requires access to its sibling source directory.",
    "GitHub Actions runs tests, builds and security checks. A manual production health workflow checks the API health route, portal, widget and SPA navigation after deployment.",
    "Production credentials and external provider accounts must be configured by the deployment owner. Live service checks and branch protection require access to the respective dashboards."
])
final.add_page_break()
section(final, "7. Evaluation and limitations", [
    "The implementation demonstrates an end-to-end software workflow using sample data. No reduction in actual return rates is claimed. A future study should compare outcomes on verified orders and report sample size and uncertainty.",
    "The rule engine depends on accurate garment measurements. Missing or inconsistent charts can reduce usefulness. External AI summaries are advisory and should be reviewed by the merchant.",
    "Training and third-party services require operational monitoring. Provider charges and cloud usage depend on account configuration. A live defense and supervisor sign-off remain the team's responsibility."
])
section(final, "8. References and evidence", [
    "Repository evidence includes backend/app/recommendation.py, backend/tests, .github/workflows and documentation/VERCEL.md. The deployment guide describes environment configuration.",
    "Provider documentation is available from Google AI Studio, Google Maps Platform, Resend, Stripe, Vercel and Neon. The project uses their documented server interfaces."
])
final.save(OUT / "Final-Project-Report.docx")
