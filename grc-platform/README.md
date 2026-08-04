# GRC Angola — Enterprise GRC SaaS Platform

Governance, Risk & Compliance platform for **Angolan critical infrastructure
and oil & gas upstream/midstream operators**. Multi-tenant Streamlit
application over PostgreSQL with Row-Level Security, an OpenRouter-backed AI
gateway with outbound data scrubbing, and Portuguese-language regulatory
reporting (CNC Decreto 263/25 · Lei 7/17 · Lei 22/11).

## The four surfaces

**There is no self-registration anywhere.** Accounts are born from a signed
contract, provisioned in the control plane. Each surface is a separate
application on a separate domain with its own identity realm and cookie
scope — **no session is ever shared between surfaces**, so compromising one
cannot reach the others. Never serve the admin plane on the client app's
domain behind a "super admin" role.

| Surface | Domain | Who | Authentication |
|---|---|---|---|
| Public site | `makelaelite.com` | Anyone | None (`public_site/index.html`) |
| Control plane / CRM | `admin.makelaelite.com` | Provider staff only | Own realm (`staff_users`), TOTP in-app + physical-key MFA at the fronting proxy, IP allowlist, no client SSO |
| Client application | `{client}.makelaelite.com` or sovereign instance | Licensed operator | Local accounts with mandatory MFA (OIDC/SAML SSO is the integration point) |
| Third-party portal | `portal.makelaelite.com` | Client's suppliers | Single-use time-boxed link; no accounts, no app access |

### Client account lifecycle

1. **Commercial (CRM)** — demo request becomes a contact; nothing is
   provisioned before the pipeline reaches *Contrato_Assinado*.
2. **Provisioning (control plane)** — staff creates the organization:
   company, NIF, deployment profile (SaaS/sovereign), data region,
   contracted modules, user/asset allowances, validity dates, support tier.
   The system issues the Ed25519-signed license.
3. **First-admin invite** — one single-use token valid 72 h; first session
   forces MFA before anything else. **The provider never creates any other
   client user** — from here the client's `Org_Admin` invites their people.
4. **Safeguards** — two break-glass emergency accounts per organization
   (strong credential shown once, use triggers immediate alerts to the
   client admin and the control plane, semi-annual revalidation); a
   persistent warning whenever fewer than two active admins exist; support
   access that is requested by staff, approved by the client admin,
   temporary, scoped, and logged action-by-action in the client's own
   audit ledger.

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
   psql grc_platform -f database/002_account_architecture.sql
   ```
   Create the three roles described at the top of
   `002_account_architecture.sql` (`grc_app` RLS-bound; `grc_auth` and
   `grc_ctrl` with BYPASSRLS for pre-auth lookups and the control plane)
   and set `DATABASE_AUTH_USER`/`DATABASE_AUTH_PASSWORD` accordingly.
2. **Secrets**: copy `.streamlit/secrets.toml.example` to
   `.streamlit/secrets.toml` and fill in the OpenRouter key and database
   credentials. Copy `.env.example` to `.env` for the API sidecar and jobs.
3. **Install & run** (each surface is its own process — deploy them behind
   separate domains so cookies and sessions can never mix):
   ```bash
   pip install -r requirements.txt
   streamlit run main.py                                   # client application
   streamlit run control_plane/admin_app.py --server.port 8600   # control plane (admin.)
   streamlit run portal_app/portal.py --server.port 8700         # third-party portal
   uvicorn api.telemetry_api:app --port 8100               # telemetry webhook sidecar
   python -m services.scheduled_jobs                       # daily cron entry point
   # public_site/index.html is static — serve from any web server/CDN
   ```
   Generate the license-signing keypair once:
   ```bash
   python -c "from services.license_signing import generate_keypair; \
              priv, pub = generate_keypair(); print(priv); print(pub)"
   ```
4. **Tests**:
   ```bash
   python -m pytest tests/ -v
   ```

   Bootstrap the first staff account (the staff realm has no
   self-registration either):
   ```bash
   python -m control_plane.create_staff admin@makelaelite.com "Nome" Platform_Admin
   ```

## Public page choices

`public_site/index.html` deliberately: states in the open that there is no
automatic registration (for critical-infrastructure buyers this is
reassurance, not friction); carries **no client logos or testimonials** —
instead a sectors band and a live audit-chain verification panel that
demonstrates the feature rather than claiming it; and uses the product's own
sober visual language so the demo never looks like a different product than
the one sold. **Pricing is intentionally absent** — for license sales to
operators with variable scope, publish at most a per-tier "from" band if a
public-sector buyer requires one to open procurement.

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
