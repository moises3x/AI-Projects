"""Painel Executivo — interativo e personalizado.

O que distingue este painel de uma folha de indicadores: cada número tem
um filtro por trás e leva a uma lista concreta. Um painel que só mostra
totais obriga o utilizador a ir procurar noutro lado o que fazer a seguir.
"""

from datetime import date, timedelta

import pandas as pd
import streamlit as st

from database.connection import tenant_transaction
from services.risk_engine import downtime_loss_index
from utils import tema
from utils.router import navigate_to
from utils.scoring import calculate_cspi_score, detect_compliance_drift
from utils.tabelas import mostrar_tabela, para_dataframe

JANELAS = {"7 dias": 7, "30 dias": 30, "90 dias": 90, "Tudo": 3650}
ESTADOS_ABERTOS = ("Identified", "Under_MOC_Review")


def render():
    tenant_id = st.session_state.tenant_id
    tema.cabecalho(
        "Painel Executivo",
        chapa="Postura e exposição",
        descricao="Filtre por bloco, severidade e janela temporal — os indicadores "
                  "e as listas seguem o filtro.",
    )

    filtros = _barra_de_filtros(tenant_id)
    dados = _consultar(tenant_id, filtros)

    _indicadores(dados)
    st.write("")
    aba_riscos, aba_evolucao, aba_perda, aba_ativos = st.tabs(
        ["Riscos filtrados", "Evolução da conformidade", "Perda por paragem", "Ativos por nível"]
    )
    with aba_riscos:
        _riscos(dados)
    with aba_evolucao:
        _evolucao(dados)
    with aba_perda:
        _perda()
    with aba_ativos:
        _ativos(dados)


def _barra_de_filtros(tenant_id) -> dict:
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            "SELECT DISTINCT location_block FROM asset_inventory WHERE tenant_id = %s "
            "ORDER BY location_block",
            (tenant_id,),
        )
        blocos = [linha["location_block"] for linha in cur.fetchall()]

    col1, col2, col3, col4 = st.columns([2, 2, 2, 1.4])
    seleccionados = col1.multiselect("Bloco / localização", blocos, default=blocos,
                                     placeholder="Todos")
    severidade = col2.select_slider("Severidade mínima (probabilidade × impacto)",
                                    options=[1, 5, 10, 15, 20, 25], value=1)
    janela = col3.selectbox("Janela", list(JANELAS), index=1)
    apenas_abertos = col4.toggle("Só abertos", value=True)
    return {
        "blocos": seleccionados or blocos,
        "severidade": severidade,
        "dias": JANELAS[janela],
        "abertos": apenas_abertos,
        "janela_rotulo": janela,
    }


def _consultar(tenant_id, f) -> dict:
    condicao_estado = "AND r.status IN %(abertos)s" if f["abertos"] else ""
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            f"""
            SELECT r.risk_id, r.title, r.likelihood, r.impact_operational,
                   r.impact_safety, r.impact_environmental, r.aoa_financial_exposure,
                   r.status, a.asset_tag, a.location_block, a.purdue_level,
                   r.likelihood * GREATEST(r.impact_operational, r.impact_safety,
                       r.impact_environmental) AS pontuacao
            FROM risk_register r
            LEFT JOIN asset_inventory a ON a.asset_id = r.linked_asset_id
            WHERE r.tenant_id = %(t)s
              AND (a.location_block IS NULL OR a.location_block = ANY(%(blocos)s))
              AND r.likelihood * GREATEST(r.impact_operational, r.impact_safety,
                  r.impact_environmental) >= %(sev)s
              {condicao_estado}
            ORDER BY pontuacao DESC, r.aoa_financial_exposure DESC
            """,
            {"t": tenant_id, "blocos": f["blocos"], "sev": f["severidade"],
             "abertos": ESTADOS_ABERTOS},
        )
        riscos = cur.fetchall()

        cur.execute(
            """
            SELECT snapshot_date, cspi_score FROM compliance_snapshots
            WHERE tenant_id = %s AND snapshot_date >= %s ORDER BY snapshot_date
            """,
            (tenant_id, date.today() - timedelta(days=f["dias"])),
        )
        historico = cur.fetchall()

        cur.execute(
            """
            SELECT purdue_level, COUNT(*) AS total,
                   COUNT(*) FILTER (WHERE industrial_protocol IN ('Modbus','DNP3')) AS legado
            FROM asset_inventory WHERE tenant_id = %s AND location_block = ANY(%s)
            GROUP BY purdue_level ORDER BY purdue_level
            """,
            (tenant_id, f["blocos"]),
        )
        ativos = cur.fetchall()

        cur.execute(
            """
            SELECT COUNT(*) AS total,
                   COUNT(*) FILTER (WHERE status IN ('Mitigated','Accepted_Board')) AS tratados,
                   COUNT(*) FILTER (WHERE status NOT IN ('Mitigated','Accepted_Board')
                     AND likelihood * GREATEST(impact_operational,impact_safety,
                         impact_environmental) >= 20) AS criticos
            FROM risk_register WHERE tenant_id = %s
            """,
            (tenant_id,),
        )
        globais = cur.fetchone()

    return {"riscos": riscos, "historico": historico, "ativos": ativos,
            "globais": globais, "filtros": f}


def _indicadores(d):
    riscos = d["riscos"]
    exposicao = sum(float(r["aoa_financial_exposure"]) for r in riscos)
    criticos = [r for r in riscos if r["pontuacao"] >= 20]
    scada = [r for r in riscos if r["purdue_level"] is not None and r["purdue_level"] <= 2]
    cspi = calculate_cspi_score(d["globais"]["total"], d["globais"]["tratados"],
                                d["globais"]["criticos"])
    trilho = [float(s["cspi_score"]) for s in d["historico"]]
    desvio = detect_compliance_drift(cspi, trilho)

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        tema.mosaico("Postura (CSPI)", f"{cspi:.1f}",
                     f"média 30d: {desvio['rolling_average'] or '—'}",
                     "mau" if desvio["drift_detected"] else "ok" if cspi >= 75 else "aviso")
    with col2:
        tema.mosaico("Riscos no filtro", len(riscos),
                     f"{len(criticos)} com pontuação ≥ 20",
                     "mau" if criticos else "ok")
    with col3:
        tema.mosaico("Exposição filtrada", f"{exposicao/1e6:,.1f} M Kz",
                     "soma dos riscos listados", "neutro")
    with col4:
        tema.mosaico("Em SCADA (Purdue 0-2)", len(scada),
                     "sujeitos a dupla assinatura",
                     "mau" if scada else "ok")

    if desvio["drift_detected"]:
        st.error(
            f"Desvio de conformidade anómalo: o CSPI atual ({cspi:.2f}) caiu "
            f"{desvio['drop_percent']}% face à média móvel de 30 dias "
            f"({desvio['rolling_average']})."
        )


def _riscos(d):
    riscos = d["riscos"]
    if not riscos:
        st.info("Nenhum risco corresponde ao filtro. Alargue a severidade ou a localização.")
        return

    mostrar_tabela(riscos, esconder=["risk_id", "purdue_level", "pontuacao"])

    st.markdown("**Concentração por localização**")
    frame = para_dataframe(riscos)
    frame["location_block"] = frame["location_block"].fillna("Sem ativo associado")
    agregado = (frame.groupby("location_block")["aoa_financial_exposure"]
                .sum().sort_values(ascending=False))
    st.bar_chart(agregado, x_label="Localização", y_label="Exposição (Kz)", horizontal=True)

    escolhido = st.selectbox("Inspecionar risco", riscos,
                             format_func=lambda r: f"[{r['pontuacao']}] {r['title']}")
    if escolhido:
        col1, col2, col3 = st.columns(3)
        col1.metric("Probabilidade", escolhido["likelihood"])
        col2.metric("Maior impacto", max(escolhido["impact_operational"],
                                          escolhido["impact_safety"],
                                          escolhido["impact_environmental"]))
        col3.metric("Exposição", f"{float(escolhido['aoa_financial_exposure']):,.0f} Kz")
        st.caption(f"Ativo: {escolhido['asset_tag'] or '—'} · "
                   f"Localização: {escolhido['location_block'] or '—'} · "
                   f"Estado: {escolhido['status']}")
        if st.button("Abrir no registo de riscos", use_container_width=True):
            navigate_to("RISK_REGISTER")


def _evolucao(d):
    historico = d["historico"]
    if not historico:
        st.info(f"Sem instantâneos de conformidade nos últimos "
                f"{d['filtros']['janela_rotulo'].lower()}.")
        return
    frame = para_dataframe(historico)
    frame["snapshot_date"] = pd.to_datetime(frame["snapshot_date"])
    st.line_chart(frame.set_index("snapshot_date")["cspi_score"],
                  x_label="Data", y_label="CSPI")
    col1, col2, col3 = st.columns(3)
    col1.metric("Melhor", f"{frame['cspi_score'].max():.1f}")
    col2.metric("Pior", f"{frame['cspi_score'].min():.1f}")
    col3.metric("Variação no período",
                f"{frame['cspi_score'].iloc[-1] - frame['cspi_score'].iloc[0]:+.1f}")


def _perda():
    st.caption("Preço Brent e taxa de referência do BNA atualizados por tarefa diária.")
    col1, col2 = st.columns(2)
    capacidade = col1.number_input("Capacidade diária (barris/dia)", min_value=0.0,
                                    value=150_000.0, step=5_000.0)
    horas = col2.slider("Horas de paragem", 1, 168, 24)
    resultado = downtime_loss_index(capacidade, horas)
    c1, c2, c3 = st.columns(3)
    with c1:
        tema.mosaico("Barris perdidos", f"{resultado['lost_barrels']:,.0f}", "", "neutro")
    with c2:
        tema.mosaico("Perda (USD)", f"${resultado['loss_usd']:,.0f}",
                     f"Brent ${resultado['brent_usd']:.2f}/bbl", "aviso")
    with c3:
        tema.mosaico("Perda (AOA)", f"{resultado['loss_aoa']/1e6:,.1f} M Kz",
                     f"BNA {resultado['bna_rate']:.2f} Kz/USD", "aviso")


def _ativos(d):
    ativos = d["ativos"]
    if not ativos:
        st.info("Nenhum ativo nas localizações selecionadas.")
        return
    frame = para_dataframe(ativos)
    frame["Nível"] = frame["purdue_level"].map(lambda n: f"Nível {n}")
    st.bar_chart(frame.set_index("Nível")[["total", "legado"]],
                 x_label="Nível Purdue", y_label="Ativos", stack=False)
    legado = int(frame["legado"].sum())
    if legado:
        st.warning(
            f"{legado} ativo(s) em protocolo não autenticado (Modbus/DNP3) — "
            "tráfego em texto limpo, sujeito a injeção de comandos falsos."
        )
