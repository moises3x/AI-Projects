"""Lógica comercial: preço de tabela, receita recorrente e faturação.

O escalão dá o preço de tabela, mas a venda a operadores é negociada caso
a caso — por isso `monthly_value_usd` no cliente prevalece sempre sobre a
tabela, e o valor de tabela serve só de sugestão no formulário.
"""

from datetime import date, timedelta

PRECO_TABELA_USD = {
    "Standard": 1_500.00,
    "Professional": 4_800.00,
    "Enterprise_Deepwater": 12_500.00,
}

LIMITES_POR_ESCALAO = {
    "Standard": {"ativos": 250, "utilizadores": 25},
    "Professional": {"ativos": 1_000, "utilizadores": 100},
    "Enterprise_Deepwater": {"ativos": 10_000, "utilizadores": 500},
}


def valor_mensal(cliente: dict) -> float:
    """Valor acordado; cai para o preço de tabela quando não foi negociado."""
    acordado = float(cliente.get("monthly_value_usd") or 0)
    if acordado > 0:
        return acordado
    return PRECO_TABELA_USD.get(cliente.get("licensing_tier", ""), 0.0)


def receita_recorrente(clientes: list) -> dict:
    """MRR/ARR sobre subscrições ativas. Suspensas não contam como receita —
    contá-las é a forma mais fácil de enganar quem lê o número."""
    ativos = [c for c in clientes if c.get("subscription_status") == "Active"]
    mrr = sum(valor_mensal(c) for c in ativos)
    em_risco = sum(valor_mensal(c) for c in clientes
                   if c.get("subscription_status") == "Past_Due")
    return {
        "mrr": round(mrr, 2),
        "arr": round(mrr * 12, 2),
        "clientes_ativos": len(ativos),
        "receita_em_risco": round(em_risco, 2),
        "ticket_medio": round(mrr / len(ativos), 2) if ativos else 0.0,
    }


def estado_da_licenca(valida_ate, hoje: date | None = None) -> tuple[str, str]:
    """Devolve (rótulo, tom) para apresentação."""
    hoje = hoje or date.today()
    if valida_ate is None:
        return "Sem termo definido", "aviso"
    dias = (valida_ate - hoje).days
    if dias < 0:
        return f"Expirada há {abs(dias)} dias", "mau"
    if dias <= 30:
        return f"Expira em {dias} dias", "mau"
    if dias <= 90:
        return f"Expira em {dias} dias", "aviso"
    return f"Válida ({dias} dias)", "ok"


def numero_de_fatura(sequencia: int, momento: date | None = None) -> str:
    momento = momento or date.today()
    return f"FT {momento.year}/{sequencia:05d}"


def periodo_de_faturacao(inicio: date, meses: int = 1) -> tuple[date, date]:
    mes = inicio.month - 1 + meses
    ano = inicio.year + mes // 12
    mes = mes % 12 + 1
    dia = min(inicio.day, [31, 29 if ano % 4 == 0 and (ano % 100 != 0 or ano % 400 == 0)
                           else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][mes - 1])
    return inicio, date(ano, mes, dia) - timedelta(days=1)


def taxa_de_conversao(contactos: list) -> dict:
    """Funil comercial: quantos contactos chegam a contrato."""
    total = len(contactos)
    if total == 0:
        return {"total": 0, "assinados": 0, "perdidos": 0, "taxa": 0.0}
    assinados = sum(1 for c in contactos if c.get("pipeline_stage") == "Contrato_Assinado")
    perdidos = sum(1 for c in contactos if c.get("pipeline_stage") == "Perdido")
    decididos = assinados + perdidos
    return {
        "total": total, "assinados": assinados, "perdidos": perdidos,
        "taxa": round(assinados / decididos * 100, 1) if decididos else 0.0,
    }
