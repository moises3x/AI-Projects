"""One-Click Portuguese Compliance Export Engine (Domain 8).

Compiles database tables into a formatted PDF audit book in professional
Portuguese for state inspectors, using ReportLab.
"""

import io
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

from database.connection import tenant_transaction

_HEADER_BG = colors.HexColor("#1a3a5c")


def _styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="TituloPT", parent=styles["Title"], fontSize=18, spaceAfter=6))
    styles.add(ParagraphStyle(name="SecaoPT", parent=styles["Heading2"], textColor=_HEADER_BG))
    return styles


def _table(headers: list, rows: list, col_widths=None) -> Table:
    data = [headers] + rows
    table = Table(data, colWidths=col_widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), _HEADER_BG),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#eef3f8")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return table


def generate_audit_book(tenant_id, company_name: str) -> bytes:
    """Build the full compliance audit book PDF and return its bytes."""
    with tenant_transaction(tenant_id) as cur:
        cur.execute(
            """
            SELECT asset_tag, asset_name, purdue_level, location_block,
                   industrial_protocol, criticality_score
            FROM asset_inventory WHERE tenant_id = %s
            ORDER BY purdue_level, asset_tag
            """,
            (tenant_id,),
        )
        assets = cur.fetchall()

        cur.execute(
            """
            SELECT title, likelihood, impact_operational, impact_safety,
                   impact_environmental, aoa_financial_exposure, status
            FROM risk_register WHERE tenant_id = %s
            ORDER BY aoa_financial_exposure DESC
            """,
            (tenant_id,),
        )
        risks = cur.fetchall()

        cur.execute(
            """
            SELECT vendor_name, angolan_nif, compliance_score,
                   angolanizacao_percentage, assessment_status
            FROM vendor_assessments WHERE tenant_id = %s
            ORDER BY vendor_name
            """,
            (tenant_id,),
        )
        vendors = cur.fetchall()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=1.8 * cm, rightMargin=1.8 * cm, topMargin=2 * cm, bottomMargin=2 * cm,
        title="Livro de Auditoria de Conformidade",
    )
    styles = _styles()
    story = [
        Paragraph("Livro de Auditoria de Conformidade Cibernética", styles["TituloPT"]),
        Paragraph(f"Entidade Operadora: {company_name}", styles["Normal"]),
        Paragraph(
            f"Emitido em {datetime.now().strftime('%d/%m/%Y %H:%M')} — Documento preparado "
            "nos termos do Decreto Presidencial n.º 263/25 e da Lei n.º 7/17 para "
            "apresentação ao Centro Nacional de Cibersegurança.",
            styles["Normal"],
        ),
        Spacer(1, 14),
        Paragraph("1. Inventário de Ativos IT/OT", styles["SecaoPT"]),
    ]

    story.append(_table(
        ["Etiqueta", "Designação", "Nível Purdue", "Localização", "Protocolo", "Criticidade"],
        [[a["asset_tag"], a["asset_name"], a["purdue_level"], a["location_block"],
          a["industrial_protocol"], a["criticality_score"]] for a in assets]
        or [["—", "Sem ativos registados", "", "", "", ""]],
    ))
    story.append(Spacer(1, 14))

    story.append(Paragraph("2. Registo de Riscos e Exposição Financeira (AOA)", styles["SecaoPT"]))
    story.append(_table(
        ["Risco", "Prob.", "Imp. Oper.", "Imp. Seg.", "Imp. Amb.", "Exposição (Kz)", "Estado"],
        [[r["title"][:48], r["likelihood"], r["impact_operational"], r["impact_safety"],
          r["impact_environmental"], f"{float(r['aoa_financial_exposure']):,.2f}", r["status"]]
         for r in risks]
        or [["—", "", "", "", "", "Sem riscos registados", ""]],
    ))
    story.append(Spacer(1, 14))

    story.append(Paragraph("3. Avaliações de Fornecedores e Conteúdo Local", styles["SecaoPT"]))
    story.append(_table(
        ["Fornecedor", "NIF", "Pontuação", "Angolanização (%)", "Estado"],
        [[v["vendor_name"], v["angolan_nif"], f"{float(v['compliance_score']):.1f}",
          f"{float(v['angolanizacao_percentage']):.1f}", v["assessment_status"]] for v in vendors]
        or [["—", "", "", "", "Sem avaliações registadas"]],
    ))

    doc.build(story)
    return buffer.getvalue()


def generate_cnc_incident_packet(company_name: str, incident_summary: dict) -> bytes:
    """CNC Emergency Form Generator: standard incident notification packet
    with attack timeline, affected assets, and containment steps."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, title="Notificação de Incidente — CNC")
    styles = _styles()
    story = [
        Paragraph("Formulário de Notificação de Incidente Cibernético", styles["TituloPT"]),
        Paragraph("Centro Nacional de Cibersegurança (CNC) — República de Angola", styles["Normal"]),
        Spacer(1, 10),
        Paragraph(f"Entidade Notificante: {company_name}", styles["Normal"]),
        Paragraph(f"Data de Emissão: {datetime.now().strftime('%d/%m/%Y %H:%M')}", styles["Normal"]),
        Spacer(1, 12),
        Paragraph("1. Cronologia do Ataque", styles["SecaoPT"]),
        Paragraph(incident_summary.get("timeline", "N/D"), styles["Normal"]),
        Spacer(1, 10),
        Paragraph("2. Ativos Afetados", styles["SecaoPT"]),
        Paragraph(incident_summary.get("affected_assets", "N/D"), styles["Normal"]),
        Spacer(1, 10),
        Paragraph("3. Medidas de Contenção Implementadas", styles["SecaoPT"]),
        Paragraph(incident_summary.get("containment_steps", "N/D"), styles["Normal"]),
    ]
    doc.build(story)
    return buffer.getvalue()
