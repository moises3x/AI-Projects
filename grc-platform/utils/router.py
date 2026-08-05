"""Session state tracking and routing state machine (spec section 1.1).

Streamlit re-executes the script top-to-bottom on every interaction, so the
router intercepts each run: unauthenticated sessions are forced back to
LOGIN, and CNC auditors are barred from mutating views regardless of which
widget or query trick tried to reach them.
"""

import streamlit as st

from utils import tema

RESTRICTED_AUDITOR_PAGES = ["ASSET_EDIT", "RISK_DELETE", "BILLING"]

# Pages each role may navigate to from the sidebar.
ROLE_NAVIGATION = {
    "Org_Admin": [
        "HOME", "DASHBOARD", "USER_MANAGEMENT", "ASSET_CATALOG", "RISK_REGISTER",
        "MOC_WORKFLOW", "COMPLIANCE_ENGINE", "POLICIES", "WHISTLEBLOWING",
        "AI_ASSISTANT", "VENDOR_PORTAL", "INCIDENT_CENTER", "TELEMETRY_HUB",
        "BILLING",
    ],
    # Separação de funções: quem trata ética vê o canal e as políticas,
    # e nada da infraestrutura industrial.
    "Ethics_Officer": [
        "HOME", "WHISTLEBLOWING", "POLICIES",
    ],
    "CISO": [
        "HOME", "DASHBOARD", "ASSET_CATALOG", "RISK_REGISTER", "MOC_WORKFLOW",
        "COMPLIANCE_ENGINE", "POLICIES", "AI_ASSISTANT", "VENDOR_PORTAL",
        "INCIDENT_CENTER", "TELEMETRY_HUB", "BILLING",
    ],
    "Asset_Manager": [
        "HOME", "DASHBOARD", "ASSET_CATALOG", "RISK_REGISTER", "MOC_WORKFLOW",
        "VENDOR_PORTAL", "TELEMETRY_HUB",
    ],
    "OT_Engineer": [
        "HOME", "DASHBOARD", "ASSET_CATALOG", "RISK_REGISTER", "MOC_WORKFLOW",
        "INCIDENT_CENTER", "TELEMETRY_HUB",
    ],
    "Compliance_Officer": [
        "HOME", "DASHBOARD", "RISK_REGISTER", "COMPLIANCE_ENGINE", "POLICIES",
        "WHISTLEBLOWING", "AI_ASSISTANT", "VENDOR_PORTAL", "INCIDENT_CENTER",
    ],
    "CNC_Auditor": [
        "AUDITOR_DASHBOARD", "COMPLIANCE_ENGINE",
    ],
}

PAGE_LABELS_PT = {
    "HOME": "Início",
    "DASHBOARD": "Painel Executivo",
    "USER_MANAGEMENT": "Gestão de Utilizadores",
    "ASSET_CATALOG": "Catálogo de Ativos IT/OT",
    "RISK_REGISTER": "Registo de Riscos",
    "MOC_WORKFLOW": "Gestão de Mudanças (MOC)",
    "COMPLIANCE_ENGINE": "Motor de Conformidade",
    "POLICIES": "Políticas",
    "WHISTLEBLOWING": "Canal de Denúncias",
    "AI_ASSISTANT": "Assistente de IA",
    "VENDOR_PORTAL": "Portal de Fornecedores (TPRM)",
    "INCIDENT_CENTER": "Centro de Incidentes",
    "TELEMETRY_HUB": "Telemetria IT/OT",
    "BILLING": "Faturação e Licenciamento",
    "AUDITOR_DASHBOARD": "Painel do Auditor CNC",
}


def initialize_session_state():
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False
    if "user_role" not in st.session_state:
        st.session_state.user_role = None
    if "tenant_id" not in st.session_state:
        st.session_state.tenant_id = None
    if "user_id" not in st.session_state:
        st.session_state.user_id = None
    if "current_page" not in st.session_state:
        st.session_state.current_page = "LOGIN"
    if "pending_four_eyes_id" not in st.session_state:
        st.session_state.pending_four_eyes_id = None


def enforce_routing_guard():
    initialize_session_state()

    # Absolute Access Enforcement
    if not st.session_state.authenticated and st.session_state.current_page != "LOGIN":
        st.session_state.current_page = "LOGIN"
        st.rerun()

    # Auditor View Restriction Guard
    if (
        st.session_state.user_role == "CNC_Auditor"
        and st.session_state.current_page in RESTRICTED_AUDITOR_PAGES
    ):
        st.session_state.current_page = "AUDITOR_DASHBOARD"
        st.error("Acesso Negado: Privilégios insuficientes para esta operação.")
        st.rerun()

    # Any authenticated role may only sit on a page its role allows.
    if st.session_state.authenticated:
        allowed = ROLE_NAVIGATION.get(st.session_state.user_role, [])
        if st.session_state.current_page == "LOGIN":
            st.session_state.current_page = allowed[0] if allowed else "LOGIN"
        elif st.session_state.current_page not in allowed:
            st.session_state.current_page = allowed[0] if allowed else "LOGIN"
            st.error("Acesso Negado: Privilégios insuficientes para esta operação.")
            st.rerun()


def navigate_to(page: str):
    st.session_state.current_page = page
    st.rerun()


def render_sidebar():
    """Role-aware navigation. Only rendered for authenticated sessions."""
    with st.sidebar:
        st.markdown("### GRC Angola — Infraestruturas Críticas")
        st.caption(f"Perfil: **{st.session_state.user_role}**")
        if st.session_state.get("emergency_session"):
            st.error("Sessão de EMERGÊNCIA — utilização alertada e registada.")
        for page in ROLE_NAVIGATION.get(st.session_state.user_role, []):
            if st.button(PAGE_LABELS_PT[page], key=f"nav_{page}", use_container_width=True):
                navigate_to(page)
        st.divider()
        if st.button("Terminar Sessão", key="nav_logout", use_container_width=True):
            for key in list(st.session_state.keys()):
                del st.session_state[key]
            st.rerun()


def render_current_page():
    """Dispatch to the active view. Imports are local so a failure in one
    view module cannot take down the login path."""
    page = st.session_state.current_page

    if page == "LOGIN":
        from views import login
        login.render()
        return

    tema.aplicar()
    render_sidebar()

    from views import (
        ai_assistant,
        home,
        asset_management,
        auditor_dashboard,
        billing,
        compliance_engine,
        dashboard,
        incident_center,
        moc_workflow,
        policies,
        risk_register,
        telemetry_hub,
        user_management,
        vendor_portal,
        whistleblowing,
    )

    dispatch = {
        "HOME": home.render,
        "DASHBOARD": dashboard.render,
        "USER_MANAGEMENT": user_management.render,
        "ASSET_CATALOG": asset_management.render,
        "RISK_REGISTER": risk_register.render,
        "MOC_WORKFLOW": moc_workflow.render,
        "COMPLIANCE_ENGINE": compliance_engine.render,
        "POLICIES": policies.render,
        "WHISTLEBLOWING": whistleblowing.render,
        "AI_ASSISTANT": ai_assistant.render,
        "VENDOR_PORTAL": vendor_portal.render,
        "INCIDENT_CENTER": incident_center.render,
        "TELEMETRY_HUB": telemetry_hub.render,
        "BILLING": billing.render,
        "AUDITOR_DASHBOARD": auditor_dashboard.render,
    }
    dispatch.get(page, home.render)()
