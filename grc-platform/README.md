# GRC Angola — Enterprise GRC SaaS Platform

Governance, Risk & Compliance platform for **Angolan critical infrastructure
and oil & gas upstream/midstream operators**. Multi-tenant Streamlit
application over PostgreSQL with Row-Level Security, an OpenRouter-backed AI
gateway with outbound data scrubbing, and Portuguese-language regulatory
reporting (CNC Decreto 263/25 · Lei 7/17 · Lei 22/11).

## Architecture

```
grc-platform/
├── main.py                     # Entry point — routes every rerun through the state guard
├── utils/
│   ├── router.py               # Session state machine, role navigation, auditor guard
│   ├── auth.py                 # bcrypt auth, lockout after 5 failures
│   ├── audit.py                # SHA-256 hash-chained immutable ledger writes
│   ├── sanitizer.py            # Outbound scrubbing (IPs, oil blocks, asset tags)
│   ├── pii_masking.py          # Angolan BI + phone masking (Lei 22/11)
│   ├── scoring.py              # CSPI score + 30-day drift detection
│   └── geo.py                  # 250 m onsite-audit verification (haversine)
├── database/
│   ├── schema.sql              # Full DDL: 8 domains + indexes + risk monetization trigger
│   ├── rls_policies.sql        # Tenant isolation via app.current_tenant_id
│   └── connection.py           # Pool (5–50 conns, 15 s timeout, 30 s keep-alive) + SET LOCAL
├── services/
│   ├── openrouter_client.py    # Fallback matrix: Claude 3.5 Sonnet → GPT-4o → Llama 3.3 70B
│   ├── risk_engine.py          # Tri-impact exposure, Brent/BNA downtime index, APD penalties
│   ├── licensing.py            # Asset allowance gate + multi-currency invoices
│   ├── protocol_profiler.py    # Modbus/DNP3/OPC-UA threat notes
│   ├── field_encryption.py     # Fernet fields, keys from tenant Key Vault / CloudHSM
│   └── scheduled_jobs.py       # Daily NVD sync, CSPI snapshots, retention purge
├── views/                      # Streamlit pages (login, dashboard, assets, risks, MOC,
│                               #  compliance, AI assistant, TPRM, incidents, telemetry,
│                               #  billing, CNC auditor)
├── api/telemetry_api.py        # FastAPI webhook: POST /api/v1/telemetry/submit (Bearer token)
├── reports/pdf_export.py       # ReportLab audit book + CNC incident packet (Portuguese)
├── data/frameworks.json        # IEC 62443 ↔ ISO 27001 ↔ Decreto 263/25 / Lei 7/17 mappings
└── tests/test_core_logic.py    # Unit tests for the pure-logic layers
```

## Setup

1. **Database** (PostgreSQL 14+):
   ```bash
   createdb grc_platform
   psql grc_platform -f database/schema.sql
   psql grc_platform -f database/rls_policies.sql
   ```
2. **Secrets**: copy `.streamlit/secrets.toml.example` to
   `.streamlit/secrets.toml` and fill in the OpenRouter key and database
   credentials. Copy `.env.example` to `.env` for the API sidecar and jobs.
3. **Install & run**:
   ```bash
   pip install -r requirements.txt
   streamlit run main.py                                   # main application
   uvicorn api.telemetry_api:app --port 8100               # telemetry webhook sidecar
   python -m services.scheduled_jobs                       # daily cron entry point
   ```
4. **Tests**:
   ```bash
   python -m pytest tests/ -v
   ```

## Key security behaviors

- **Routing guard** re-runs on every Streamlit interaction: unauthenticated
  sessions are forced to LOGIN; `CNC_Auditor` sessions can never reach
  `ASSET_EDIT`, `RISK_DELETE`, or `BILLING`.
- **Tenant isolation** is enforced in the database: every transaction opens
  with `SET LOCAL app.current_tenant_id`, and RLS policies (with
  `FORCE ROW LEVEL SECURITY`) apply to every table.
- **Four-eyes gate**: mitigations touching Purdue Level 0–2 assets are stored
  as `Under_MOC_Review` and stay locked until a CISO countersigns.
- **Immutable ledger**: audit entries are SHA-256 hash-chained per tenant and
  a database trigger rejects UPDATE/DELETE outright.
- **Outbound scrubbing**: IPs, `Bloco N` identifiers, and asset tags are
  regex-replaced before any prompt leaves for OpenRouter; automatic model
  fallback covers 429/5xx failures.

## Operational notes

- Purdue Level 0/1 devices cannot be registered without a Level 2 supervisory
  parent (no orphan controllers).
- Asset creation is blocked when the tenant's licensing-tier allowance is
  exhausted and the user is redirected to the upgrade page.
- Onsite audits submitted from >250 m away are logged as
  *"Auditoria Remota Não Verificada"*.
- Risk financial exposure (`likelihood × avg(impacts) × 850,000 Kz`) is
  computed by a database trigger; the form shows a live preview using the
  same formula.
