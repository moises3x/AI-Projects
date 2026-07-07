"""Industrial IT/OT Asset Catalog (Domain 2, Milestone 2).

Purdue tree enforcement (L0/L1 require an L2 supervisory parent), protocol
threat profiling, geospatial coordinates, and the license allowance gate.
All queries run inside tenant_transaction so tenant parameters stay isolated.
"""

import pandas as pd
import streamlit as st

from database.connection import tenant_transaction
from services.licensing import check_asset_allowance
from services.protocol_profiler import SUPPORTED_PROTOCOLS, profile_protocol
from utils import audit
from utils.geo import verify_onsite_audit

PURDUE_LEVELS = {
    0: "Nível 0 — Processo Físico (sensores/atuadores)",
    1: "Nível 1 — Controlo Básico (PLC/RTU)",
    2: "Nível 2 — Supervisão (SCADA/HMI)",
    3: "Nível 3 — Operações de Produção (Historians/MES)",
    4: "Nível 4 — Rede Corporativa (ERP/TI)",
    5: "Nível 5 — Rede Empresarial Externa",
}

LOCATION_BLOCKS = [
    "Bloco 0", "Bloco 14", "Bloco 15", "Bloco 17", "Bloco 18", "Bloco 32",
    "Terminal de Soyo", "Refinaria de Luanda", "Barra do Dande", "Outro",
]


def render():
    tenant_id = st.session_state.tenant_id
    st.title("Catálogo de Ativos IT/OT")

    allowance = check_asset_allowance(tenant_id)
    st.progress(
        min(allowance["current"] / max(allowance["allowance"], 1), 1.0),
        text=f"Licença {allowance['tier']}: {allowance['current']} / {allowance['allowance']} ativos",
    )

    tab_list, tab_new, tab_audit = st.tabs(["Inventário", "Registar Ativo", "Auditoria no Local"])

    with tab_list:
        _render_inventory(tenant_id)
    with tab_new:
        _render_creation_form(tenant_id, allowance)
    with tab_audit:
        _render_onsite_audit(tenant_id)


def _render_inventory(tenant_id):
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            SELECT asset_tag, asset_name, purdue_level, location_block,
                   industrial_protocol, firmware_version, criticality_score,
                   protocol_threat_notes
            FROM asset_inventory WHERE tenant_id = %s
            ORDER BY purdue_level, asset_tag
            """,
            (tenant_id,),
        )
        rows = cur.fetchall()

    if not rows:
        st.info("Nenhum ativo registado para este inquilino.")
        return

    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    flagged = [r for r in rows if r["protocol_threat_notes"]]
    if flagged:
        st.subheader("Alertas do Perfil de Protocolo")
        for row in flagged:
            st.warning(f"**{row['asset_tag']}** ({row['industrial_protocol']}): {row['protocol_threat_notes']}")


def _render_creation_form(tenant_id, allowance):
    # Asset Volume License Monitor (Domain 11): lock the form at capacity.
    if not allowance["allowed"]:
        st.error(
            f"Limite de ativos atingido ({allowance['allowance']} no escalão "
            f"{allowance['tier']}). Atualize a subscrição para registar novos ativos."
        )
        if st.button("Ir para Atualização de Conta"):
            st.session_state.current_page = "BILLING"
            st.rerun()
        return

    # L0/L1 devices must map to an L2 supervisory parent (no orphan controllers).
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            SELECT asset_id, asset_tag, asset_name FROM asset_inventory
            WHERE tenant_id = %s AND purdue_level = 2 ORDER BY asset_tag
            """,
            (tenant_id,),
        )
        supervisory_stations = cur.fetchall()

    with st.form("asset_creation_form"):
        col1, col2 = st.columns(2)
        with col1:
            asset_tag = st.text_input("Etiqueta do Ativo (ex.: 17-PLC-002)")
            asset_name = st.text_input("Designação do Ativo")
            purdue_level = st.selectbox(
                "Nível Purdue", options=list(PURDUE_LEVELS),
                format_func=lambda level: PURDUE_LEVELS[level],
            )
            parent_choice = st.selectbox(
                "Estação Supervisora (obrigatório para Níveis 0-1)",
                options=[None] + [s["asset_id"] for s in supervisory_stations],
                format_func=lambda aid: "— Nenhuma —" if aid is None else next(
                    f"{s['asset_tag']} · {s['asset_name']}"
                    for s in supervisory_stations if s["asset_id"] == aid
                ),
            )
            protocol = st.selectbox("Protocolo Industrial", SUPPORTED_PROTOCOLS)
        with col2:
            location_block = st.selectbox("Bloco / Localização", LOCATION_BLOCKS)
            latitude = st.number_input("Latitude", min_value=-90.0, max_value=90.0,
                                       value=-8.8383, format="%.7f")
            longitude = st.number_input("Longitude", min_value=-180.0, max_value=180.0,
                                        value=13.2344, format="%.7f")
            firmware_version = st.text_input("Versão de Firmware", value="1.0.0")
            sil = st.select_slider("Nível de Integridade de Segurança (SIL)", options=[0, 1, 2, 3, 4])
            criticality = st.select_slider("Criticidade", options=[1, 2, 3, 4, 5], value=3)

        submitted = st.form_submit_button("Registar Ativo", use_container_width=True)

    if not submitted:
        return

    if not asset_tag.strip() or not asset_name.strip():
        st.error("Etiqueta e designação do ativo são obrigatórias.")
        return
    if purdue_level in (0, 1) and parent_choice is None:
        st.error(
            "Controladores de Nível 0/1 não podem ficar órfãos: selecione a "
            "Estação Supervisora (Nível 2) correspondente."
        )
        return

    threat_notes = profile_protocol(protocol)

    try:
        with tenant_transaction(tenant_id) as cur:
            cur.execute(
                """
                INSERT INTO asset_inventory
                    (tenant_id, asset_tag, asset_name, purdue_level, parent_asset_id,
                     location_block, geospatial_latitude, geospatial_longitude,
                     industrial_protocol, protocol_threat_notes, firmware_version,
                     safety_integrity_level_sil, criticality_score)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (tenant_id, asset_tag.strip(), asset_name.strip(), purdue_level,
                 parent_choice, location_block, latitude, longitude, protocol,
                 threat_notes, firmware_version.strip() or "1.0.0", sil, criticality),
            )
    except Exception as exc:
        if "unique_tenant_asset_tag" in str(exc):
            st.error(f"A etiqueta '{asset_tag}' já existe neste inquilino.")
        else:
            st.error("Falha ao registar o ativo. Verifique os dados e tente novamente.")
        return

    audit.log_action(tenant_id, st.session_state.user_id, f"ASSET_CREATED tag={asset_tag.strip()}")
    st.success(f"Ativo {asset_tag} registado com sucesso.")
    if threat_notes:
        st.warning(threat_notes)


def _render_onsite_audit(tenant_id):
    """Geospatial Onsite Verification: compare the auditor's device
    coordinates against the asset record (>250 m ⇒ flagged)."""
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            SELECT asset_id, asset_tag, asset_name, geospatial_latitude, geospatial_longitude
            FROM asset_inventory WHERE tenant_id = %s ORDER BY asset_tag
            """,
            (tenant_id,),
        )
        assets = cur.fetchall()

    if not assets:
        st.info("Registe ativos antes de realizar auditorias no local.")
        return

    selected = st.selectbox(
        "Ativo a auditar", assets,
        format_func=lambda a: f"{a['asset_tag']} · {a['asset_name']}",
    )
    st.caption(
        "Num dispositivo móvel, as coordenadas são obtidas pela Geolocation API "
        "do navegador; introduza-as abaixo."
    )
    col1, col2 = st.columns(2)
    device_lat = col1.number_input("Latitude do dispositivo", min_value=-90.0, max_value=90.0,
                                   value=float(selected["geospatial_latitude"]), format="%.7f")
    device_lon = col2.number_input("Longitude do dispositivo", min_value=-180.0, max_value=180.0,
                                   value=float(selected["geospatial_longitude"]), format="%.7f")
    notes = st.text_area("Observações da auditoria")

    if st.button("Submeter Auditoria", use_container_width=True):
        check = verify_onsite_audit(
            float(selected["geospatial_latitude"]), float(selected["geospatial_longitude"]),
            device_lat, device_lon,
        )
        flag_suffix = f" flag={check['flag']}" if check["flag"] else ""
        audit.log_action(
            tenant_id, st.session_state.user_id,
            f"ASSET_AUDIT tag={selected['asset_tag']} distance_m={check['distance_meters']}"
            f"{flag_suffix} notes={notes[:200]}",
        )
        if check["verified_onsite"]:
            st.success(f"Auditoria verificada no local ({check['distance_meters']} m do ativo).")
        else:
            st.error(
                f"Auditoria Remota Não Verificada — dispositivo a "
                f"{check['distance_meters']} m do ativo (limite: 250 m). "
                "A ocorrência foi registada no diário do sistema."
            )
