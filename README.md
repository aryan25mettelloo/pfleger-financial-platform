# Pfleger Healthcare Financial Platform

Private, local-first financial management platform. This repository is the first
working increment: authentication and roles, audit logging, a review-gated Marg
ERP import pipeline, and a dashboard based only on approved imported records.
It does not contain real Pfleger financial information.

## What works in this increment

- FastAPI backend, SQLAlchemy data model, PostgreSQL deployment, SQLite local mode.
- Argon2 password hashing, signed expiring access tokens, administrator and
  finance-employee permissions.
- Admin-provisioned accounts and an audit trail for account and import actions.
- CSV/XLSX upload with prioritized column-name detection, input validation,
  duplicate checks, batch results, and administrator approval.
- Marg partywise sales workbooks stored as fixed-width report text in one Excel
  column are supported. Sales and sale returns are routed separately; Wastage
  rows are excluded from sales and identified in the batch warning.
- Dashboard totals and monthly sales series use approved records only. Unapproved
  imports never flow into financial KPIs.
- A clearly synthetic CSV is included for a safe first run.

This is not yet a production accounting system. Bank reconciliation, supplier
commitments, physical inventory, GST filings, customer ageing, forecasting,
notifications, and AI analysis are intentionally not represented as working
features yet. The Marg integration currently uses file imports; API/database
connectivity is not assumed and must be confirmed for the company's Marg setup.

## Architecture

```text
Browser (React + TypeScript + Tailwind)
           | Bearer token over private HTTPS/local network
           v
FastAPI service -- SQLAlchemy --> PostgreSQL (Docker) / SQLite (local)
           |
           +-- Pandas + OpenPyXL: CSV/XLSX validation and normalization
```

### First-increment data model

- `users`: unique login, Argon2 hash, role, active state.
- `import_batches`: source filename, dataset type, submitter, row counts,
  validation report, pending/approved/rejected state, approver and timestamp.
- `financial_transactions`: normalized source row, date, parties, product,
  quantities, source amounts, deterministic fingerprint and batch relationship.
- `audit_logs`: actor, event, entity, timestamp, and non-secret JSON details.

All imported rows belong to an import batch. Approval is an explicit action;
dashboard queries join only approved batches. Fingerprints prevent repeat imports
from creating duplicate transactions.

## Run locally (Windows PowerShell)

Requirements: Python 3.11+, Node.js 20+, and npm. PostgreSQL is optional for local
development; SQLite is used when `DATABASE_URL` is omitted.

```powershell
Set-Location C:\Aryan\masters\PflegerFinancialPlatform
Copy-Item .env.example .env
```

Edit `.env` and set unique `JWT_SECRET_KEY` and `POSTGRES_PASSWORD` values (the
PostgreSQL password is needed only for Docker; both should be long random values).
Generate a value with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
Then:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
python -m app.cli create-admin
uvicorn app.main:app --reload --app-dir backend
```

In another terminal:

```powershell
Set-Location C:\Aryan\masters\PflegerFinancialPlatform\frontend
npm.cmd install
npm.cmd run dev
```

Open `http://localhost:5173`, then sign in with the administrator account you
created. The API docs are available at `http://localhost:8000/docs` in local
development only.

### Run the tests

```powershell
Set-Location C:\Aryan\masters\PflegerFinancialPlatform
.\.venv\Scripts\Activate.ps1
python -m pytest backend\tests -q
```

Tests use an isolated SQLite database and synthetic rows; they do not touch the
configured application database.

## Docker deployment

Set unique long random `JWT_SECRET_KEY` and `POSTGRES_PASSWORD` values in `.env`,
then run:

```powershell
docker compose up --build -d
docker compose exec backend python -m app.cli create-admin
```

Frontend: `http://localhost:8080`. PostgreSQL is bound to the local machine only.
Do not expose these ports to the public internet. Put the application behind a
properly configured private network/reverse proxy with HTTPS before remote use.
Backups, restore drills, monitoring, and production hardening are still required.

## Using the import workflow

1. Sign in as an administrator or finance employee.
2. Open **Imports**, select a report type and upload a CSV or XLSX export.
3. Check the detected column mapping and row counts; invalid rows reject the
   batch and return row-level error details.
4. An administrator reviews and approves the batch before it affects dashboard
   totals. Rejected/invalid imports do not partially write transactions.
5. Re-imports are deduplicated against previously accepted source rows.
   Identical rows within a single source file are retained as separate records;
   repeating that same file does not create another copy.

Required source data: a transaction date and an amount column. The supported
fixed-width Marg partywise sales report includes its two-line header and maps
sales, sale returns, and Wastage by report type. Wastage is intentionally not
counted as sales; inventory write-off tracking is not implemented yet. Optional recognized
columns include invoice/document number, customer/supplier, product, quantity,
taxable amount, tax amount, and HQ. Review exports carefully: different Marg
reports may define "amount" differently. This increment stores imported source
amounts as reported and does not infer tax treatment, COGS, profit, or cash.

## Use the Marg partywise report in Excel Power Query

The reusable query is in `power-query/MargPartywiseSales.pq`. In Excel, open the
workbook, choose **Data → Get Data → From Other Sources → Blank Query**, open
**Advanced Editor**, and replace the query with the contents of that file. The
query reads the workbook at the `FilePath` value near the top; update it if the
workbook is in a different location. Choose **Close & Load To… → Table → New
worksheet** to keep the original sheet unchanged and create a parsed sheet.

The output preserves Sales, Sale Return, and Wastage rows, labels each with an
`Import Category`, and provides a signed `Net Sales Impact` for sales and
returns. Wastage and unknown types are not counted as net sales. The M script
contains no workbook transaction rows; do not commit the workbook itself to a
public repository.

## Optional Streamlit demo (synthetic data only)

This is a separate, read-only demo dashboard. It reads only
`samples/marg_sales_synthetic.csv`; it has no upload control, login system, or
connection to the React/FastAPI application. Do not add real company data to
this demo or deploy it publicly.

Run locally on Windows from the repository root:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r streamlit_demo\requirements.txt
.\.venv\Scripts\python.exe -m streamlit run streamlit_demo\streamlit_app.py
```

Open `http://localhost:8501`. Run its focused tests with:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s streamlit_demo -p "test_*.py" -v
```

To host this demo on Streamlit Community Cloud, connect the private GitHub
repository, choose branch `main` and app file
`streamlit_demo/streamlit_app.py`, then ensure the app is set to **Private** and
invite only the intended viewers. The demo has no secrets to configure. Private
hosting still means code and synthetic data are processed by a third-party host;
review its current access and free-tier limits before proceeding. Never grant
the app access to real workbooks or credentials.

## Security and operations notes

- Never put bank/ERP passwords or secrets in frontend code or uploaded files.
- Use a unique `JWT_SECRET_KEY`; never use `.env.example` values in deployment.
- Use HTTPS for all non-local access, restrict network exposure, and rotate
  credentials when staff access changes.
- Keep backups encrypted and test restore procedures before production use.
- Financial totals require reconciliation against accountant-approved records
  before business reliance. No synthetic data is presented as company data.

## Planned increments

1. Foundation, identity, audit, dashboard and verified Marg-file import (current).
2. Source-specific sales/purchase/return mappings and reconciliation controls.
3. Bank statement import, classification review and transfer matching.
4. Inventory, manufacturing, employee/sample workflows.
5. Customer outstanding, GST approval and cash forecast.
6. Scheduled jobs, alerts and automation execution logs.
7. Evidence-linked AI assistant over approved data only.
8. Reconciliation testing, security review, backup/restore and private deployment.
