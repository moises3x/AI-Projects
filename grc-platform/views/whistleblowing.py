"""Tratamento de denúncias (Domínio 14) — restrito a Ethics_Officer e Org_Admin.

Cada abertura de caso e cada revelação de identidade ficam no diário
imutável do cliente. Num canal de denúncias, saber quem consultou o quê é
tão importante como o conteúdo.
"""

from datetime import datetime, timezone

import streamlit as st

from database.connection import tenant_transaction
from services.whistleblowing import (
    ESTADOS,
    SEVERIDADES,
    decifrar_identidade,
    estado_dos_prazos,
)
from utils import audit
from utils.tabelas import mostrar_tabela

CORES_PRAZO = {"Dentro do prazo": "🟢", "Em risco": "🟠",
               "Incumprido": "🔴", "Cumprido": "🟢"}


def render():
    tenant_id = st.session_state.tenant_id
    st.title("Canal de Denúncias")

    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            SELECT whistleblower_channel_slug, whistleblower_ack_days,
                   whistleblower_feedback_days
            FROM tenants WHERE tenant_id = %s
            """,
            (tenant_id,),
        )
        config = cur.fetchone()

    if not config["whistleblower_channel_slug"]:
        st.warning(
            "O endereço público do canal ainda não foi definido. Sem ele, "
            "ninguém consegue submeter denúncias."
        )
        _configurar_endereco(tenant_id)
        return

    base = st.secrets.get("PORTAL_DENUNCIAS_URL", "https://denuncias.makelaelite.com") \
        if hasattr(st, "secrets") else "https://denuncias.makelaelite.com"
    st.caption("Endereço público a divulgar a trabalhadores e contratados:")
    st.code(f"{base}/?org={config['whistleblower_channel_slug']}")

    aba_casos, aba_config = st.tabs(["Casos", "Configuração do canal"])
    with aba_casos:
        _lista_de_casos(tenant_id, config)
    with aba_config:
        _configurar_endereco(tenant_id, config)


def _configurar_endereco(tenant_id, config=None):
    with st.form("config_canal"):
        slug = st.text_input(
            "Endereço público (minúsculas, sem espaços)",
            value=(config or {}).get("whistleblower_channel_slug") or "",
        )
        col1, col2 = st.columns(2)
        ack = col1.number_input("Prazo de aviso de receção (dias)", min_value=1, max_value=60,
                                value=(config or {}).get("whistleblower_ack_days", 7))
        retorno = col2.number_input("Prazo de retorno ao denunciante (dias)", min_value=7,
                                    max_value=365,
                                    value=(config or {}).get("whistleblower_feedback_days", 90))
        st.caption(
            "Os valores por omissão seguem a referência da Diretiva (UE) 2019/1937. "
            "Ajuste-os ao enquadramento aplicável à sua organização."
        )
        guardar = st.form_submit_button("Guardar", use_container_width=True)

    if not guardar:
        return
    from services.whistleblowing import slug_valido

    if not slug_valido(slug.strip().lower()):
        st.error("Endereço inválido: use 3 a 60 caracteres, apenas minúsculas, dígitos e hífens.")
        return
    try:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                UPDATE tenants SET whistleblower_channel_slug = %s,
                    whistleblower_ack_days = %s, whistleblower_feedback_days = %s
                WHERE tenant_id = %s
                """,
                (slug.strip().lower(), ack, retorno, tenant_id),
            )
    except Exception:
        st.error("Esse endereço já está atribuído a outra organização.")
        return
    audit.log_action(tenant_id, st.session_state.user_id,
                     f"WHISTLEBLOWER_CHANNEL_CONFIGURED slug={slug.strip().lower()}")
    st.success("Canal configurado.")
    st.rerun()


def _lista_de_casos(tenant_id, config):
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            SELECT report_id, case_reference, category, facility, severity, status,
                   is_anonymous, received_at, acknowledged_at, closed_at
            FROM whistleblower_reports WHERE tenant_id = %s
            ORDER BY received_at DESC
            """,
            (tenant_id,),
        )
        casos = cur.fetchall()

    if not casos:
        st.info("Nenhuma denúncia recebida.")
        return

    # Painel de prazos: o que interessa a um responsável é o que está prestes
    # a incumprir, não a lista completa.
    prazos = {c["report_id"]: estado_dos_prazos(
        c, config["whistleblower_ack_days"], config["whistleblower_feedback_days"]) for c in casos}
    em_risco = [c for c in casos if c["status"] not in ("Concluida", "Arquivada")
                and prazos[c["report_id"]]["aviso_rececao"] in ("Em risco", "Incumprido")]
    if em_risco:
        st.error(
            f"{len(em_risco)} caso(s) com aviso de receção em risco ou já incumprido. "
            "O prazo conta desde a submissão, não desde a leitura."
        )

    abertos = [c for c in casos if c["status"] not in ("Concluida", "Arquivada")]
    col1, col2, col3 = st.columns(3)
    col1.metric("Casos abertos", len(abertos))
    col2.metric("Anónimos", sum(1 for c in casos if c["is_anonymous"]))
    col3.metric("Prazos em risco", len(em_risco))

    mostrar_tabela(casos, esconder=["report_id", "acknowledged_at", "closed_at"])

    caso = st.selectbox(
        "Abrir caso", casos,
        format_func=lambda c: f"{c['case_reference']} · {c['category']} [{c['status']}]",
    )
    if caso:
        _detalhe_do_caso(tenant_id, caso, prazos[caso["report_id"]])


def _detalhe_do_caso(tenant_id, caso, prazo):
    # A abertura de um caso é ela própria um facto auditável.
    chave_registo = f"caso_aberto_{caso['report_id']}"
    if not st.session_state.get(chave_registo):
        audit.log_action(tenant_id, st.session_state.user_id,
                         f"WHISTLEBLOWER_CASE_OPENED ref={caso['case_reference']}")
        st.session_state[chave_registo] = True

    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            SELECT description, outcome, reporter_identity_encrypted, is_anonymous
            FROM whistleblower_reports WHERE report_id = %s
            """,
            (caso["report_id"],),
        )
        detalhe = cur.fetchone()
        cur.execute(
            """
            SELECT author, body, created_at FROM whistleblower_messages
            WHERE report_id = %s ORDER BY created_at
            """,
            (caso["report_id"],),
        )
        mensagens = cur.fetchall()

    st.divider()
    st.subheader(f"{caso['case_reference']} — {caso['category']}")
    st.caption(
        f"{CORES_PRAZO.get(prazo['aviso_rececao'], '')} Aviso de receção: {prazo['aviso_rececao']} "
        f"(limite {prazo['limite_aviso']:%d/%m/%Y}) · "
        f"{CORES_PRAZO.get(prazo['retorno'], '')} Retorno: {prazo['retorno']} "
        f"(limite {prazo['limite_retorno']:%d/%m/%Y})"
    )
    st.markdown("**Factos comunicados**")
    st.info(detalhe["description"])

    if detalhe["is_anonymous"]:
        st.caption("🕊️ Denúncia anónima — não existe identidade associada.")
    else:
        if st.button("Revelar identidade do denunciante", key=f"id_{caso['report_id']}"):
            try:
                identidade = decifrar_identidade(detalhe["reporter_identity_encrypted"])
            except Exception:
                st.error("Não foi possível decifrar: chave do cliente indisponível.")
            else:
                audit.log_action(
                    tenant_id, st.session_state.user_id,
                    f"WHISTLEBLOWER_IDENTITY_REVEALED ref={caso['case_reference']}")
                st.warning(f"Identidade: {identidade}")
                st.caption("Esta consulta ficou registada no diário imutável.")

    col1, col2 = st.columns(2)
    novo_estado = col1.selectbox("Estado", ESTADOS, index=ESTADOS.index(caso["status"]),
                                 key=f"est_{caso['report_id']}")
    nova_sev = col2.selectbox("Severidade", SEVERIDADES,
                              index=SEVERIDADES.index(caso["severity"]),
                              key=f"sev_{caso['report_id']}")
    resultado = st.text_area("Resultado a comunicar ao denunciante",
                             value=detalhe["outcome"] or "", key=f"res_{caso['report_id']}")

    col3, col4 = st.columns(2)
    if col3.button("Registar aviso de receção", key=f"ack_{caso['report_id']}",
                   disabled=bool(caso["acknowledged_at"])):
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                "UPDATE whistleblower_reports SET acknowledged_at = NOW() WHERE report_id = %s",
                (caso["report_id"],),
            )
        audit.log_action(tenant_id, st.session_state.user_id,
                         f"WHISTLEBLOWER_ACKNOWLEDGED ref={caso['case_reference']}")
        st.rerun()

    if col4.button("Guardar alterações", key=f"gr_{caso['report_id']}"):
        fecha = novo_estado in ("Concluida", "Arquivada")
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                UPDATE whistleblower_reports
                SET status = %s, severity = %s, outcome = %s,
                    closed_at = CASE WHEN %s THEN COALESCE(closed_at, NOW()) ELSE NULL END
                WHERE report_id = %s
                """,
                (novo_estado, nova_sev, resultado.strip() or None, fecha, caso["report_id"]),
            )
        audit.log_action(tenant_id, st.session_state.user_id,
                         f"WHISTLEBLOWER_CASE_UPDATED ref={caso['case_reference']} estado={novo_estado}")
        st.success("Caso atualizado.")
        st.rerun()

    st.markdown("**Comunicação com o denunciante** (permanece anónimo)")
    for mensagem in mensagens:
        quem = "Denunciante" if mensagem["author"] == "Denunciante" else "Responsável"
        st.markdown(f"**{quem}** · {mensagem['created_at']:%d/%m/%Y %H:%M}")
        st.markdown(f"> {mensagem['body']}")

    pergunta = st.text_area("Pedir esclarecimento", key=f"msg_{caso['report_id']}")
    if st.button("Enviar", key=f"env_{caso['report_id']}") and pergunta.strip():
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                INSERT INTO whistleblower_messages
                    (tenant_id, report_id, author, author_user_id, body)
                VALUES (%s, %s, 'Responsavel', %s, %s)
                """,
                (tenant_id, caso["report_id"], st.session_state.user_id, pergunta.strip()),
            )
        audit.log_action(tenant_id, st.session_state.user_id,
                         f"WHISTLEBLOWER_MESSAGE_SENT ref={caso['case_reference']}")
        st.rerun()
