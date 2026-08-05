"""Apresentação de tabelas em português.

O produto vende-se por falar a língua do cliente: nenhuma grelha deve
mostrar nomes de colunas da base de dados. Este módulo traduz cabeçalhos,
converte os NUMERIC do PostgreSQL (que chegam como Decimal e que o Altair
trataria como categorias de texto) para número, e formata moeda e datas.
"""

from decimal import Decimal

import pandas as pd
import streamlit as st

ROTULOS = {
    "asset_tag": "Etiqueta", "asset_name": "Designação", "purdue_level": "Nível Purdue",
    "location_block": "Localização", "industrial_protocol": "Protocolo",
    "firmware_version": "Firmware", "criticality_score": "Criticidade",
    "safety_integrity_level_sil": "SIL", "protocol_threat_notes": "Perfil de ameaça",
    "title": "Risco", "likelihood": "Probabilidade", "impact_operational": "Imp. operacional",
    "impact_safety": "Imp. segurança", "impact_environmental": "Imp. ambiental",
    "aoa_financial_exposure": "Exposição (Kz)", "status": "Estado",
    "email": "Correio eletrónico", "full_name": "Nome", "role": "Perfil",
    "is_active": "Ativo", "mfa_enabled": "MFA", "expires_at": "Expira em",
    "used_at": "Utilizado em", "created_at": "Criado em", "requested_at": "Pedido em",
    "scope": "Âmbito", "reason": "Justificação",
    "vendor_name": "Fornecedor", "angolan_nif": "NIF", "compliance_score": "Pontuação",
    "angolanizacao_percentage": "Angolanização (%)", "assessment_status": "Estado",
    "last_audit_date": "Última auditoria", "remote_access_granted": "Acesso remoto",
    "ticket_reference": "Referência", "safety_impact_evaluated": "Impacto de segurança avaliado",
    "estimated_downtime_hours": "Paragem estimada (h)", "planned_start": "Início planeado",
    "planned_end": "Fim planeado",
    "source_vendor": "Fonte", "external_asset_reference": "Referência do ativo",
    "severity_level": "Severidade", "is_processed": "Processado",
    "action_performed": "Ação registada", "timestamp": "Data e hora",
    "company_name": "Empresa", "contact_name": "Contacto", "sector": "Sector",
    "pipeline_stage": "Fase", "licensing_tier": "Escalão",
    "deployment_profile": "Implantação", "data_region": "Região de dados",
    "subscription_status": "Subscrição", "license_valid_until": "Licença válida até",
    "support_tier": "Nível de suporte", "angolan_tax_id_nif": "NIF",
    "snapshot_date": "Data", "cspi_score": "CSPI",
    "case_reference": "Referência", "category": "Natureza", "facility": "Instalação",
    "severity": "Severidade", "is_anonymous": "Anónima", "received_at": "Recebida em",
    "acknowledged_at": "Aviso de receção", "closed_at": "Encerrada em", "outcome": "Resultado",
    "version": "Versão", "framework_reference": "Controlo de referência",
    "published_at": "Publicada em", "review_due": "Revisão até",
    "justification": "Justificação", "policy_version": "Versão", "attested_at": "Atestada em",
}

COLUNAS_MOEDA = {"aoa_financial_exposure"}


def para_dataframe(linhas) -> pd.DataFrame:
    """Converte linhas do psycopg2 num DataFrame com tipos utilizáveis.

    Os NUMERIC do PostgreSQL chegam como Decimal, cujo dtype 'object' faz o
    Altair desenhá-los como categorias — o gráfico sai ilegível. Convertê-los
    para float aqui resolve na origem.
    """
    frame = pd.DataFrame([dict(linha) for linha in linhas])
    for coluna in frame.columns:
        if frame[coluna].map(lambda v: isinstance(v, Decimal)).any():
            frame[coluna] = frame[coluna].astype(float)
    return frame


def mostrar_tabela(linhas, esconder=(), **kwargs):
    """Desenha uma grelha com cabeçalhos em português e moeda formatada."""
    if not len(linhas):
        return None
    frame = linhas if isinstance(linhas, pd.DataFrame) else para_dataframe(linhas)
    frame = frame.drop(columns=[c for c in esconder if c in frame.columns])
    for coluna in COLUNAS_MOEDA & set(frame.columns):
        frame[coluna] = frame[coluna].map(lambda v: f"{float(v):,.2f}".replace(",", " "))
    frame = frame.rename(columns={c: ROTULOS.get(c, c) for c in frame.columns})
    st.dataframe(frame, use_container_width=True, hide_index=True, **kwargs)
    return frame
