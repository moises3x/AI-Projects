-- Migration 002: Account architecture — contract-born accounts, four surfaces.
--
-- Principles applied here:
--   * No self-registration: accounts exist only after a signed contract,
--     provisioned from the control plane (separate app, separate realm).
--   * Single first-admin invite (72 h, single-use); the provider never
--     creates any further client users.
--   * Two break-glass emergency accounts per organization, semi-annual
--     revalidation, usage alerts to both client admin and control plane.
--   * Support access is requested by staff, approved by the client admin,
--     temporary, scoped, and logged in the client's own audit ledger.
--
-- Deployment roles (run manually per environment):
--   CREATE ROLE grc_app  LOGIN PASSWORD '...';              -- client app, RLS-bound
--   CREATE ROLE grc_auth LOGIN PASSWORD '...' BYPASSRLS;    -- login/token lookups only
--   CREATE ROLE grc_ctrl LOGIN PASSWORD '...' BYPASSRLS;    -- control plane only
-- Grant staff tables (staff_users, crm_contacts, staff_notifications) to
-- grc_ctrl exclusively — the client app role must have no grants on them.

-- Tenants: contract & license profile set at provisioning time
ALTER TABLE tenants
    ADD COLUMN deployment_profile VARCHAR(20) DEFAULT 'SaaS'
        CHECK (deployment_profile IN ('SaaS', 'Sovereign')),
    ADD COLUMN data_region VARCHAR(50) DEFAULT 'Angola-Luanda',
    ADD COLUMN contracted_modules TEXT DEFAULT 'core',
    ADD COLUMN max_user_allowance INT DEFAULT 25,
    ADD COLUMN license_valid_from DATE,
    ADD COLUMN license_valid_until DATE,
    ADD COLUMN support_tier VARCHAR(20) DEFAULT 'Standard'
        CHECK (support_tier IN ('Standard', 'Premium', 'Mission_Critical')),
    ADD COLUMN license_signature TEXT;

-- Users: MFA state, Org_Admin role, break-glass marker
ALTER TABLE users
    ADD COLUMN mfa_secret VARCHAR(64),
    ADD COLUMN mfa_enabled BOOLEAN DEFAULT FALSE,
    ADD COLUMN is_emergency_account BOOLEAN DEFAULT FALSE,
    ADD COLUMN emergency_revalidated_at TIMESTAMP WITH TIME ZONE;

ALTER TABLE users DROP CONSTRAINT users_role_check;
ALTER TABLE users ADD CONSTRAINT users_role_check CHECK (role IN
    ('Org_Admin', 'CISO', 'Asset_Manager', 'OT_Engineer', 'Compliance_Officer', 'CNC_Auditor'));

-- Control-plane staff (separate identity realm; never mixed with client users)
CREATE TABLE staff_users (
    staff_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    role VARCHAR(50) CHECK (role IN ('Platform_Admin', 'Sales', 'Support')),
    mfa_secret VARCHAR(64),
    mfa_enabled BOOLEAN DEFAULT FALSE,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- CRM pipeline: nothing is provisioned before Contrato_Assinado
CREATE TABLE crm_contacts (
    contact_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    company_name VARCHAR(255) NOT NULL,
    contact_name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL,
    phone VARCHAR(50),
    sector VARCHAR(100),
    pipeline_stage VARCHAR(50) DEFAULT 'Contacto' CHECK (pipeline_stage IN
        ('Contacto', 'Qualificacao', 'Proposta', 'Contrato_Assinado', 'Perdido')),
    notes TEXT,
    provisioned_tenant_id UUID REFERENCES tenants(tenant_id) ON DELETE SET NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Single-use invites (first admin from provisioning; afterwards only the
-- client's Org_Admin invites their own people). Only the token hash is
-- stored; the lookup happens pre-authentication via the grc_auth role, so
-- this table carries no RLS.
CREATE TABLE user_invites (
    invite_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    email VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL CHECK (role IN
        ('Org_Admin', 'CISO', 'Asset_Manager', 'OT_Engineer', 'Compliance_Officer', 'CNC_Auditor')),
    token_hash VARCHAR(64) NOT NULL UNIQUE,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    used_at TIMESTAMP WITH TIME ZONE,
    invited_by_admin UUID REFERENCES users(user_id),
    invited_by_staff UUID REFERENCES staff_users(staff_id),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Support access: staff requests, client admin approves, always temporary
CREATE TABLE support_access_requests (
    request_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    staff_id UUID REFERENCES staff_users(staff_id),
    scope TEXT NOT NULL,
    reason TEXT NOT NULL,
    status VARCHAR(20) DEFAULT 'Pending' CHECK (status IN
        ('Pending', 'Approved', 'Denied', 'Revoked', 'Expired')),
    requested_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    decided_by UUID REFERENCES users(user_id),
    decided_at TIMESTAMP WITH TIME ZONE,
    expires_at TIMESTAMP WITH TIME ZONE
);

-- Control-plane alert inbox (emergency-account usage, license expiry, …)
CREATE TABLE staff_notifications (
    notification_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID,
    severity VARCHAR(20) DEFAULT 'Info' CHECK (severity IN ('Info', 'Warning', 'Critical')),
    message TEXT NOT NULL,
    acknowledged BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Third-party portal: single-use, time-boxed survey links; vendors never
-- get application accounts. Token hash only; pre-auth lookup, no RLS.
CREATE TABLE vendor_portal_links (
    link_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    assessment_id UUID REFERENCES vendor_assessments(assessment_id) ON DELETE CASCADE,
    token_hash VARCHAR(64) NOT NULL UNIQUE,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    used_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_invites_tenant ON user_invites(tenant_id);
CREATE INDEX idx_support_tenant_status ON support_access_requests(tenant_id, status);
CREATE INDEX idx_portal_links_assessment ON vendor_portal_links(assessment_id);
CREATE INDEX idx_crm_stage ON crm_contacts(pipeline_stage);

-- RLS for the tenant-scoped additions
ALTER TABLE support_access_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE support_access_requests FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation_support ON support_access_requests
    USING (tenant_id = current_setting('app.current_tenant_id')::UUID)
    WITH CHECK (tenant_id = current_setting('app.current_tenant_id')::UUID);
