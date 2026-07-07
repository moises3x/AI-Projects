"""Login view — the only page reachable without authentication."""

import streamlit as st

from utils import auth


def render():
    st.title("🛡️ GRC Angola")
    st.subheader("Plataforma de Governança, Risco e Conformidade")
    st.caption("Infraestruturas Críticas · Petróleo e Gás Upstream/Midstream")

    with st.form("login_form"):
        email = st.text_input("Correio eletrónico corporativo")
        password = st.text_input("Palavra-passe", type="password")
        submitted = st.form_submit_button("Iniciar Sessão", use_container_width=True)

    if not submitted:
        return

    if not email or not password:
        st.warning("Introduza o correio eletrónico e a palavra-passe.")
        return

    try:
        result = auth.authenticate(email, password)
    except Exception:
        st.error("Serviço de autenticação indisponível. Tente novamente.")
        return

    if not result["ok"]:
        st.error(result["reason"])
        return

    user = result["user"]
    st.session_state.authenticated = True
    st.session_state.user_id = user["user_id"]
    st.session_state.user_role = user["role"]
    st.session_state.tenant_id = user["tenant_id"]
    st.session_state.current_page = (
        "AUDITOR_DASHBOARD" if user["role"] == "CNC_Auditor" else "DASHBOARD"
    )
    st.rerun()
