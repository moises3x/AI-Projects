"""Plano de Controlo / CRM — admin.makelaelite.com.

A consola de quem vende: funil comercial, aprovisionamento de organizações,
ciclo de vida das licenças, faturação, e suporte com consentimento do
cliente. Aplicação separada, realm de identidade separado, sessão separada
— nunca servida no domínio da aplicação de cliente.

    streamlit run control_plane/admin_app.py --server.port 8600
"""

import os
import sys
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import streamlit as st

from control_plane.staff_auth import render_staff_login
from database.connection import system_transaction
from services.comercial import (
    LIMITES_POR_ESCALAO,
    PRECO_TABELA_USD,
    estado_da_licenca,
    numero_de_fatura,
    periodo_de_faturacao,
    receita_recorrente,
    taxa_de_conversao,
    valor_mensal,
)
from services.invites import generate_emergency_password, generate_token, invite_expiry
from services.license_signing import sign_license
from utils import audit, auth, tema
from utils.tabelas import mostrar_tabela

st.set_page_config(page_title="Plano de Controlo — GRC Angola", page_icon="🗝️",
                   layout="wide", initial_sidebar_state="expanded")

FASES = ["Contacto", "Qualificacao", "Proposta", "Contrato_Assinado", "Perdido"]
MODULOS = ["core", "risk", "compliance", "tprm", "telemetry", "ai_assistant",
           "incidents", "policies", "whistleblowing"]

CONSULTAS_SUPORTE = {
    "Resumo de riscos": "SELECT title, status, aoa_financial_exposure FROM risk_register WHERE tenant_id = %s ORDER BY aoa_financial_exposure DESC LIMIT 50",
    "Ativos por nível Purdue": "SELECT purdue_level, COUNT(*) FROM asset_inventory WHERE tenant_id = %s GROUP BY purdue_level ORDER BY purdue_level",
    "Alertas de telemetria pendentes": "SELECT source_vendor, severity_level, created_at FROM telemetry_alerts WHERE tenant_id = %s AND is_processed = FALSE ORDER BY created_at DESC LIMIT 50",
    "Utilização da licença": "SELECT (SELECT COUNT(*) FROM asset_inventory WHERE tenant_id = %(t)s) AS ativos, (SELECT COUNT(*) FROM users WHERE tenant_id = %(t)s AND is_active) AS utilizadores",
}

PAGINAS = ["Visão geral", "Funil comercial", "Aprovisionar", "Clientes",
           "Faturação", "Suporte", "Notificações"]


def main():
    tema.aplicar()
    if "staff_user" not in st.session_state:
        st.session_state.staff_user = None

    if st.session_state.staff_user is None:
        esquerda, centro, direita = st.columns([1, 2, 1])
        with centro:
            st.markdown('<div style="text-align:center;padding:20px 0">'
                        '<div style="font-size:32px">🗝️</div>'
                        '<h1 style="font-size:28px;margin:6px 0 2px">Plano de Controlo</h1>'
                        '<p style="color:#93A6B0;margin:0">Reservado à equipa. Realm de '
                        'identidade próprio — nenhuma sessão partilhada com clientes.</p>'
                        '</div>', unsafe_allow_html=True)
            render_staff_login()
        return

    staff = st.session_state.staff_user
    with st.sidebar:
        st.markdown("### 🗝️ Plano de Controlo")
        st.caption(f"{staff['full_name']} · {staff['role']}")
        st.divider()
        if "pagina_admin" not in st.session_state:
            st.session_state.pagina_admin = "Visão geral"
        for pagina in PAGINAS:
            if st.button(pagina, key=f"nav_{pagina}", use_container_width=True):
                st.session_state.pagina_admin = pagina
                st.rerun()
        st.divider()
        if st.button("Terminar sessão", use_container_width=True):
            for chave in list(st.session_state.keys()):
                del st.session_state[chave]
            st.rerun()

    {"Visão geral": visao_geral, "Funil comercial": funil, "Aprovisionar": aprovisionar,
     "Clientes": clientes, "Faturação": faturacao, "Suporte": suporte,
     "Notificações": notificacoes}[st.session_state.pagina_admin](staff)


# ------------------------------------------------------------ visão geral

def _carregar_clientes() -> list:
    with system_transaction() as cur:
        cur.execute(
            """
            SELECT t.tenant_id, t.company_name, t.angolan_tax_id_nif, t.licensing_tier,
                   t.deployment_profile, t.data_region, t.subscription_status,
                   t.license_valid_until, t.support_tier, t.monthly_value_usd,
                   t.max_asset_allowance, t.max_user_allowance, t.created_at,
                   (SELECT COUNT(*) FROM asset_inventory a WHERE a.tenant_id = t.tenant_id) AS ativos,
                   (SELECT COUNT(*) FROM users u WHERE u.tenant_id = t.tenant_id
                      AND u.is_active AND NOT u.is_emergency_account) AS utilizadores
            FROM tenants t ORDER BY t.company_name
            """
        )
        return [dict(linha) for linha in cur.fetchall()]


def visao_geral(staff):
    tema.cabecalho("Visão geral", chapa="Operação",
                   descricao="Receita, carteira e o que exige atenção esta semana.")
    lista = _carregar_clientes()
    receita = receita_recorrente(lista)

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        tema.mosaico("Receita mensal (MRR)", f"${receita['mrr']:,.0f}",
                     f"ARR ${receita['arr']:,.0f}", "ok")
    with col2:
        tema.mosaico("Clientes ativos", receita["clientes_ativos"],
                     f"ticket médio ${receita['ticket_medio']:,.0f}", "neutro")
    with col3:
        tema.mosaico("Receita em risco", f"${receita['receita_em_risco']:,.0f}",
                     "subscrições em atraso",
                     "mau" if receita["receita_em_risco"] else "ok")
    with col4:
        expirando = [c for c in lista if c["license_valid_until"]
                     and c["license_valid_until"] <= date.today() + timedelta(days=90)]
        tema.mosaico("Renovações em 90 dias", len(expirando),
                     "licenças a caducar", "aviso" if expirando else "ok")

    st.write("")
    col_esq, col_dir = st.columns([1.3, 1])

    with col_esq:
        st.markdown("#### Precisa de ação")
        accoes = []
        for cliente in lista:
            rotulo, tom = estado_da_licenca(cliente["license_valid_until"])
            if tom in ("mau", "aviso"):
                accoes.append((tom, f"<b>{cliente['company_name']}</b> — licença {rotulo.lower()}."))
            if cliente["subscription_status"] == "Past_Due":
                accoes.append(("mau", f"<b>{cliente['company_name']}</b> — subscrição em atraso."))
            limite = LIMITES_POR_ESCALAO.get(cliente["licensing_tier"], {})
            if limite and cliente["ativos"] >= cliente["max_asset_allowance"] * 0.9:
                accoes.append(("aviso", f"<b>{cliente['company_name']}</b> — "
                                        f"{cliente['ativos']}/{cliente['max_asset_allowance']} "
                                        "ativos: candidato a upgrade."))
        with system_transaction() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM crm_contacts WHERE pipeline_stage = "
                        "'Contrato_Assinado' AND provisioned_tenant_id IS NULL")
            por_provisionar = cur.fetchone()["n"]
        if por_provisionar:
            accoes.append(("info", f"<b>{por_provisionar}</b> contrato(s) assinado(s) por "
                                   "aprovisionar."))
        if not accoes:
            tema.tarefa("Nada pendente. Carteira em dia.", "info")
        for tom, texto in accoes[:10]:
            tema.tarefa(texto, tom)

    with col_dir:
        st.markdown("#### Carteira por escalão")
        if lista:
            frame = pd.DataFrame(lista)
            st.bar_chart(frame.groupby("licensing_tier").size(),
                         x_label="Escalão", y_label="Clientes")
            st.markdown("#### Por perfil de implantação")
            st.bar_chart(frame.groupby("deployment_profile").size(),
                         x_label="Implantação", y_label="Clientes")


# ---------------------------------------------------------------- funil

def funil(staff):
    tema.cabecalho("Funil comercial", chapa="CRM",
                   descricao="Nada é aprovisionado antes de «Contrato_Assinado».")

    with system_transaction() as cur:
        cur.execute("SELECT * FROM crm_contacts ORDER BY created_at DESC LIMIT 200")
        contactos = [dict(linha) for linha in cur.fetchall()]

    conversao = taxa_de_conversao(contactos)
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        tema.mosaico("Contactos", conversao["total"], "no funil", "neutro")
    with col2:
        tema.mosaico("Contratos assinados", conversao["assinados"], "", "ok")
    with col3:
        tema.mosaico("Taxa de conversão", f"{conversao['taxa']}%",
                     "sobre decididos", "neutro")
    with col4:
        valor = sum(float(c["expected_value_usd"] or 0) for c in contactos
                    if c["pipeline_stage"] in ("Qualificacao", "Proposta"))
        tema.mosaico("Pipeline em aberto", f"${valor:,.0f}", "qualificação + proposta", "info")

    st.write("")
    colunas = st.columns(len(FASES))
    for coluna, fase in zip(colunas, FASES):
        with coluna:
            desta_fase = [c for c in contactos if c["pipeline_stage"] == fase]
            st.markdown(f"**{fase.replace('_',' ')}** ({len(desta_fase)})")
            for contacto in desta_fase[:8]:
                origem = "📨" if contacto.get("source") == "Pedido_Licenca" else "☎️"
                st.markdown(
                    f'<div class="cartao" style="margin-bottom:8px"><b>{origem} '
                    f'{contacto["company_name"]}</b>'
                    f'<span>{contacto["contact_name"]} · {contacto["sector"] or "—"}</span>'
                    f'<span class="est">{contacto["facilities_estimate"] or "?"} instalações · '
                    f'{contacto["users_estimate"] or "?"} utilizadores</span></div>',
                    unsafe_allow_html=True)

    st.divider()
    aba_mover, aba_novo = st.tabs(["Trabalhar contacto", "Registar contacto"])

    with aba_mover:
        abertos = [c for c in contactos if c["provisioned_tenant_id"] is None]
        if not abertos:
            st.info("Nenhum contacto por trabalhar.")
        else:
            contacto = st.selectbox("Contacto", abertos,
                                    format_func=lambda c: f"{c['company_name']} [{c['pipeline_stage']}]")
            if contacto.get("message"):
                st.markdown("**Contexto submetido pelo cliente:**")
                st.info(contacto["message"])
            col1, col2, col3 = st.columns(3)
            fase = col1.selectbox("Fase", FASES, index=FASES.index(contacto["pipeline_stage"]))
            valor = col2.number_input("Valor esperado (USD/mês)", min_value=0.0,
                                      value=float(contacto["expected_value_usd"] or 0), step=100.0)
            proxima = col3.date_input("Próxima ação",
                                      value=contacto["next_action_date"] or date.today())
            nota = st.text_area("Notas", value=contacto["notes"] or "")
            if st.button("Guardar", use_container_width=True):
                with system_transaction() as cur:
                    cur.execute(
                        """UPDATE crm_contacts SET pipeline_stage=%s, expected_value_usd=%s,
                           next_action_date=%s, notes=%s, updated_at=NOW() WHERE contact_id=%s""",
                        (fase, valor, proxima, nota, contacto["contact_id"]))
                st.success("Contacto atualizado.")
                st.rerun()

    with aba_novo:
        with st.form("novo_contacto"):
            col1, col2 = st.columns(2)
            empresa = col1.text_input("Empresa")
            nome = col2.text_input("Contacto")
            email = col1.text_input("Correio eletrónico")
            telefone = col2.text_input("Telefone")
            sector = col1.selectbox("Sector", ["Petróleo e Gás", "Energia", "Água",
                                               "Telecomunicações", "Mineração", "Banca",
                                               "Transportes", "Outro"])
            notas = st.text_area("Notas")
            if st.form_submit_button("Registar") and empresa.strip() and nome.strip():
                with system_transaction() as cur:
                    cur.execute(
                        """INSERT INTO crm_contacts (company_name, contact_name, email,
                           phone, sector, notes, source) VALUES (%s,%s,%s,%s,%s,%s,'Directo')""",
                        (empresa.strip(), nome.strip(), email.strip(), telefone.strip(),
                         sector, notas))
                st.success("Contacto registado.")
                st.rerun()


# ------------------------------------------------------------ aprovisionar

def aprovisionar(staff):
    tema.cabecalho("Aprovisionar organização", chapa="Entrega",
                   descricao="Emite a licença assinada, o único convite ao primeiro "
                             "administrador e as duas contas de emergência.")

    with system_transaction() as cur:
        cur.execute(
            """SELECT contact_id, company_name, contact_name, email, facilities_estimate,
               users_estimate FROM crm_contacts WHERE pipeline_stage='Contrato_Assinado'
               AND provisioned_tenant_id IS NULL ORDER BY company_name""")
        elegiveis = [dict(linha) for linha in cur.fetchall()]

    if not elegiveis:
        st.info("Nenhum contrato assinado por aprovisionar. Só contratos assinados chegam aqui.")
        return

    contacto = st.selectbox("Contrato assinado", elegiveis,
                            format_func=lambda c: f"{c['company_name']} ({c['contact_name']})")

    with st.form("aprovisionamento"):
        col1, col2 = st.columns(2)
        empresa = col1.text_input("Designação social", value=contacto["company_name"])
        nif = col2.text_input("NIF")
        col3, col4, col5 = st.columns(3)
        escalao = col3.selectbox("Escalão", list(PRECO_TABELA_USD))
        implantacao = col4.selectbox("Implantação", ["SaaS", "Sovereign"])
        regiao = col5.selectbox("Região de dados", ["Angola-Luanda", "Angola-Soberana", "EU-West"])
        modulos = st.multiselect("Módulos contratados", MODULOS, default=["core", "risk"])
        limites = LIMITES_POR_ESCALAO[escalao]
        col6, col7, col8 = st.columns(3)
        max_ativos = col6.number_input("Limite de ativos", min_value=10,
                                       value=limites["ativos"])
        max_utilizadores = col7.number_input("Limite de utilizadores", min_value=2,
                                             value=limites["utilizadores"])
        suporte = col8.selectbox("Nível de suporte", ["Standard", "Premium", "Mission_Critical"])
        col9, col10, col11 = st.columns(3)
        inicio = col9.date_input("Vigência — início", value=date.today())
        fim = col10.date_input("Vigência — fim", value=date.today() + timedelta(days=365))
        valor = col11.number_input("Valor acordado (USD/mês)", min_value=0.0,
                                   value=PRECO_TABELA_USD[escalao], step=100.0,
                                   help="Preço de tabela como sugestão; prevalece o negociado.")
        email_admin = st.text_input("Correio do primeiro administrador",
                                    value=contacto["email"] or "")
        submetido = st.form_submit_button("Emitir licença e aprovisionar",
                                          use_container_width=True)

    if not submetido:
        return
    if not nif.strip() or "@" not in (email_admin or ""):
        st.error("NIF e correio do administrador são obrigatórios.")
        return
    if fim <= inicio:
        st.error("A vigência final tem de ser posterior ao início.")
        return

    chave = os.environ.get("LICENSE_SIGNING_PRIVATE_KEY", "")
    licenca = {"company_name": empresa.strip(), "nif": nif.strip(),
               "deployment_profile": implantacao, "data_region": regiao,
               "licensing_tier": escalao, "modules": sorted(modulos),
               "max_users": int(max_utilizadores), "max_assets": int(max_ativos),
               "valid_from": inicio, "valid_until": fim, "support_tier": suporte}
    assinatura = sign_license(licenca, chave) if chave else ""
    if not assinatura:
        st.warning("LICENSE_SIGNING_PRIVATE_KEY não configurada — licença SEM assinatura.")

    convite, resumo = generate_token()
    emergencia = []
    with system_transaction() as cur:
        cur.execute(
            """INSERT INTO tenants (company_name, angolan_tax_id_nif, licensing_tier,
               max_asset_allowance, deployment_profile, data_region, contracted_modules,
               max_user_allowance, license_valid_from, license_valid_until, support_tier,
               license_signature, currency_preference, monthly_value_usd, account_manager)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'AOA',%s,%s) RETURNING tenant_id""",
            (empresa.strip(), nif.strip(), escalao, int(max_ativos), implantacao, regiao,
             ",".join(sorted(modulos)), int(max_utilizadores), inicio, fim, suporte,
             assinatura, valor, staff["staff_id"]))
        tenant_id = cur.fetchone()["tenant_id"]

        cur.execute(
            """INSERT INTO user_invites (tenant_id, email, role, token_hash, expires_at,
               invited_by_staff) VALUES (%s,%s,'Org_Admin',%s,%s,%s)""",
            (tenant_id, email_admin.strip().lower(), resumo, invite_expiry(), staff["staff_id"]))

        for indice in (1, 2):
            senha = generate_emergency_password()
            endereco = f"emergencia{indice}@{nif.strip().lower()}.breakglass.local"
            cur.execute(
                """INSERT INTO users (tenant_id, email, password_hash, full_name, role,
                   is_emergency_account, emergency_revalidated_at, mfa_enabled)
                   VALUES (%s,%s,%s,%s,'Org_Admin',TRUE,NOW(),FALSE)""",
                (tenant_id, endereco, auth.hash_password(senha), f"Conta de Emergência {indice}"))
            emergencia.append((endereco, senha))

        cur.execute(
            """INSERT INTO subscription_events (tenant_id, event_type, to_value,
               monthly_value_usd, effective_date, staff_id, notes)
               VALUES (%s,'Provisionada',%s,%s,%s,%s,'Aprovisionamento inicial')""",
            (tenant_id, escalao, valor, inicio, staff["staff_id"]))
        cur.execute("UPDATE crm_contacts SET provisioned_tenant_id=%s, updated_at=NOW() "
                    "WHERE contact_id=%s", (tenant_id, contacto["contact_id"]))

    audit.log_action(tenant_id, staff["staff_id"],
                     f"TENANT_PROVISIONED company={empresa.strip()} por={staff['email']}")
    st.success(f"Organização aprovisionada — {empresa.strip()}.")
    st.markdown("**Convite do primeiro administrador** (uso único, 72 h):")
    st.code(convite)
    st.markdown("**Contas de emergência** — entregar ao cliente para cofre físico:")
    for endereco, senha in emergencia:
        st.code(f"{endereco}  →  {senha}")
    st.caption("Ambos apresentados apenas agora; a base guarda só resumos.")


# ---------------------------------------------------------------- clientes

def clientes(staff):
    tema.cabecalho("Clientes", chapa="Carteira",
                   descricao="Licença, consumo e histórico de cada organização.")
    lista = _carregar_clientes()
    if not lista:
        st.info("Nenhuma organização aprovisionada.")
        return

    mostrar_tabela(lista, esconder=["tenant_id", "created_at", "max_user_allowance"])
    st.divider()

    cliente = st.selectbox("Organização", lista, format_func=lambda c: c["company_name"])
    rotulo, tom = estado_da_licenca(cliente["license_valid_until"])

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        tema.mosaico("Licença", rotulo, cliente["licensing_tier"], tom)
    with col2:
        uso = cliente["ativos"] / max(cliente["max_asset_allowance"], 1) * 100
        tema.mosaico("Ativos", f"{cliente['ativos']}/{cliente['max_asset_allowance']}",
                     f"{uso:.0f}% da licença",
                     "mau" if uso >= 100 else "aviso" if uso >= 90 else "ok")
    with col3:
        tema.mosaico("Utilizadores", f"{cliente['utilizadores']}/{cliente['max_user_allowance']}",
                     "ativos", "neutro")
    with col4:
        tema.mosaico("Valor mensal", f"${valor_mensal(cliente):,.0f}",
                     cliente["subscription_status"], "neutro")

    aba_licenca, aba_historico, aba_notas = st.tabs(["Alterar licença", "Histórico", "Notas"])

    with aba_licenca:
        col1, col2, col3 = st.columns(3)
        novo_escalao = col1.selectbox("Escalão", list(PRECO_TABELA_USD),
                                      index=list(PRECO_TABELA_USD).index(cliente["licensing_tier"]))
        novo_estado = col2.selectbox("Estado", ["Active", "Past_Due", "Suspended"],
                                     index=["Active", "Past_Due", "Suspended"].index(
                                         cliente["subscription_status"]))
        nova_validade = col3.date_input("Válida até",
                                        value=cliente["license_valid_until"] or date.today())
        col4, col5 = st.columns(2)
        novo_valor = col4.number_input("Valor mensal (USD)", min_value=0.0,
                                       value=float(valor_mensal(cliente)), step=100.0)
        motivo = col5.text_input("Motivo da alteração")

        if st.button("Aplicar alteração", use_container_width=True):
            if not motivo.strip():
                st.error("Registe o motivo — o histórico de licença é o que sustenta a fatura.")
                return
            if novo_escalao != cliente["licensing_tier"]:
                tipo = "Escalao_Alterado"
            elif novo_estado == "Suspended":
                tipo = "Suspensa"
            elif cliente["subscription_status"] == "Suspended" and novo_estado == "Active":
                tipo = "Reativada"
            else:
                tipo = "Renovada"
            limites = LIMITES_POR_ESCALAO[novo_escalao]
            with system_transaction() as cur:
                cur.execute(
                    """UPDATE tenants SET licensing_tier=%s, subscription_status=%s,
                       license_valid_until=%s, monthly_value_usd=%s,
                       max_asset_allowance=%s, max_user_allowance=%s WHERE tenant_id=%s""",
                    (novo_escalao, novo_estado, nova_validade, novo_valor,
                     limites["ativos"], limites["utilizadores"], cliente["tenant_id"]))
                cur.execute(
                    """INSERT INTO subscription_events (tenant_id, event_type, from_value,
                       to_value, monthly_value_usd, staff_id, notes)
                       VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                    (cliente["tenant_id"], tipo, cliente["licensing_tier"], novo_escalao,
                     novo_valor, staff["staff_id"], motivo.strip()))
            st.success(f"Licença atualizada ({tipo}).")
            st.rerun()

    with aba_historico:
        with system_transaction() as cur:
            cur.execute(
                """SELECT event_type, from_value, to_value, monthly_value_usd,
                   effective_date, notes FROM subscription_events WHERE tenant_id=%s
                   ORDER BY effective_date DESC, created_at DESC""",
                (cliente["tenant_id"],))
            eventos = cur.fetchall()
        if eventos:
            mostrar_tabela(eventos)
        else:
            st.info("Sem eventos de subscrição.")

    with aba_notas:
        with system_transaction() as cur:
            cur.execute("""SELECT n.body, n.created_at, s.full_name FROM tenant_notes n
                           LEFT JOIN staff_users s ON s.staff_id = n.staff_id
                           WHERE n.tenant_id=%s ORDER BY n.created_at DESC LIMIT 50""",
                        (cliente["tenant_id"],))
            notas = cur.fetchall()
        for nota in notas:
            st.markdown(f"**{nota['full_name'] or 'Equipa'}** · {nota['created_at']:%d/%m/%Y}")
            st.markdown(f"> {nota['body']}")
        nova = st.text_area("Nova nota")
        if st.button("Adicionar nota") and nova.strip():
            with system_transaction() as cur:
                cur.execute("INSERT INTO tenant_notes (tenant_id, staff_id, body) "
                            "VALUES (%s,%s,%s)",
                            (cliente["tenant_id"], staff["staff_id"], nova.strip()))
            st.rerun()


# ---------------------------------------------------------------- faturação

def faturacao(staff):
    tema.cabecalho("Faturação", chapa="Receita",
                   descricao="Emissão e cobrança das licenças contratadas.")
    with system_transaction() as cur:
        cur.execute(
            """SELECT i.invoice_id, i.invoice_number, t.company_name, i.period_start,
               i.period_end, i.currency, i.amount, i.status, i.due_at
               FROM invoices i JOIN tenants t ON t.tenant_id = i.tenant_id
               ORDER BY i.issued_at DESC LIMIT 200""")
        faturas = [dict(linha) for linha in cur.fetchall()]

    emitidas = [f for f in faturas if f["status"] == "Emitida"]
    vencidas = [f for f in faturas if f["status"] == "Vencida"
                or (f["status"] == "Emitida" and f["due_at"] and f["due_at"] < date.today())]
    pagas = [f for f in faturas if f["status"] == "Paga"]

    col1, col2, col3 = st.columns(3)
    with col1:
        tema.mosaico("Por cobrar", f"${sum(float(f['amount']) for f in emitidas):,.0f}",
                     f"{len(emitidas)} fatura(s)", "aviso" if emitidas else "ok")
    with col2:
        tema.mosaico("Vencidas", len(vencidas), "além do prazo",
                     "mau" if vencidas else "ok")
    with col3:
        tema.mosaico("Cobrado", f"${sum(float(f['amount']) for f in pagas):,.0f}",
                     f"{len(pagas)} fatura(s)", "ok")

    st.write("")
    if faturas:
        mostrar_tabela(faturas, esconder=["invoice_id"])
    else:
        st.info("Nenhuma fatura emitida.")

    aba_emitir, aba_cobrar = st.tabs(["Emitir fatura", "Registar pagamento"])

    with aba_emitir:
        lista = _carregar_clientes()
        if not lista:
            st.info("Sem clientes.")
        else:
            cliente = st.selectbox("Cliente", lista, format_func=lambda c: c["company_name"],
                                   key="fat_cliente")
            col1, col2, col3 = st.columns(3)
            inicio = col1.date_input("Início do período", value=date.today().replace(day=1))
            meses = col2.number_input("Meses", min_value=1, max_value=12, value=1)
            moeda = col3.selectbox("Moeda", ["USD", "AOA", "EUR"])
            montante = valor_mensal(cliente) * meses
            if moeda == "AOA":
                from services.risk_engine import fetch_bna_usd_aoa_rate
                taxa = fetch_bna_usd_aoa_rate()
                montante *= taxa
            else:
                taxa = 1.0
            st.caption(f"Montante calculado: {montante:,.2f} {moeda}")
            if st.button("Emitir", use_container_width=True):
                periodo = periodo_de_faturacao(inicio, int(meses))
                with system_transaction() as cur:
                    cur.execute("SELECT COUNT(*) AS n FROM invoices")
                    sequencia = cur.fetchone()["n"] + 1
                    cur.execute(
                        """INSERT INTO invoices (tenant_id, invoice_number, period_start,
                           period_end, currency, amount, fx_rate_to_usd, due_at)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                        (cliente["tenant_id"], numero_de_fatura(sequencia), periodo[0],
                         periodo[1], moeda, round(montante, 2), taxa,
                         date.today() + timedelta(days=30)))
                st.success(f"Fatura {numero_de_fatura(sequencia)} emitida.")
                st.rerun()

    with aba_cobrar:
        if not emitidas:
            st.info("Sem faturas por cobrar.")
        else:
            fatura = st.selectbox("Fatura", emitidas,
                                  format_func=lambda f: f"{f['invoice_number']} · "
                                                        f"{f['company_name']} · "
                                                        f"{float(f['amount']):,.2f} {f['currency']}")
            if st.button("Marcar como paga", use_container_width=True):
                with system_transaction() as cur:
                    cur.execute("UPDATE invoices SET status='Paga', paid_at=CURRENT_DATE "
                                "WHERE invoice_id=%s", (fatura["invoice_id"],))
                st.success("Pagamento registado.")
                st.rerun()


# ---------------------------------------------------------------- suporte

def suporte(staff):
    tema.cabecalho("Consola de suporte", chapa="Acesso com consentimento",
                   descricao="Sem acesso permanente: pedimos, o administrador do cliente "
                             "aprova por tempo limitado, e cada consulta fica no registo "
                             "de auditoria dele.")
    lista = _carregar_clientes()
    if not lista:
        st.info("Sem organizações.")
        return
    cliente = st.selectbox("Organização", lista, format_func=lambda c: c["company_name"])

    with st.form("pedido_suporte"):
        ambito = st.selectbox("Âmbito pedido", list(CONSULTAS_SUPORTE))
        motivo = st.text_area("Justificação (visível ao cliente)")
        if st.form_submit_button("Pedir acesso ao administrador do cliente") and motivo.strip():
            with system_transaction() as cur:
                cur.execute(
                    """INSERT INTO support_access_requests (tenant_id, staff_id, scope, reason)
                       VALUES (%s,%s,%s,%s)""",
                    (cliente["tenant_id"], staff["staff_id"], ambito, motivo.strip()))
            st.success("Pedido submetido — aguarda aprovação do cliente.")

    with system_transaction() as cur:
        cur.execute(
            """SELECT request_id, scope, status, expires_at, requested_at
               FROM support_access_requests WHERE tenant_id=%s AND staff_id=%s
               ORDER BY requested_at DESC LIMIT 20""",
            (cliente["tenant_id"], staff["staff_id"]))
        pedidos = [dict(linha) for linha in cur.fetchall()]
    if pedidos:
        mostrar_tabela(pedidos, esconder=["request_id"])

    activos = [p for p in pedidos if p["status"] == "Approved" and p["expires_at"]
               and p["expires_at"] > datetime.now(timezone.utc)]
    if not activos:
        st.info("Sem acesso ativo a esta organização.")
        return

    concessao = activos[0]
    st.success(f"Acesso ativo: «{concessao['scope']}» até "
               f"{concessao['expires_at']:%d/%m %H:%M}.")
    if st.button("Executar consulta autorizada", use_container_width=True):
        consulta = CONSULTAS_SUPORTE[concessao["scope"]]
        with system_transaction() as cur:
            if "%(t)s" in consulta:
                cur.execute(consulta, {"t": cliente["tenant_id"]})
            else:
                cur.execute(consulta, (cliente["tenant_id"],))
            linhas = cur.fetchall()
        audit.log_action(cliente["tenant_id"], staff["staff_id"],
                         f"SUPPORT_QUERY_EXECUTED scope={concessao['scope']} "
                         f"por={staff['email']}")
        mostrar_tabela(linhas)
        st.caption("Esta consulta foi escrita no registo de auditoria do cliente.")


# ------------------------------------------------------------ notificações

def notificacoes(staff):
    tema.cabecalho("Notificações", chapa="Alertas da frota")
    with system_transaction() as cur:
        cur.execute(
            """SELECT n.notification_id, n.tenant_id, n.severity, n.message, n.created_at,
               t.company_name FROM staff_notifications n
               LEFT JOIN tenants t ON t.tenant_id = n.tenant_id
               WHERE NOT n.acknowledged ORDER BY n.created_at DESC LIMIT 100""")
        avisos = cur.fetchall()
    if not avisos:
        st.success("Sem notificações por reconhecer.")
        return
    for aviso in avisos:
        tom = {"Critical": "mau", "Warning": "aviso", "Info": "info"}[aviso["severity"]]
        col1, col2 = st.columns([6, 1])
        with col1:
            tema.tarefa(f"<b>{aviso['company_name'] or 'Sistema'}</b> — {aviso['message']} "
                        f"<i>({aviso['created_at']:%d/%m %H:%M})</i>", tom)
        if col2.button("Reconhecer", key=f"ack_{aviso['notification_id']}",
                       use_container_width=True):
            with system_transaction() as cur:
                cur.execute("UPDATE staff_notifications SET acknowledged=TRUE "
                            "WHERE notification_id=%s", (aviso["notification_id"],))
            st.rerun()


main()
