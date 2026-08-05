"""Testes da lógica comercial (licenças, receita, faturação, funil)."""

from datetime import date

import pytest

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

HOJE = date(2026, 8, 5)


# --- Preço acordado vs tabela ---------------------------------------------

def test_valor_negociado_prevalece_sobre_tabela():
    cliente = {"licensing_tier": "Standard", "monthly_value_usd": 2_200.0}
    assert valor_mensal(cliente) == 2_200.0


def test_sem_valor_negociado_usa_tabela():
    assert valor_mensal({"licensing_tier": "Professional"}) == PRECO_TABELA_USD["Professional"]


def test_valor_zero_cai_para_tabela():
    cliente = {"licensing_tier": "Enterprise_Deepwater", "monthly_value_usd": 0}
    assert valor_mensal(cliente) == PRECO_TABELA_USD["Enterprise_Deepwater"]


def test_escalao_desconhecido_nao_rebenta():
    assert valor_mensal({"licensing_tier": "Inexistente"}) == 0.0


# --- Receita recorrente -----------------------------------------------------

def test_mrr_soma_apenas_subscricoes_ativas():
    clientes = [
        {"licensing_tier": "Standard", "monthly_value_usd": 1_500, "subscription_status": "Active"},
        {"licensing_tier": "Professional", "monthly_value_usd": 4_800, "subscription_status": "Active"},
        {"licensing_tier": "Standard", "monthly_value_usd": 1_500, "subscription_status": "Suspended"},
    ]
    receita = receita_recorrente(clientes)
    assert receita["mrr"] == 6_300.0
    assert receita["arr"] == 75_600.0
    assert receita["clientes_ativos"] == 2


def test_suspensa_nao_conta_como_receita_mas_atraso_conta_como_risco():
    clientes = [
        {"licensing_tier": "Standard", "monthly_value_usd": 1_000, "subscription_status": "Active"},
        {"licensing_tier": "Standard", "monthly_value_usd": 3_000, "subscription_status": "Past_Due"},
    ]
    receita = receita_recorrente(clientes)
    assert receita["mrr"] == 1_000.0
    assert receita["receita_em_risco"] == 3_000.0


def test_carteira_vazia():
    receita = receita_recorrente([])
    assert receita["mrr"] == 0.0 and receita["ticket_medio"] == 0.0


# --- Estado da licença -------------------------------------------------------

@pytest.mark.parametrize("valida_ate,tom_esperado", [
    (date(2026, 8, 1), "mau"),     # expirada
    (date(2026, 8, 20), "mau"),    # < 30 dias
    (date(2026, 9, 20), "aviso"),  # < 90 dias
    (date(2027, 8, 1), "ok"),      # longe
    (None, "aviso"),               # sem termo
])
def test_estado_da_licenca(valida_ate, tom_esperado):
    _, tom = estado_da_licenca(valida_ate, HOJE)
    assert tom == tom_esperado


def test_expirada_diz_ha_quantos_dias():
    rotulo, _ = estado_da_licenca(date(2026, 8, 1), HOJE)
    assert "4 dias" in rotulo


# --- Faturação ---------------------------------------------------------------

def test_numero_de_fatura_sequencial():
    assert numero_de_fatura(7, HOJE) == "FT 2026/00007"
    assert numero_de_fatura(1234, HOJE) == "FT 2026/01234"


def test_periodo_de_um_mes():
    inicio, fim = periodo_de_faturacao(date(2026, 8, 1), 1)
    assert inicio == date(2026, 8, 1) and fim == date(2026, 8, 31)


def test_periodo_anual_atravessa_o_ano():
    inicio, fim = periodo_de_faturacao(date(2026, 8, 1), 12)
    assert fim == date(2027, 7, 31)


def test_periodo_ajusta_dia_inexistente():
    """31 de janeiro + 1 mês não pode dar 31 de fevereiro."""
    _, fim = periodo_de_faturacao(date(2026, 1, 31), 1)
    assert fim == date(2026, 2, 27)


# --- Funil comercial ----------------------------------------------------------

def test_taxa_de_conversao_sobre_decididos():
    contactos = [
        {"pipeline_stage": "Contrato_Assinado"}, {"pipeline_stage": "Contrato_Assinado"},
        {"pipeline_stage": "Perdido"}, {"pipeline_stage": "Proposta"},
    ]
    conversao = taxa_de_conversao(contactos)
    # 2 assinados / 3 decididos — o que ainda está em proposta não conta
    assert conversao["taxa"] == 66.7 and conversao["total"] == 4


def test_funil_vazio():
    assert taxa_de_conversao([])["taxa"] == 0.0


def test_funil_sem_decididos_nao_divide_por_zero():
    assert taxa_de_conversao([{"pipeline_stage": "Contacto"}])["taxa"] == 0.0


# --- Coerência escalão/limites -------------------------------------------------

def test_todos_os_escaloes_tem_preco_e_limites():
    assert set(PRECO_TABELA_USD) == set(LIMITES_POR_ESCALAO)


def test_limites_crescem_com_o_escalao():
    ordem = ["Standard", "Professional", "Enterprise_Deepwater"]
    ativos = [LIMITES_POR_ESCALAO[e]["ativos"] for e in ordem]
    precos = [PRECO_TABELA_USD[e] for e in ordem]
    assert ativos == sorted(ativos) and precos == sorted(precos)
