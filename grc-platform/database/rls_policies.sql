-- Domain 1: PostgreSQL Row-Level Security tenant isolation.
-- The application sets `SET LOCAL app.current_tenant_id = '<uuid>'` at the start
-- of every transaction (see database/connection.py). These policies evaluate every
-- read and write against that parameter, so a frontend bug can never leak
-- another tenant's rows.

ALTER TABLE users              ENABLE ROW LEVEL SECURITY;
ALTER TABLE asset_inventory    ENABLE ROW LEVEL SECURITY;
ALTER TABLE moc_tickets        ENABLE ROW LEVEL SECURITY;
ALTER TABLE risk_register      ENABLE ROW LEVEL SECURITY;
ALTER TABLE telemetry_alerts   ENABLE ROW LEVEL SECURITY;
ALTER TABLE vendor_assessments ENABLE ROW LEVEL SECURITY;
ALTER TABLE immutable_audit_log ENABLE ROW LEVEL SECURITY;
ALTER TABLE compliance_snapshots ENABLE ROW LEVEL SECURITY;

-- Also constrain the table owner's own role if the app connects as owner.
ALTER TABLE users              FORCE ROW LEVEL SECURITY;
ALTER TABLE asset_inventory    FORCE ROW LEVEL SECURITY;
ALTER TABLE moc_tickets        FORCE ROW LEVEL SECURITY;
ALTER TABLE risk_register      FORCE ROW LEVEL SECURITY;
ALTER TABLE telemetry_alerts   FORCE ROW LEVEL SECURITY;
ALTER TABLE vendor_assessments FORCE ROW LEVEL SECURITY;
ALTER TABLE immutable_audit_log FORCE ROW LEVEL SECURITY;
ALTER TABLE compliance_snapshots FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_users ON users
    USING (tenant_id = current_setting('app.current_tenant_id')::UUID)
    WITH CHECK (tenant_id = current_setting('app.current_tenant_id')::UUID);

CREATE POLICY tenant_isolation_assets ON asset_inventory
    USING (tenant_id = current_setting('app.current_tenant_id')::UUID)
    WITH CHECK (tenant_id = current_setting('app.current_tenant_id')::UUID);

CREATE POLICY tenant_isolation_moc ON moc_tickets
    USING (tenant_id = current_setting('app.current_tenant_id')::UUID)
    WITH CHECK (tenant_id = current_setting('app.current_tenant_id')::UUID);

CREATE POLICY tenant_isolation_risks ON risk_register
    USING (tenant_id = current_setting('app.current_tenant_id')::UUID)
    WITH CHECK (tenant_id = current_setting('app.current_tenant_id')::UUID);

CREATE POLICY tenant_isolation_telemetry ON telemetry_alerts
    USING (tenant_id = current_setting('app.current_tenant_id')::UUID)
    WITH CHECK (tenant_id = current_setting('app.current_tenant_id')::UUID);

CREATE POLICY tenant_isolation_vendors ON vendor_assessments
    USING (tenant_id = current_setting('app.current_tenant_id')::UUID)
    WITH CHECK (tenant_id = current_setting('app.current_tenant_id')::UUID);

-- Ledger: tenants may read their own entries and append new ones; the
-- immutability trigger in schema.sql blocks UPDATE/DELETE entirely.
CREATE POLICY tenant_isolation_audit ON immutable_audit_log
    USING (tenant_id = current_setting('app.current_tenant_id')::UUID)
    WITH CHECK (tenant_id = current_setting('app.current_tenant_id')::UUID);

CREATE POLICY tenant_isolation_snapshots ON compliance_snapshots
    USING (tenant_id = current_setting('app.current_tenant_id')::UUID)
    WITH CHECK (tenant_id = current_setting('app.current_tenant_id')::UUID);
