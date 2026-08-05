"""Entrada na plataforma: iniciar sessão, ativar convite, pedir licença.

Três vias e nenhuma delas cria uma conta por iniciativa de quem preenche:

  * Iniciar sessão — palavra-passe e, obrigatoriamente, segundo fator.
  * Ativar convite — código de uso único emitido pelo administrador da
    organização, com MFA configurado antes de a conta existir.
  * Pedir licença — o equivalente ao registo, mas honesto: cria um contacto
    no CRM comercial. Quem preenche fica à espera de uma conversa, não de
    um ecrã de boas-vindas. É a decisão que a página pública defende.
"""

import streamlit as st

from database.connection import system_transaction
from services import mfa
from utils import auth, tema

SECTORES = ["Petróleo e Gás — Exploração e Produção", "FPSO e Offshore", "Refinação",
            "Terminais e Armazenagem", "Mineração", "Energia", "Água",
            "Telecomunicações", "Portos e Logística", "Banca", "Outro"]


def render():
    tema.aplicar()
    esquerda, centro, direita = st.columns([1, 2.2, 1])
    with centro:
        st.markdown(
            '<div style="text-align:center;padding:18px 0 6px">'
            '<div style="font-size:34px">🛡️</div>'
            '<h1 style="font-size:30px;margin:6px 0 2px">GRC Angola</h1>'
            '<p style="color:#93A6B0;margin:0;font-size:15px">Governação, Risco e '
            'Conformidade para infraestruturas críticas</p>'
            '<p style="color:#6A7C86;margin:6px 0 0;font-size:12.5px;letter-spacing:.1em;'
            'text-transform:uppercase">Petróleo e Gás · Angola</p></div>',
            unsafe_allow_html=True,
        )
        st.write("")
        aba_entrar, aba_convite, aba_licenca = st.tabs(
            ["Iniciar sessão", "Ativar convite", "Pedir licença"]
        )
        with aba_entrar:
            _entrar()
        with aba_convite:
            _ativar_convite()
        with aba_licenca:
            _pedir_licenca()

        st.divider()
        st.caption(
            "O acesso é aprovisionado por contrato. Não existe registo automático de "
            "contas — uma plataforma que guarda o inventário OT de um operador não "
            "abre contas a quem preenche um formulário. Fornecedores usam o portal de "
            "terceiros; denúncias têm canal próprio e anónimo."
        )


# ---------------------------------------------------------------- sessão

def _concluir_sessao(utilizador: dict):
    auth.finalize_login(utilizador)
    st.session_state.authenticated = True
    st.session_state.user_id = utilizador["user_id"]
    st.session_state.user_role = utilizador["role"]
    st.session_state.tenant_id = utilizador["tenant_id"]
    st.session_state.pending_login_user = None
    st.session_state.current_page = (
        "AUDITOR_DASHBOARD" if utilizador["role"] == "CNC_Auditor" else "HOME"
    )
    if utilizador["is_emergency_account"]:
        st.session_state.emergency_session = True
    st.rerun()


def _entrar():
    pendente = st.session_state.get("pending_login_user")

    if pendente is None:
        with st.form("form_entrar"):
            email = st.text_input("Correio eletrónico corporativo")
            palavra = st.text_input("Palavra-passe", type="password")
            submetido = st.form_submit_button("Continuar", use_container_width=True)
        if not submetido:
            return
        if not email or not palavra:
            st.warning("Introduza o correio eletrónico e a palavra-passe.")
            return
        try:
            resultado = auth.authenticate(email, palavra)
        except Exception:
            st.error("Serviço de autenticação indisponível. Tente novamente.")
            return
        if not resultado["ok"]:
            st.error(resultado["reason"])
            return

        utilizador = resultado["user"]
        # Contas de emergência não têm TOTP por desenho: têm de funcionar com
        # o fornecedor de identidade em baixo. A utilização é alertada.
        if utilizador["is_emergency_account"]:
            st.warning("Conta de emergência: a utilização é registada e alertada de imediato.")
            _concluir_sessao(utilizador)
            return
        st.session_state.pending_login_user = utilizador
        st.rerun()

    elif not pendente["mfa_enabled"]:
        _configurar_mfa(pendente)
    else:
        st.info(f"Sessão pendente para **{pendente['email']}** — segundo fator obrigatório.")
        with st.form("form_totp"):
            codigo = st.text_input("Código do autenticador (TOTP)")
            col1, col2 = st.columns(2)
            confirmar = col1.form_submit_button("Entrar", use_container_width=True)
            cancelar = col2.form_submit_button("Cancelar", use_container_width=True)
        if cancelar:
            st.session_state.pending_login_user = None
            st.rerun()
        if confirmar:
            if mfa.verify_code(pendente["mfa_secret"], codigo):
                _concluir_sessao(pendente)
            else:
                st.error("Código incorreto. Confirme o relógio do dispositivo.")


def _configurar_mfa(pendente: dict):
    st.warning("Primeira sessão: configure a autenticação multifator antes de continuar.")
    if not st.session_state.get("mfa_setup_secret"):
        st.session_state.mfa_setup_secret = mfa.generate_secret()
    segredo = st.session_state.mfa_setup_secret
    st.markdown("Registe este segredo na sua aplicação autenticadora:")
    st.code(segredo)
    st.caption(mfa.provisioning_uri(segredo, pendente["email"]))
    with st.form("form_mfa"):
        codigo = st.text_input("Código gerado pela aplicação")
        submetido = st.form_submit_button("Ativar MFA e entrar", use_container_width=True)
    if submetido:
        if mfa.verify_code(segredo, codigo):
            auth.enable_mfa(pendente["user_id"], segredo)
            pendente["mfa_enabled"] = True
            pendente["mfa_secret"] = segredo
            st.session_state.mfa_setup_secret = None
            _concluir_sessao(pendente)
        else:
            st.error("Código incorreto.")


# ---------------------------------------------------------------- convite

def _ativar_convite():
    st.caption("Código de uso único emitido pelo administrador da sua organização, "
               "válido 72 horas.")
    pendente = st.session_state.get("pending_activation")

    if pendente is None:
        with st.form("form_convite"):
            codigo = st.text_input("Código de convite")
            nome = st.text_input("Nome completo")
            palavra = st.text_input("Definir palavra-passe", type="password")
            confirmar = st.text_input("Confirmar palavra-passe", type="password")
            submetido = st.form_submit_button("Validar convite", use_container_width=True)
        if not submetido:
            return
        if not codigo.strip() or not nome.strip():
            st.warning("Preencha o código e o nome completo.")
            return
        if len(palavra) < 12:
            st.error("A palavra-passe deve ter pelo menos 12 caracteres.")
            return
        if palavra != confirmar:
            st.error("As palavras-passe não coincidem.")
            return
        convite = auth.resolve_invite(codigo.strip())
        if convite is None:
            st.error("Convite inválido, expirado ou já utilizado.")
            return
        st.session_state.pending_activation = {
            "invite": convite, "full_name": nome.strip(), "password": palavra,
            "mfa_secret": mfa.generate_secret(),
        }
        st.rerun()
        return

    convite = pendente["invite"]
    st.success(f"Convite válido para **{convite['email']}** (perfil {convite['role']}).")
    st.markdown("**Passo obrigatório:** configure o segundo fator antes da ativação.")
    st.code(pendente["mfa_secret"])
    st.caption(mfa.provisioning_uri(pendente["mfa_secret"], convite["email"]))
    with st.form("form_convite_mfa"):
        codigo = st.text_input("Código gerado pela aplicação autenticadora")
        col1, col2 = st.columns(2)
        submetido = col1.form_submit_button("Ativar conta", use_container_width=True)
        cancelar = col2.form_submit_button("Cancelar", use_container_width=True)
    if cancelar:
        st.session_state.pending_activation = None
        st.rerun()
    if not submetido:
        return
    if not mfa.verify_code(pendente["mfa_secret"], codigo):
        st.error("Código incorreto.")
        return
    resultado = auth.activate_invited_user(
        convite, pendente["full_name"], pendente["password"], pendente["mfa_secret"])
    st.session_state.pending_activation = None
    if not resultado["ok"]:
        st.error(resultado["reason"])
        return
    st.success("Conta ativada com MFA. Inicie sessão no primeiro separador.")


# ---------------------------------------------------------------- licença

def _pedir_licenca():
    """O «registo» desta plataforma: cria um lead comercial, não uma conta."""
    st.caption(
        "Preencha para iniciarmos a conversa. Não é criada nenhuma conta: "
        "qualificamos o âmbito, apresentamos proposta, e a organização só é "
        "aprovisionada depois de contrato assinado."
    )
    with st.form("form_licenca"):
        col1, col2 = st.columns(2)
        empresa = col1.text_input("Empresa")
        sector = col2.selectbox("Sector", SECTORES)
        nome = col1.text_input("Nome do responsável")
        cargo_email = col2.text_input("Correio eletrónico corporativo")
        telefone = col1.text_input("Telefone")
        instalacoes = col2.number_input("Instalações a cobrir", min_value=1, value=1)
        utilizadores = col1.number_input("Utilizadores previstos", min_value=1, value=10)
        mensagem = st.text_area("Contexto: referenciais exigidos, prazos, obrigações")
        submetido = st.form_submit_button("Pedir licença", use_container_width=True)

    if not submetido:
        return
    if not empresa.strip() or not nome.strip() or "@" not in cargo_email:
        st.error("Empresa, nome do responsável e correio eletrónico válido são obrigatórios.")
        return

    with system_transaction() as cur:
        cur.execute(
            """
            INSERT INTO crm_contacts (company_name, contact_name, email, phone, sector,
                notes, facilities_estimate, users_estimate, message, source)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,'Pedido_Licenca')
            """,
            (empresa.strip(), nome.strip(), cargo_email.strip().lower(), telefone.strip(),
             sector, f"Pedido submetido pela aplicação.", int(instalacoes),
             int(utilizadores), mensagem.strip() or None),
        )

    st.success(
        f"Pedido registado para **{empresa.strip()}**. A equipa comercial entra em "
        "contacto por {}.".format(cargo_email.strip().lower())
    )
    st.info(
        "Próximos passos: qualificação do âmbito → proposta com perfil de implantação "
        "e região de dados → contrato → aprovisionamento da organização e convite ao "
        "seu primeiro administrador."
    )
