-- Migração 003: Canal de Denúncias e Gestão de Políticas.
--
-- Duas decisões que condicionam o resto:
--
--   * Quem denuncia NUNCA tem conta. O canal é uma superfície pública
--     própria (denuncias.makelaelite.com/?org=<slug>) e o seguimento faz-se
--     por um código secreto de que só se guarda o resumo — nem o operador
--     consegue reconstruir o código a partir da base de dados.
--   * A identidade do denunciante, quando existe, é cifrada com a chave do
--     próprio cliente (Fernet, cofre do cliente). Sem chave configurada, o
--     canal só aceita denúncias anónimas — recusar identidade é preferível
--     a guardá-la em claro.
--
-- Quem abre um caso fica registado no diário imutável (WHISTLEBLOWER_*),
-- pelo mesmo princípio que já aplicamos ao acesso de suporte.

-- Perfil dedicado ao tratamento de denúncias (separação de funções: quem
-- trata ética não é necessariamente quem gere segurança).
ALTER TABLE users DROP CONSTRAINT users_role_check;
ALTER TABLE users ADD CONSTRAINT users_role_check CHECK (role IN
    ('Org_Admin', 'CISO', 'Asset_Manager', 'OT_Engineer', 'Compliance_Officer',
     'CNC_Auditor', 'Ethics_Officer'));

ALTER TABLE user_invites DROP CONSTRAINT user_invites_role_check;
ALTER TABLE user_invites ADD CONSTRAINT user_invites_role_check CHECK (role IN
    ('Org_Admin', 'CISO', 'Asset_Manager', 'OT_Engineer', 'Compliance_Officer',
     'CNC_Auditor', 'Ethics_Officer'));

-- Endereço público do canal + prazos contratados.
-- Os valores por omissão seguem a referência da Diretiva (UE) 2019/1937
-- (aviso de receção em 7 dias, retorno em 3 meses); são configuráveis
-- porque o prazo aplicável depende do enquadramento de cada cliente.
ALTER TABLE tenants
    ADD COLUMN whistleblower_channel_slug VARCHAR(60) UNIQUE,
    ADD COLUMN whistleblower_ack_days INT DEFAULT 7,
    ADD COLUMN whistleblower_feedback_days INT DEFAULT 90;

CREATE TABLE whistleblower_reports (
    report_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    case_reference VARCHAR(30) NOT NULL,
    category VARCHAR(60) NOT NULL,
    description TEXT NOT NULL,
    facility VARCHAR(120),
    is_anonymous BOOLEAN DEFAULT TRUE,
    reporter_identity_encrypted TEXT,   -- Fernet; NULL quando anónima
    access_code_hash VARCHAR(64) NOT NULL UNIQUE,
    severity VARCHAR(20) DEFAULT 'Media' CHECK (severity IN ('Baixa','Media','Alta','Critica')),
    status VARCHAR(30) DEFAULT 'Recebida' CHECK (status IN
        ('Recebida','Em_Triagem','Em_Investigacao','Concluida','Arquivada')),
    outcome TEXT,
    received_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    acknowledged_at TIMESTAMP WITH TIME ZONE,
    closed_at TIMESTAMP WITH TIME ZONE,
    CONSTRAINT unique_tenant_case_reference UNIQUE (tenant_id, case_reference)
);

-- Diálogo bidirecional com o denunciante, que continua anónimo: ele
-- responde com o código, sem nunca criar conta.
CREATE TABLE whistleblower_messages (
    message_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    report_id UUID REFERENCES whistleblower_reports(report_id) ON DELETE CASCADE,
    author VARCHAR(20) NOT NULL CHECK (author IN ('Denunciante','Responsavel')),
    author_user_id UUID REFERENCES users(user_id),
    body TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE policies (
    policy_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL,
    body TEXT NOT NULL,
    version VARCHAR(20) DEFAULT '1.0',
    framework_reference VARCHAR(120),   -- controlo de data/frameworks.json
    status VARCHAR(20) DEFAULT 'Rascunho' CHECK (status IN
        ('Rascunho','Em_Aprovacao','Publicada','Revogada')),
    owner_user_id UUID REFERENCES users(user_id),
    approved_by UUID REFERENCES users(user_id),
    published_at TIMESTAMP WITH TIME ZONE,
    review_due DATE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Atestação: cada colaborador declara ter lido a versão publicada.
CREATE TABLE policy_attestations (
    attestation_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    policy_id UUID REFERENCES policies(policy_id) ON DELETE CASCADE,
    user_id UUID REFERENCES users(user_id) ON DELETE CASCADE,
    policy_version VARCHAR(20) NOT NULL,
    attested_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT unique_attestation UNIQUE (policy_id, user_id, policy_version)
);

-- Excepções com prazo: uma excepção sem data de fim é uma política
-- revogada com outro nome.
CREATE TABLE policy_exceptions (
    exception_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    policy_id UUID REFERENCES policies(policy_id) ON DELETE CASCADE,
    justification TEXT NOT NULL,
    requested_by UUID REFERENCES users(user_id),
    approved_by UUID REFERENCES users(user_id),
    expires_at DATE NOT NULL,
    status VARCHAR(20) DEFAULT 'Pendente' CHECK (status IN
        ('Pendente','Aprovada','Recusada','Expirada')),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_denuncias_tenant_estado ON whistleblower_reports(tenant_id, status);
CREATE INDEX idx_mensagens_denuncia ON whistleblower_messages(report_id, created_at);
CREATE INDEX idx_politicas_tenant_estado ON policies(tenant_id, status);
CREATE INDEX idx_atestacoes_politica ON policy_attestations(policy_id);
CREATE INDEX idx_excepcoes_prazo ON policy_exceptions(tenant_id, expires_at)
    WHERE status = 'Aprovada';

ALTER TABLE whistleblower_reports  ENABLE ROW LEVEL SECURITY;
ALTER TABLE whistleblower_messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE policies               ENABLE ROW LEVEL SECURITY;
ALTER TABLE policy_attestations    ENABLE ROW LEVEL SECURITY;
ALTER TABLE policy_exceptions      ENABLE ROW LEVEL SECURITY;

ALTER TABLE whistleblower_reports  FORCE ROW LEVEL SECURITY;
ALTER TABLE whistleblower_messages FORCE ROW LEVEL SECURITY;
ALTER TABLE policies               FORCE ROW LEVEL SECURITY;
ALTER TABLE policy_attestations    FORCE ROW LEVEL SECURITY;
ALTER TABLE policy_exceptions      FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_denuncias ON whistleblower_reports
    USING (tenant_id = current_setting('app.current_tenant_id')::UUID)
    WITH CHECK (tenant_id = current_setting('app.current_tenant_id')::UUID);
CREATE POLICY tenant_isolation_mensagens ON whistleblower_messages
    USING (tenant_id = current_setting('app.current_tenant_id')::UUID)
    WITH CHECK (tenant_id = current_setting('app.current_tenant_id')::UUID);
CREATE POLICY tenant_isolation_politicas ON policies
    USING (tenant_id = current_setting('app.current_tenant_id')::UUID)
    WITH CHECK (tenant_id = current_setting('app.current_tenant_id')::UUID);
CREATE POLICY tenant_isolation_atestacoes ON policy_attestations
    USING (tenant_id = current_setting('app.current_tenant_id')::UUID)
    WITH CHECK (tenant_id = current_setting('app.current_tenant_id')::UUID);
CREATE POLICY tenant_isolation_excepcoes ON policy_exceptions
    USING (tenant_id = current_setting('app.current_tenant_id')::UUID)
    WITH CHECK (tenant_id = current_setting('app.current_tenant_id')::UUID);
