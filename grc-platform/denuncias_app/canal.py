"""Canal de Denúncias — denuncias.makelaelite.com (quinta superfície).

Aplicação própria, realm próprio, sem contas de espécie alguma. Quem
denuncia entra pelo endereço público da organização, submete, e recebe um
código de uso pessoal com que pode voltar a acompanhar o caso e responder
a pedidos de esclarecimento — sem nunca se identificar, se não quiser.

    streamlit run denuncias_app/canal.py --server.port 8800
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st

from database.connection import system_transaction, tenant_transaction
from services.invites import hash_token
from services.whistleblowing import (
    CATEGORIAS,
    cifra_disponivel,
    cifrar_identidade,
    gerar_codigo_acesso,
    gerar_referencia,
)
from utils.pii_masking import mask_pii

st.set_page_config(page_title="Canal de Denúncias", page_icon="🕊️")


def organizacao_por_slug(slug: str) -> dict | None:
    with system_transaction() as cur:
        cur.execute(
            """
            SELECT tenant_id, company_name, whistleblower_ack_days
            FROM tenants
            WHERE whistleblower_channel_slug = %s AND subscription_status <> 'Suspended'
            """,
            (slug.strip().lower(),),
        )
        return cur.fetchone()


def caso_por_codigo(codigo: str) -> dict | None:
    with system_transaction() as cur:
        cur.execute(
            """
            SELECT r.report_id, r.tenant_id, r.case_reference, r.status,
                   r.received_at, r.acknowledged_at, r.outcome, t.company_name
            FROM whistleblower_reports r
            JOIN tenants t ON t.tenant_id = r.tenant_id
            WHERE r.access_code_hash = %s
            """,
            (hash_token(codigo.strip().upper()),),
        )
        return cur.fetchone()


def main():
    slug = st.query_params.get("org", "")
    organizacao = organizacao_por_slug(slug) if slug else None

    st.title("🕊️ Canal de Denúncias")
    if organizacao:
        st.caption(f"Canal de comunicação de irregularidades — **{organizacao['company_name']}**")
    else:
        st.caption("Comunicação confidencial de irregularidades")

    st.info(
        "Este canal não regista contas nem sessões. Pode denunciar de forma "
        "totalmente anónima: neste caso, o único meio de acompanhar o processo "
        "é o código que lhe será entregue no fim da submissão."
    )

    aba_nova, aba_seguir = st.tabs(["Comunicar irregularidade", "Acompanhar denúncia"])
    with aba_nova:
        _formulario(organizacao, slug)
    with aba_seguir:
        _seguimento()


def _formulario(organizacao, slug):
    if organizacao is None:
        st.warning(
            "Endereço de canal inválido ou em falta. Utilize a ligação "
            "disponibilizada pela sua organização "
            "(por exemplo, `.../?org=nome-da-organizacao`)."
        )
        return

    identidade_possivel = cifra_disponivel()

    with st.form("denuncia"):
        categoria = st.selectbox("Natureza da irregularidade", CATEGORIAS)
        instalacao = st.text_input("Instalação ou área envolvida (opcional)")
        descricao = st.text_area(
            "Descrição dos factos", height=220,
            help="Descreva o que aconteceu, quando, e quem esteve envolvido. "
                 "Evite incluir dados pessoais que não sejam indispensáveis.",
        )
        anonima = st.checkbox("Manter-me anónimo", value=True)

        identidade = ""
        if not identidade_possivel:
            st.caption(
                "Esta organização não tem cofre de chaves configurado, pelo que "
                "o canal aceita exclusivamente denúncias anónimas."
            )
        elif not anonima:
            identidade = st.text_input(
                "Nome e contacto",
                help="Guardado cifrado com a chave da organização e visível "
                     "apenas ao responsável pelo tratamento.",
            )

        submetido = st.form_submit_button("Submeter denúncia", use_container_width=True)

    if not submetido:
        return
    if len(descricao.strip()) < 40:
        st.error("Descreva os factos com algum detalhe (mínimo 40 caracteres).")
        return
    if not anonima and identidade_possivel and not identidade.strip():
        st.error("Indique o nome e contacto, ou opte por manter-se anónimo.")
        return

    codigo, resumo = gerar_codigo_acesso()
    referencia = gerar_referencia()
    manter_anonimo = anonima or not identidade_possivel
    identidade_cifrada = None if manter_anonimo else cifrar_identidade(identidade.strip())

    with tenant_transaction(organizacao["tenant_id"]) as cur:
        cur.execute(
            """
            INSERT INTO whistleblower_reports
                (tenant_id, case_reference, category, description, facility,
                 is_anonymous, reporter_identity_encrypted, access_code_hash)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (organizacao["tenant_id"], referencia, categoria,
             mask_pii(descricao.strip()), instalacao.strip() or None,
             manter_anonimo, identidade_cifrada, resumo),
        )

    st.success(f"Denúncia registada com a referência **{referencia}**.")
    st.markdown("**Guarde este código.** É a única forma de acompanhar o processo:")
    st.code(codigo)
    st.warning(
        "O código é apresentado apenas agora. A organização guarda somente um "
        "resumo criptográfico — se o perder, ninguém o consegue recuperar."
    )
    st.caption(
        f"Receberá aviso de receção no prazo de {organizacao['whistleblower_ack_days']} "
        "dias, consultável no separador «Acompanhar denúncia»."
    )


def _seguimento():
    codigo = st.text_input("Código da denúncia", placeholder="XXXXXX-XXXXXX-XXXXXX")
    if not st.button("Consultar", use_container_width=True):
        return
    if not codigo.strip():
        st.warning("Introduza o código que recebeu na submissão.")
        return

    caso = caso_por_codigo(codigo)
    if caso is None:
        st.error("Código não reconhecido.")
        return

    st.success(f"Denúncia **{caso['case_reference']}** — {caso['company_name']}")
    col1, col2 = st.columns(2)
    col1.metric("Estado", caso["status"].replace("_", " "))
    col2.metric("Aviso de receção",
                caso["acknowledged_at"].strftime("%d/%m/%Y") if caso["acknowledged_at"] else "Pendente")

    if caso["outcome"]:
        st.markdown("**Resultado comunicado:**")
        st.info(caso["outcome"])

    with tenant_transaction(caso["tenant_id"]) as cur:
        cur.execute(
            """
            SELECT author, body, created_at FROM whistleblower_messages
            WHERE report_id = %s ORDER BY created_at
            """,
            (caso["report_id"],),
        )
        mensagens = cur.fetchall()

    st.subheader("Comunicação com o responsável")
    for mensagem in mensagens:
        quem = "Você" if mensagem["author"] == "Denunciante" else "Responsável pelo tratamento"
        st.markdown(f"**{quem}** · {mensagem['created_at']:%d/%m/%Y %H:%M}")
        st.markdown(f"> {mensagem['body']}")

    resposta = st.text_area("Acrescentar informação ou responder")
    if st.button("Enviar mensagem", use_container_width=True) and resposta.strip():
        with tenant_transaction(caso["tenant_id"]) as cur:
            cur.execute(
                """
                INSERT INTO whistleblower_messages (tenant_id, report_id, author, body)
                VALUES (%s, %s, 'Denunciante', %s)
                """,
                (caso["tenant_id"], caso["report_id"], mask_pii(resposta.strip())),
            )
        st.success("Mensagem enviada. Continua anónimo.")
        st.rerun()


main()
