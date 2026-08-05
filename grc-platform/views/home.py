"""Início — a homepage do sistema.

Mostra o sistema inteiro numa página: o que está atribuído ao utilizador,
o que exige decisão hoje, e todos os módulos com números reais e acesso
directo. O que cada perfil vê é o que esse perfil pode fazer — a grelha é
construída a partir da navegação do próprio papel, e não de uma lista fixa.
"""

from datetime import date, datetime, timedelta, timezone

import streamlit as st

from database.connection import tenant_transaction
from utils import tema
from utils.router import PAGE_LABELS_PT, ROLE_NAVIGATION, navigate_to
from utils.scoring import calculate_cspi_score

DESCRICAO_MODULOS = {
    "DASHBOARD": "Postura, exposição e evolução",
    "USER_MANAGEMENT": "Equipa, convites, suporte e contas de emergência",
    "ASSET_CATALOG": "Inventário IT/OT com hierarquia Purdue",
    "RISK_REGISTER": "Riscos, impacto tri-dimensional e exposição em Kwanza",
    "MOC_WORKFLOW": "Gestão de mudanças com aprovação de segurança",
    "COMPLIANCE_ENGINE": "Decreto 263/25, Lei 7/17, Lei 22/11, IEC 62443",
    "POLICIES": "Corpo normativo, atestações e excepções",
    "WHISTLEBLOWING": "Canal anónimo e tratamento de casos",
    "AI_ASSISTANT": "Políticas bilingues, SBOM e análise de evidências",
    "VENDOR_PORTAL": "Fornecedores, diligência e conteúdo local",
    "INCIDENT_CENTER": "Simulação e notificação ao CNC",
    "TELEMETRY_HUB": "Alertas de Claroty, Nozomi, Dragos",
    "BILLING": "Licença, consumo e faturas",
    "AUDITOR_DASHBOARD": "Conjuntos de dados aprovados para inspeção",
}


def render():
    tenant_id = st.session_state.tenant_id
    dados = _recolher(tenant_id)

    tema.cabecalho(
        f"Bom dia, {dados['nome'].split()[0]}." if datetime.now().hour < 13
        else f"Olá, {dados['nome'].split()[0]}.",
        chapa=f"{dados['empresa']} · {dados['escalao']}",
        descricao="O estado do sistema e o que precisa da sua decisão hoje.",
    )

    _indicadores(dados)
    st.write("")
    _por_decidir(dados)
    st.write("")
    _modulos(dados)


def _recolher(tenant_id) -> dict:
    """Uma única transação para toda a página — evita abrir e fechar
    ligação por cada bloco."""
    agora = datetime.now(timezone.utc)
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            SELECT t.company_name, t.licensing_tier, t.max_asset_allowance,
                   t.max_user_allowance, t.license_valid_until, t.subscription_status,
                   t.whistleblower_channel_slug, u.full_name
            FROM tenants t JOIN users u ON u.tenant_id = t.tenant_id
            WHERE t.tenant_id = %s AND u.user_id = %s
            """,
            (tenant_id, st.session_state.user_id),
        )
        base = cur.fetchone()

        cur.execute(
            """
            SELECT
              (SELECT COUNT(*) FROM asset_inventory WHERE tenant_id = %(t)s) AS ativos,
              (SELECT COUNT(*) FROM users WHERE tenant_id = %(t)s AND is_active
                 AND NOT is_emergency_account) AS utilizadores,
              (SELECT COUNT(*) FROM risk_register WHERE tenant_id = %(t)s) AS riscos,
              (SELECT COUNT(*) FROM risk_register WHERE tenant_id = %(t)s
                 AND status IN ('Mitigated','Accepted_Board')) AS riscos_tratados,
              (SELECT COUNT(*) FROM risk_register WHERE tenant_id = %(t)s
                 AND status NOT IN ('Mitigated','Accepted_Board')
                 AND likelihood * GREATEST(impact_operational,impact_safety,
                     impact_environmental) >= 20) AS riscos_criticos,
              (SELECT COUNT(*) FROM risk_register WHERE tenant_id = %(t)s
                 AND status = 'Under_MOC_Review') AS quatro_olhos,
              (SELECT COALESCE(SUM(aoa_financial_exposure),0) FROM risk_register
                 WHERE tenant_id = %(t)s AND status NOT IN ('Mitigated','Accepted_Board'))
                 AS exposicao,
              (SELECT COUNT(*) FROM telemetry_alerts WHERE tenant_id = %(t)s
                 AND NOT is_processed) AS alertas,
              (SELECT COUNT(*) FROM moc_tickets WHERE tenant_id = %(t)s
                 AND status IN ('Draft','Pending_OT_Signoff')) AS moc_abertos,
              (SELECT COUNT(*) FROM vendor_assessments WHERE tenant_id = %(t)s
                 AND assessment_status IN ('Pending','Expired')) AS fornecedores_pendentes,
              (SELECT COUNT(*) FROM whistleblower_reports WHERE tenant_id = %(t)s
                 AND status NOT IN ('Concluida','Arquivada')) AS denuncias_abertas,
              (SELECT COUNT(*) FROM whistleblower_reports WHERE tenant_id = %(t)s
                 AND acknowledged_at IS NULL
                 AND status NOT IN ('Concluida','Arquivada')) AS denuncias_sem_aviso,
              (SELECT COUNT(*) FROM policies WHERE tenant_id = %(t)s
                 AND status = 'Publicada') AS politicas,
              (SELECT COUNT(*) FROM policies WHERE tenant_id = %(t)s
                 AND status = 'Em_Aprovacao') AS politicas_por_aprovar,
              (SELECT COUNT(*) FROM policy_exceptions WHERE tenant_id = %(t)s
                 AND status = 'Aprovada' AND expires_at < CURRENT_DATE) AS excecoes_expiradas
            """,
            {"t": tenant_id},
        )
        n = cur.fetchone()

        # Políticas publicadas que este utilizador ainda não atestou.
        cur.execute(
            """
            SELECT p.policy_id, p.title, p.version FROM policies p
            WHERE p.tenant_id = %s AND p.status = 'Publicada'
              AND NOT EXISTS (SELECT 1 FROM policy_attestations a
                              WHERE a.policy_id = p.policy_id AND a.user_id = %s
                                AND a.policy_version = p.version)
            """,
            (tenant_id, st.session_state.user_id),
        )
        por_atestar = cur.fetchall()

    dados = dict(n)
    dados.update({
        "empresa": base["company_name"], "nome": base["full_name"],
        "escalao": base["licensing_tier"], "estado_subscricao": base["subscription_status"],
        "licenca_ate": base["license_valid_until"],
        "limite_ativos": base["max_asset_allowance"],
        "limite_utilizadores": base["max_user_allowance"],
        "canal_configurado": bool(base["whistleblower_channel_slug"]),
        "por_atestar": por_atestar,
        "agora": agora,
    })
    dados["cspi"] = calculate_cspi_score(dados["riscos"], dados["riscos_tratados"],
                                          dados["riscos_criticos"])
    return dados


def _indicadores(d):
    cspi = d["cspi"]
    tom_cspi = "ok" if cspi >= 75 else "aviso" if cspi >= 50 else "mau"
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        tema.mosaico("Postura (CSPI)", f"{cspi:.1f}",
                     f"{d['riscos_tratados']} de {d['riscos']} riscos tratados", tom_cspi)
    with col2:
        tema.mosaico("Exposição aberta", f"{float(d['exposicao'])/1e6:,.1f} M Kz",
                     f"{d['riscos_criticos']} risco(s) crítico(s)",
                     "mau" if d["riscos_criticos"] else "ok")
    with col3:
        tema.mosaico("Ativos IT/OT", d["ativos"],
                     f"de {d['limite_ativos']} da licença", "neutro")
    with col4:
        dias = (d["licenca_ate"] - date.today()).days if d["licenca_ate"] else None
        tema.mosaico("Licença", f"{dias} dias" if dias is not None else "—",
                     d["estado_subscricao"],
                     "mau" if dias is not None and dias < 30
                     else "aviso" if dias is not None and dias < 90 else "ok")


def _por_decidir(d):
    """Só o que exige acção. Uma lista que nunca fica vazia deixa de ser
    lida — por isso o estado limpo é dito explicitamente."""
    st.markdown("#### O que precisa de decisão")
    papel = st.session_state.user_role
    itens = []

    if d["denuncias_sem_aviso"]:
        itens.append(("mau", f"<b>{d['denuncias_sem_aviso']}</b> denúncia(s) sem aviso de "
                             "receção — o prazo conta desde a submissão.", "WHISTLEBLOWING"))
    if d["quatro_olhos"] and papel in ("CISO", "Org_Admin"):
        itens.append(("aviso", f"<b>{d['quatro_olhos']}</b> mitigação(ões) em SCADA à espera "
                               "de contra-assinatura do CISO.", "RISK_REGISTER"))
    if d["riscos_criticos"]:
        itens.append(("mau", f"<b>{d['riscos_criticos']}</b> risco(s) crítico(s) por mitigar.",
                      "RISK_REGISTER"))
    if d["alertas"]:
        itens.append(("aviso", f"<b>{d['alertas']}</b> alerta(s) de telemetria por processar.",
                      "TELEMETRY_HUB"))
    if d["politicas_por_aprovar"]:
        itens.append(("info", f"<b>{d['politicas_por_aprovar']}</b> política(s) à espera de "
                              "aprovação.", "POLICIES"))
    if d["excecoes_expiradas"]:
        itens.append(("mau", f"<b>{d['excecoes_expiradas']}</b> excepção(ões) de política já "
                             "fora de prazo.", "POLICIES"))
    if d["por_atestar"]:
        itens.append(("info", f"Tem <b>{len(d['por_atestar'])}</b> política(s) por atestar.",
                      "POLICIES"))
    if d["moc_abertos"]:
        itens.append(("info", f"<b>{d['moc_abertos']}</b> ticket(s) MOC por encaminhar.",
                      "MOC_WORKFLOW"))
    if d["fornecedores_pendentes"]:
        itens.append(("info", f"<b>{d['fornecedores_pendentes']}</b> avaliação(ões) de "
                              "fornecedor pendentes ou expiradas.", "VENDOR_PORTAL"))
    if not d["canal_configurado"] and papel in ("Org_Admin", "Ethics_Officer"):
        itens.append(("aviso", "O canal de denúncias ainda não tem endereço público — "
                               "ninguém consegue denunciar.", "WHISTLEBLOWING"))

    permitidas = ROLE_NAVIGATION.get(papel, [])
    itens = [i for i in itens if i[2] in permitidas]

    if not itens:
        tema.tarefa("Nada pendente para o seu perfil. O sistema está em dia.", "info")
        return

    for tom, texto, destino in itens[:8]:
        col1, col2 = st.columns([6, 1])
        with col1:
            tema.tarefa(texto, tom)
        if col2.button("Abrir", key=f"ir_{destino}_{texto[:12]}", use_container_width=True):
            navigate_to(destino)


def _modulos(d):
    st.markdown("#### O sistema")
    st.caption("Apenas os módulos a que o seu perfil tem acesso.")

    estados = {
        "DASHBOARD": f"CSPI {d['cspi']:.1f}",
        "USER_MANAGEMENT": f"{d['utilizadores']} de {d['limite_utilizadores']} utilizadores",
        "ASSET_CATALOG": f"{d['ativos']} ativos",
        "RISK_REGISTER": f"{d['riscos']} riscos · {d['riscos_criticos']} críticos",
        "MOC_WORKFLOW": f"{d['moc_abertos']} tickets abertos",
        "COMPLIANCE_ENGINE": "Decreto 263/25 · Lei 7/17 · Lei 22/11",
        "POLICIES": f"{d['politicas']} publicadas · {d['politicas_por_aprovar']} por aprovar",
        "WHISTLEBLOWING": f"{d['denuncias_abertas']} caso(s) aberto(s)",
        "AI_ASSISTANT": "Proxy de saída ativo",
        "VENDOR_PORTAL": f"{d['fornecedores_pendentes']} avaliação(ões) pendentes",
        "INCIDENT_CENTER": "Simulação e formulário CNC",
        "TELEMETRY_HUB": f"{d['alertas']} alerta(s) por processar",
        "BILLING": f"Escalão {d['escalao']}",
        "AUDITOR_DASHBOARD": "Conjuntos aprovados",
    }

    paginas = [p for p in ROLE_NAVIGATION.get(st.session_state.user_role, []) if p != "HOME"]
    for inicio in range(0, len(paginas), 3):
        linha = paginas[inicio:inicio + 3]
        colunas = st.columns(3)
        for coluna, pagina in zip(colunas, linha):
            with coluna:
                tema.cartao(PAGE_LABELS_PT[pagina],
                            DESCRICAO_MODULOS.get(pagina, ""),
                            estados.get(pagina, ""))
                if st.button(f"Abrir {PAGE_LABELS_PT[pagina]}", key=f"card_{pagina}",
                             use_container_width=True):
                    navigate_to(pagina)
        st.write("")
