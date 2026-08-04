"""Login and invite activation — the only pages reachable without a session.

There is deliberately no self-registration: accounts exist only after a
signed contract (control-plane provisioning) or via a single-use 72-hour
invite issued by the client's own administrator. The first session cannot
proceed past MFA setup.
"""

import streamlit as st

from services import mfa
from utils import auth


def render():
    st.title("🛡️ GRC Angola")
    st.subheader("Plataforma de Governança, Risco e Conformidade")
    st.caption("Infraestruturas Críticas · Petróleo e Gás Upstream/Midstream")

    tab_login, tab_invite = st.tabs(["Iniciar Sessão", "Ativar Convite"])
    with tab_login:
        _render_login()
    with tab_invite:
        _render_invite_activation()

    st.divider()
    st.caption(
        "O acesso a esta plataforma é aprovisionado exclusivamente por contrato. "
        "Não existe registo automático de contas. Contas de fornecedores usam o "
        "portal de terceiros através de ligação temporária."
    )


def _complete_session(user: dict):
    auth.finalize_login(user)
    st.session_state.authenticated = True
    st.session_state.user_id = user["user_id"]
    st.session_state.user_role = user["role"]
    st.session_state.tenant_id = user["tenant_id"]
    st.session_state.pending_login_user = None
    st.session_state.current_page = (
        "AUDITOR_DASHBOARD" if user["role"] == "CNC_Auditor" else "DASHBOARD"
    )
    if user["is_emergency_account"]:
        st.session_state.emergency_session = True
    st.rerun()


def _render_login():
    pending = st.session_state.get("pending_login_user")

    if pending is None:
        with st.form("login_form"):
            email = st.text_input("Correio eletrónico corporativo")
            password = st.text_input("Palavra-passe", type="password")
            submitted = st.form_submit_button("Continuar", use_container_width=True)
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
        # Break-glass accounts skip TOTP by design (they must work while the
        # IdP/phone fleet is down); their use is alerted immediately.
        if user["is_emergency_account"]:
            st.warning(
                "Conta de emergência: esta utilização fica registada e o "
                "administrador e o plano de controlo são alertados de imediato."
            )
            _complete_session(user)
            return
        st.session_state.pending_login_user = user
        st.rerun()

    elif not pending["mfa_enabled"]:
        _render_forced_mfa_setup(pending)
    else:
        st.info(f"Sessão pendente para **{pending['email']}** — segundo fator obrigatório.")
        with st.form("totp_form"):
            code = st.text_input("Código do autenticador (TOTP)")
            col1, col2 = st.columns(2)
            confirmed = col1.form_submit_button("Entrar", use_container_width=True)
            cancelled = col2.form_submit_button("Cancelar", use_container_width=True)
        if cancelled:
            st.session_state.pending_login_user = None
            st.rerun()
        if confirmed:
            if mfa.verify_code(pending["mfa_secret"], code):
                _complete_session(pending)
            else:
                st.error("Código incorreto. Tente novamente.")


def _render_forced_mfa_setup(pending: dict):
    """First session of a pre-MFA account: nothing else is possible until
    the second factor is configured and verified."""
    st.warning("Primeira sessão: configure a autenticação multifator antes de continuar.")
    if "mfa_setup_secret" not in st.session_state or st.session_state.mfa_setup_secret is None:
        st.session_state.mfa_setup_secret = mfa.generate_secret()
    secret = st.session_state.mfa_setup_secret

    st.markdown("Registe este segredo na sua aplicação autenticadora:")
    st.code(secret)
    st.caption(mfa.provisioning_uri(secret, pending["email"]))

    with st.form("mfa_setup_form"):
        code = st.text_input("Código gerado pela aplicação")
        submitted = st.form_submit_button("Ativar MFA e Entrar", use_container_width=True)
    if submitted:
        if mfa.verify_code(secret, code):
            auth.enable_mfa(pending["user_id"], secret)
            pending["mfa_enabled"] = True
            pending["mfa_secret"] = secret
            st.session_state.mfa_setup_secret = None
            _complete_session(pending)
        else:
            st.error("Código incorreto — confirme o relógio do dispositivo e tente novamente.")


def _render_invite_activation():
    st.caption(
        "Recebeu um convite do administrador da sua organização? O código é de "
        "uso único e expira 72 horas após a emissão."
    )
    pending = st.session_state.get("pending_activation")

    if pending is None:
        with st.form("invite_form"):
            token = st.text_input("Código de convite")
            full_name = st.text_input("Nome completo")
            password = st.text_input("Definir palavra-passe", type="password")
            password_confirm = st.text_input("Confirmar palavra-passe", type="password")
            submitted = st.form_submit_button("Validar Convite", use_container_width=True)
        if not submitted:
            return
        if not token.strip() or not full_name.strip():
            st.warning("Preencha o código de convite e o nome completo.")
            return
        if len(password) < 12:
            st.error("A palavra-passe deve ter pelo menos 12 caracteres.")
            return
        if password != password_confirm:
            st.error("As palavras-passe não coincidem.")
            return
        invite = auth.resolve_invite(token.strip())
        if invite is None:
            st.error("Convite inválido, expirado ou já utilizado.")
            return
        st.session_state.pending_activation = {
            "invite": invite,
            "full_name": full_name.strip(),
            "password": password,
            "mfa_secret": mfa.generate_secret(),
        }
        st.rerun()
        return

    invite = pending["invite"]
    st.success(f"Convite válido para **{invite['email']}** (perfil {invite['role']}).")
    st.markdown("**Passo obrigatório:** configure o segundo fator antes da ativação.")
    st.code(pending["mfa_secret"])
    st.caption(mfa.provisioning_uri(pending["mfa_secret"], invite["email"]))

    with st.form("invite_mfa_form"):
        code = st.text_input("Código gerado pela aplicação autenticadora")
        col1, col2 = st.columns(2)
        submitted = col1.form_submit_button("Ativar Conta", use_container_width=True)
        cancelled = col2.form_submit_button("Cancelar", use_container_width=True)
    if cancelled:
        st.session_state.pending_activation = None
        st.rerun()
    if not submitted:
        return
    if not mfa.verify_code(pending["mfa_secret"], code):
        st.error("Código incorreto. Tente novamente.")
        return

    result = auth.activate_invited_user(
        invite, pending["full_name"], pending["password"], pending["mfa_secret"]
    )
    st.session_state.pending_activation = None
    if not result["ok"]:
        st.error(result["reason"])
        return
    st.success("Conta ativada com MFA. Inicie sessão no separador ao lado.")
