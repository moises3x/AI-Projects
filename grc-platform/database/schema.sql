-- Enable Cryptographic Extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Domain 11: Enterprise Tenant Billing & Subscriptions
CREATE TABLE tenants (
    tenant_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    company_name VARCHAR(255) NOT NULL,
    angolan_tax_id_nif VARCHAR(50) UNIQUE NOT NULL,
    hq_address TEXT,
    licensing_tier VARCHAR(50) DEFAULT 'Standard' CHECK (licensing_tier IN ('Standard', 'Professional', 'Enterprise_Deepwater')),
    max_asset_allowance INT DEFAULT 250,
    subscription_status VARCHAR(50) DEFAULT 'Active' CHECK (subscription_status IN ('Active', 'Past_Due', 'Suspended')),
    currency_preference VARCHAR(10) DEFAULT 'AOA' CHECK (currency_preference IN ('AOA', 'USD', 'EUR')),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Domain 1: Multi-Tenant Corporate User Profiles
CREATE TABLE users (
    user_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    role VARCHAR(50) CHECK (role IN ('CISO', 'Asset_Manager', 'OT_Engineer', 'Compliance_Officer', 'CNC_Auditor')),
    failed_login_attempts INT DEFAULT 0,
    is_locked BOOLEAN DEFAULT FALSE,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Domain 2: Converged IT/OT Physical & Digital Asset Catalog
CREATE TABLE asset_inventory (
    asset_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    asset_tag VARCHAR(100) NOT NULL,
    asset_name VARCHAR(255) NOT NULL,
    purdue_level INT CHECK (purdue_level BETWEEN 0 AND 5),
    parent_asset_id UUID REFERENCES asset_inventory(asset_id) ON DELETE SET NULL, -- Purdue tree: L0/L1 must map to an L2 supervisory parent
    location_block VARCHAR(100) NOT NULL,            -- e.g., 'Bloco 15', 'Bloco 17', 'Terminal de Soyo'
    geospatial_latitude NUMERIC(10, 7) NOT NULL,     -- Onsite Coordinate Checks
    geospatial_longitude NUMERIC(10, 7) NOT NULL,    -- Onsite Coordinate Checks
    industrial_protocol VARCHAR(50) DEFAULT 'None',  -- e.g., 'Modbus', 'DNP3', 'OPC-UA', 'Profinet', 'None'
    protocol_threat_notes TEXT DEFAULT '',           -- Auto-appended by the Protocol Threat Profiler
    firmware_version VARCHAR(100) DEFAULT '1.0.0',
    safety_integrity_level_sil INT DEFAULT 0 CHECK (safety_integrity_level_sil BETWEEN 0 AND 4),
    criticality_score INT CHECK (criticality_score BETWEEN 1 AND 5),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT unique_tenant_asset_tag UNIQUE (tenant_id, asset_tag)
);

-- Domain 5: Engineering Management of Change (MOC) Workflow
CREATE TABLE moc_tickets (
    moc_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    ticket_reference VARCHAR(100) NOT NULL,
    title VARCHAR(255) NOT NULL,
    safety_impact_evaluated BOOLEAN DEFAULT FALSE,
    estimated_downtime_hours INT DEFAULT 0,
    planned_start TIMESTAMP WITH TIME ZONE,
    planned_end TIMESTAMP WITH TIME ZONE,
    status VARCHAR(50) DEFAULT 'Draft' CHECK (status IN ('Draft', 'Pending_OT_Signoff', 'Approved_For_Execution', 'Executed', 'Closed')),
    created_by UUID REFERENCES users(user_id),
    approved_by UUID REFERENCES users(user_id),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Domain 3: Dynamic Risk Register & Asset Mitigation Log
CREATE TABLE risk_register (
    risk_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    linked_asset_id UUID REFERENCES asset_inventory(asset_id) ON DELETE SET NULL,
    linked_moc_id UUID REFERENCES moc_tickets(moc_id) ON DELETE SET NULL,
    likelihood INT CHECK (likelihood BETWEEN 1 AND 5),
    impact_operational INT CHECK (impact_operational BETWEEN 1 AND 5),
    impact_safety INT CHECK (impact_safety BETWEEN 1 AND 5),
    impact_environmental INT CHECK (impact_environmental BETWEEN 1 AND 5),
    aoa_financial_exposure NUMERIC(15, 2) DEFAULT 0.00,
    status VARCHAR(50) DEFAULT 'Identified' CHECK (status IN ('Identified', 'Under_MOC_Review', 'Mitigated', 'Accepted_Board')),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Domain 9: Automated External Network Telemetry Logs
CREATE TABLE telemetry_alerts (
    alert_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    source_vendor VARCHAR(100) NOT NULL, -- e.g., 'Claroty', 'Nozomi', 'Dragos', 'Defender_IoT'
    external_asset_reference VARCHAR(255) NOT NULL,
    severity_level VARCHAR(50) CHECK (severity_level IN ('Low', 'Medium', 'High', 'Critical')),
    raw_payload_json TEXT NOT NULL,
    is_processed BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Domain 6: Third-Party & Supply Chain (TPRM) Portals
CREATE TABLE vendor_assessments (
    assessment_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    vendor_name VARCHAR(255) NOT NULL,
    angolan_nif VARCHAR(50) NOT NULL,
    remote_access_granted BOOLEAN DEFAULT FALSE,
    compliance_score NUMERIC(5,2) DEFAULT 0.00,
    angolanizacao_percentage NUMERIC(5,2) DEFAULT 0.00, -- Local Content Metric
    assessment_status VARCHAR(50) DEFAULT 'Pending' CHECK (assessment_status IN ('Pending', 'Submitted', 'Reviewed', 'Expired')),
    last_audit_date DATE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Domain 1 & 8: Write-Only Immutable System Ledger
CREATE TABLE immutable_audit_log (
    log_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL,
    user_id UUID NOT NULL,
    action_performed TEXT NOT NULL,
    ip_address VARCHAR(45) NOT NULL,
    cryptographic_hash VARCHAR(64) NOT NULL, -- SHA-256 validation code
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Domain 10: Daily compliance posture snapshots for drift detection
CREATE TABLE compliance_snapshots (
    snapshot_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    cspi_score NUMERIC(5,2) NOT NULL,
    snapshot_date DATE NOT NULL DEFAULT CURRENT_DATE,
    CONSTRAINT unique_tenant_snapshot_day UNIQUE (tenant_id, snapshot_date)
);

-- Performance Optimization Indexes
CREATE INDEX idx_users_tenant ON users(tenant_id);
CREATE INDEX idx_assets_tenant_purdue ON asset_inventory(tenant_id, purdue_level);
CREATE INDEX idx_risk_tenant_status ON risk_register(tenant_id, status);
CREATE INDEX idx_telemetry_unprocessed ON telemetry_alerts(tenant_id, is_processed) WHERE is_processed = FALSE;
CREATE INDEX idx_audit_lookup ON immutable_audit_log(tenant_id, timestamp DESC);

-- Automated Real-Time Risk Monetization Trigger Function
CREATE OR REPLACE FUNCTION calculate_financial_exposure()
RETURNS TRIGGER AS $$
DECLARE
    avg_impact NUMERIC(5,2);
    base_multiplier NUMERIC(15,2) := 850000.00; -- Baseline value in Kwanza
BEGIN
    -- Calculate average across impact variables
    avg_impact := (NEW.impact_operational + NEW.impact_safety + NEW.impact_environmental) / 3.0;

    -- Final Equation modeling real exposure metrics
    NEW.aoa_financial_exposure := NEW.likelihood * avg_impact * base_multiplier;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_risk_monetization_calc
    BEFORE INSERT OR UPDATE ON risk_register
    FOR EACH ROW
    EXECUTE FUNCTION calculate_financial_exposure();

-- Immutable ledger enforcement: block UPDATE/DELETE at the database level
CREATE OR REPLACE FUNCTION reject_audit_mutation()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'immutable_audit_log is append-only';
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_audit_log_immutability
    BEFORE UPDATE OR DELETE ON immutable_audit_log
    FOR EACH ROW
    EXECUTE FUNCTION reject_audit_mutation();
