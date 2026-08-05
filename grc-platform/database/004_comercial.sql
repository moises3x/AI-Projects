-- Migração 004: gestão comercial de licenças e clientes.
--
-- Suporta a operação de venda: histórico de subscrição por cliente (para
-- saber o que mudou e quando), faturação recorrente, e o funil de leads
-- alimentado pelo pedido de licença da página pública.

-- Pedido de licença vindo da aplicação (não cria conta — cria lead).
ALTER TABLE crm_contacts
    ADD COLUMN facilities_estimate INT,
    ADD COLUMN users_estimate INT,
    ADD COLUMN message TEXT,
    ADD COLUMN expected_value_usd NUMERIC(12,2) DEFAULT 0,
    ADD COLUMN next_action_date DATE,
    ADD COLUMN source VARCHAR(40) DEFAULT 'Pedido_Licenca';

-- Histórico de subscrição: cada alteração de escalão, prazo ou estado.
CREATE TABLE subscription_events (
    event_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    event_type VARCHAR(30) NOT NULL CHECK (event_type IN
        ('Provisionada','Renovada','Escalao_Alterado','Suspensa','Reativada','Terminada')),
    from_value TEXT,
    to_value TEXT,
    monthly_value_usd NUMERIC(12,2) DEFAULT 0,
    effective_date DATE NOT NULL DEFAULT CURRENT_DATE,
    staff_id UUID REFERENCES staff_users(staff_id),
    notes TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Faturação emitida (o resumo em views/billing.py é simulação; isto é o
-- registo real que sustenta a receita apresentada na consola).
CREATE TABLE invoices (
    invoice_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    invoice_number VARCHAR(40) NOT NULL UNIQUE,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    currency VARCHAR(10) NOT NULL CHECK (currency IN ('AOA','USD','EUR')),
    amount NUMERIC(15,2) NOT NULL,
    fx_rate_to_usd NUMERIC(12,4) DEFAULT 1,
    status VARCHAR(20) DEFAULT 'Emitida' CHECK (status IN
        ('Rascunho','Emitida','Paga','Vencida','Anulada')),
    issued_at DATE DEFAULT CURRENT_DATE,
    due_at DATE,
    paid_at DATE
);

-- Notas comerciais por cliente (histórico de relação, visível só à equipa).
CREATE TABLE tenant_notes (
    note_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    staff_id UUID REFERENCES staff_users(staff_id),
    body TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Preço acordado por cliente: o escalão dá o preço de tabela, mas a venda
-- a operadores é negociada caso a caso.
ALTER TABLE tenants
    ADD COLUMN monthly_value_usd NUMERIC(12,2) DEFAULT 0,
    ADD COLUMN account_manager UUID REFERENCES staff_users(staff_id);

CREATE INDEX idx_eventos_tenant ON subscription_events(tenant_id, effective_date DESC);
CREATE INDEX idx_faturas_tenant ON invoices(tenant_id, issued_at DESC);
CREATE INDEX idx_faturas_estado ON invoices(status) WHERE status IN ('Emitida','Vencida');
CREATE INDEX idx_notas_tenant ON tenant_notes(tenant_id, created_at DESC);

-- Estas tabelas são da operação do fornecedor: só o plano de controlo lhes
-- acede. As faturas são a excepção — o cliente vê as suas na aplicação.
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation_faturas ON invoices
    USING (tenant_id = current_setting('app.current_tenant_id')::UUID)
    WITH CHECK (tenant_id = current_setting('app.current_tenant_id')::UUID);
