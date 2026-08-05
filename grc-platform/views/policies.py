"""Gestão de Políticas (Domínio 15): autoria, aprovação, atestações e
excepções com prazo.

A regra que dá sentido ao módulo: uma excepção sem data de fim é uma
política revogada com outro nome. Por isso o prazo é obrigatório no
esquema, não apenas recomendado no formulário.
"""

import json
from datetime import date, timedelta
from pathlib import Path

import streamlit as st

from database.connection import tenant_transaction
from services.whistleblowing import (
    cobertura_de_atestacao,
    excecao_expirada,
    revisao_em_atraso,
)
from utils import audit
from utils.tabelas import mostrar_tabela

CAMINHO_REFERENCIAIS = Path(__file__).resolve().parent.parent / "data" / "frameworks.json"
PERFIS_APROVADORES = {"CISO", "Org_Admin", "Compliance_Officer"}


@st.cache_data
def _referenciais() -> dict:
    with open(CAMINHO_REFERENCIAIS, encoding="utf-8") as ficheiro:
        return json.load(ficheiro)


def render():
    tenant_id = st.session_state.tenant_id
    st.title("Políticas")

    aba_lista, aba_nova, aba_atestar, aba_excecoes = st.tabs(
        ["Corpo normativo", "Redigir", "Atestações", "Excepções"]
    )
    with aba_lista:
        _lista(tenant_id)
    with aba_nova:
        _redigir(tenant_id)
    with aba_atestar:
        _atestacoes(tenant_id)
    with aba_excecoes:
        _excecoes(tenant_id)


def _lista(tenant_id):
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            SELECT policy_id, title, version, framework_reference, status,
                   published_at, review_due
            FROM policies WHERE tenant_id = %s ORDER BY status, title
            """,
            (tenant_id,),
        )
        politicas = cur.fetchall()

    if not politicas:
        st.info("Nenhuma política registada.")
        return

    atrasadas = [p for p in politicas
                 if p["status"] == "Publicada" and revisao_em_atraso(p["review_due"])]
    if atrasadas:
        st.warning(
            f"{len(atrasadas)} política(s) publicada(s) com revisão em atraso — "
            "deixaram de descrever a organização."
        )

    mostrar_tabela(politicas, esconder=["policy_id"])

    pendentes = [p for p in politicas if p["status"] == "Em_Aprovacao"]
    if pendentes and st.session_state.user_role in PERFIS_APROVADORES:
        st.subheader("Aprovação pendente")
        politica = st.selectbox("Política", pendentes,
                                format_func=lambda p: f"{p['title']} v{p['version']}")
        col1, col2 = st.columns(2)
        if col1.button("Publicar", use_container_width=True):
            with tenant_transaction(tenant_id) as cur:
                cur.execute(
                    """
                    UPDATE policies SET status = 'Publicada', approved_by = %s,
                        published_at = NOW(), review_due = %s
                    WHERE policy_id = %s
                    """,
                    (st.session_state.user_id, date.today() + timedelta(days=365),
                     politica["policy_id"]),
                )
            audit.log_action(tenant_id, st.session_state.user_id,
                             f"POLICY_PUBLISHED titulo={politica['title']} v={politica['version']}")
            st.success("Política publicada. Revisão agendada para daqui a 12 meses.")
            st.rerun()
        if col2.button("Devolver a rascunho", use_container_width=True):
            with tenant_transaction(tenant_id) as cur:
                cur.execute("UPDATE policies SET status = 'Rascunho' WHERE policy_id = %s",
                            (politica["policy_id"],))
            st.rerun()
    elif pendentes:
        st.caption(f"{len(pendentes)} política(s) aguardam aprovação de "
                   f"{', '.join(sorted(PERFIS_APROVADORES))}.")


def _redigir(tenant_id):
    referenciais = _referenciais()
    with st.form("nova_politica"):
        titulo = st.text_input("Título da política")
        versao = st.text_input("Versão", value="1.0")
        controlo = st.selectbox(
            "Controlo de referência", [None] + list(referenciais),
            format_func=lambda c: "— Nenhum —" if c is None else f"{c} — {referenciais[c]['description']}",
        )
        corpo = st.text_area("Texto da política", height=280)
        submeter = st.form_submit_button("Guardar como rascunho", use_container_width=True)

    if not submeter:
        return
    if not titulo.strip() or len(corpo.strip()) < 50:
        st.error("Indique o título e um texto com conteúdo (mínimo 50 caracteres).")
        return

    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            INSERT INTO policies (tenant_id, title, body, version,
                                  framework_reference, owner_user_id)
            VALUES (%s, %s, %s, %s, %s, %s) RETURNING policy_id
            """,
            (tenant_id, titulo.strip(), corpo.strip(), versao.strip() or "1.0",
             controlo, st.session_state.user_id),
        )
        policy_id = cur.fetchone()["policy_id"]
    audit.log_action(tenant_id, st.session_state.user_id, f"POLICY_DRAFTED titulo={titulo.strip()}")
    st.success("Rascunho guardado.")

    if st.button("Submeter a aprovação"):
        with tenant_transaction(tenant_id) as cur:
            cur.execute("UPDATE policies SET status = 'Em_Aprovacao' WHERE policy_id = %s",
                        (policy_id,))
        st.rerun()


def _atestacoes(tenant_id):
    """Cobertura de atestação por política publicada, e a atestação do
    próprio utilizador."""
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            SELECT p.policy_id, p.title, p.version, p.body,
                   COUNT(a.attestation_id) AS atestacoes
            FROM policies p
            LEFT JOIN policy_attestations a
                   ON a.policy_id = p.policy_id AND a.policy_version = p.version
            WHERE p.tenant_id = %s AND p.status = 'Publicada'
            GROUP BY p.policy_id, p.title, p.version, p.body
            ORDER BY p.title
            """,
            (tenant_id,),
        )
        publicadas = cur.fetchall()
        cur.execute(
            "SELECT COUNT(*) AS n FROM users WHERE tenant_id = %s AND is_active = TRUE "
            "AND is_emergency_account = FALSE",
            (tenant_id,),
        )
        total_utilizadores = cur.fetchone()["n"]
        cur.execute(
            "SELECT policy_id, policy_version FROM policy_attestations "
            "WHERE tenant_id = %s AND user_id = %s",
            (tenant_id, st.session_state.user_id),
        )
        minhas = {(r["policy_id"], r["policy_version"]) for r in cur.fetchall()}

    if not publicadas:
        st.info("Nenhuma política publicada para atestar.")
        return

    for politica in publicadas:
        cobertura = cobertura_de_atestacao(total_utilizadores, politica["atestacoes"])
        st.markdown(f"**{politica['title']}** v{politica['version']}")
        st.progress(min(cobertura / 100.0, 1.0),
                    text=f"Cobertura: {cobertura}% ({politica['atestacoes']}/{total_utilizadores})")
        ja_atestou = (politica["policy_id"], politica["version"]) in minhas
        with st.expander("Ler texto"):
            st.write(politica["body"])
        if ja_atestou:
            st.caption("✅ Já atestou esta versão.")
        elif st.button("Declaro ter lido e compreendido", key=f"at_{politica['policy_id']}"):
            with tenant_transaction(tenant_id) as cur:
                cur.execute(
                    """
                    INSERT INTO policy_attestations (tenant_id, policy_id, user_id, policy_version)
                    VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING
                    """,
                    (tenant_id, politica["policy_id"], st.session_state.user_id,
                     politica["version"]),
                )
            audit.log_action(tenant_id, st.session_state.user_id,
                             f"POLICY_ATTESTED titulo={politica['title']} v={politica['version']}")
            st.rerun()
        st.divider()


def _excecoes(tenant_id):
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            "SELECT policy_id, title FROM policies WHERE tenant_id = %s AND status = 'Publicada' "
            "ORDER BY title",
            (tenant_id,),
        )
        publicadas = cur.fetchall()
        cur.execute(
            """
            SELECT e.exception_id, p.title, e.justification, e.expires_at, e.status
            FROM policy_exceptions e JOIN policies p ON p.policy_id = e.policy_id
            WHERE e.tenant_id = %s ORDER BY e.expires_at
            """,
            (tenant_id,),
        )
        excecoes = cur.fetchall()

    if excecoes:
        expiradas = [e for e in excecoes
                     if e["status"] == "Aprovada" and excecao_expirada(e["expires_at"])]
        if expiradas:
            st.error(f"{len(expiradas)} excepção(ões) aprovada(s) já ultrapassaram o prazo.")
        mostrar_tabela(excecoes, esconder=["exception_id"])
    else:
        st.info("Nenhuma excepção registada.")

    if not publicadas:
        return

    with st.form("nova_excecao"):
        politica = st.selectbox("Política", publicadas, format_func=lambda p: p["title"])
        justificacao = st.text_area("Justificação")
        expira = st.date_input("Válida até", value=date.today() + timedelta(days=90))
        pedir = st.form_submit_button("Pedir excepção", use_container_width=True)

    if pedir:
        if len(justificacao.strip()) < 20:
            st.error("A justificação tem de ser substantiva.")
            return
        if expira <= date.today():
            st.error("O prazo tem de ser futuro — uma excepção sem prazo não é uma excepção.")
            return
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                INSERT INTO policy_exceptions (tenant_id, policy_id, justification,
                                               requested_by, expires_at)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (tenant_id, politica["policy_id"], justificacao.strip(),
                 st.session_state.user_id, expira),
            )
        audit.log_action(tenant_id, st.session_state.user_id,
                         f"POLICY_EXCEPTION_REQUESTED politica={politica['title']} ate={expira}")
        st.success("Excepção submetida a aprovação.")
        st.rerun()

    pendentes = [e for e in excecoes if e["status"] == "Pendente"]
    if pendentes and st.session_state.user_role in PERFIS_APROVADORES:
        st.subheader("Excepções por decidir")
        alvo = st.selectbox("Excepção", pendentes,
                            format_func=lambda e: f"{e['title']} — até {e['expires_at']}")
        col1, col2 = st.columns(2)
        for etiqueta, decisao, coluna in [("Aprovar", "Aprovada", col1),
                                          ("Recusar", "Recusada", col2)]:
            if coluna.button(etiqueta, use_container_width=True):
                with tenant_transaction(tenant_id) as cur:
                    cur.execute(
                        "UPDATE policy_exceptions SET status = %s, approved_by = %s "
                        "WHERE exception_id = %s",
                        (decisao, st.session_state.user_id, alvo["exception_id"]),
                    )
                audit.log_action(tenant_id, st.session_state.user_id,
                                 f"POLICY_EXCEPTION_{decisao.upper()} politica={alvo['title']}")
                st.rerun()
