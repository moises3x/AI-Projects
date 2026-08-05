"""Testes da lógica do canal de denúncias e da gestão de políticas."""

from datetime import date, datetime, timedelta, timezone

import pytest

from services.invites import hash_token
from services.whistleblowing import (
    cobertura_de_atestacao,
    estado_dos_prazos,
    excecao_expirada,
    gerar_codigo_acesso,
    gerar_referencia,
    prazos_do_caso,
    revisao_em_atraso,
    slug_valido,
)

AGORA = datetime(2026, 8, 5, 12, 0, tzinfo=timezone.utc)


# --- Código de seguimento -------------------------------------------------

def test_codigo_agrupado_e_verificavel():
    codigo, resumo = gerar_codigo_acesso()
    assert len(codigo) == 20 and codigo.count("-") == 2  # XXXXXX-XXXXXX-XXXXXX
    assert hash_token(codigo) == resumo


def test_codigos_sao_unicos():
    assert gerar_codigo_acesso()[0] != gerar_codigo_acesso()[0]


def test_codigo_nao_derivavel_do_resumo():
    codigo, resumo = gerar_codigo_acesso()
    assert codigo not in resumo and len(resumo) == 64


def test_referencia_legivel():
    referencia = gerar_referencia(AGORA)
    assert referencia.startswith("DEN-2026-") and len(referencia) == 14


# --- Prazos ----------------------------------------------------------------

def test_prazos_calculados_desde_a_submissao():
    prazos = prazos_do_caso(AGORA, ack_dias=7, retorno_dias=90)
    assert prazos["limite_aviso"] == AGORA + timedelta(days=7)
    assert prazos["limite_retorno"] == AGORA + timedelta(days=90)


def test_aviso_dentro_do_prazo():
    caso = {"received_at": AGORA, "acknowledged_at": None, "closed_at": None}
    estado = estado_dos_prazos(caso, 7, 90, agora=AGORA + timedelta(days=1))
    assert estado["aviso_rececao"] == "Dentro do prazo"


def test_aviso_em_risco_a_dois_dias_do_limite():
    caso = {"received_at": AGORA, "acknowledged_at": None, "closed_at": None}
    estado = estado_dos_prazos(caso, 7, 90, agora=AGORA + timedelta(days=5, hours=1))
    assert estado["aviso_rececao"] == "Em risco"


def test_aviso_incumprido_apos_o_limite():
    caso = {"received_at": AGORA, "acknowledged_at": None, "closed_at": None}
    estado = estado_dos_prazos(caso, 7, 90, agora=AGORA + timedelta(days=8))
    assert estado["aviso_rececao"] == "Incumprido"


def test_aviso_cumprido_quando_dado_a_tempo():
    caso = {"received_at": AGORA, "acknowledged_at": AGORA + timedelta(days=3),
            "closed_at": None}
    estado = estado_dos_prazos(caso, 7, 90, agora=AGORA + timedelta(days=30))
    assert estado["aviso_rececao"] == "Cumprido"


def test_aviso_tardio_conta_como_incumprido():
    """Dar o aviso depois do prazo não apaga o incumprimento."""
    caso = {"received_at": AGORA, "acknowledged_at": AGORA + timedelta(days=9),
            "closed_at": None}
    estado = estado_dos_prazos(caso, 7, 90, agora=AGORA + timedelta(days=30))
    assert estado["aviso_rececao"] == "Incumprido"


def test_retorno_cumprido_ao_encerrar_a_tempo():
    caso = {"received_at": AGORA, "acknowledged_at": AGORA + timedelta(days=2),
            "closed_at": AGORA + timedelta(days=60)}
    estado = estado_dos_prazos(caso, 7, 90, agora=AGORA + timedelta(days=100))
    assert estado["retorno"] == "Cumprido"


def test_prazos_configuraveis_por_cliente():
    caso = {"received_at": AGORA, "acknowledged_at": None, "closed_at": None}
    estado = estado_dos_prazos(caso, 30, 180, agora=AGORA + timedelta(days=8))
    assert estado["aviso_rececao"] == "Dentro do prazo"


# --- Endereço do canal ------------------------------------------------------

@pytest.mark.parametrize("slug,valido", [
    ("sonangol", True), ("bloco-15", True), ("op123", True),
    ("ab", False), ("Sonangol", False), ("com espaco", False), ("x" * 61, False),
])
def test_validacao_do_slug(slug, valido):
    assert slug_valido(slug) is valido


# --- Políticas --------------------------------------------------------------

def test_cobertura_de_atestacao():
    assert cobertura_de_atestacao(40, 30) == 75.0
    assert cobertura_de_atestacao(0, 0) == 0.0


def test_excecao_expirada():
    hoje = date(2026, 8, 5)
    assert excecao_expirada(date(2026, 8, 4), hoje) is True
    assert excecao_expirada(date(2026, 8, 6), hoje) is False


def test_revisao_em_atraso():
    hoje = date(2026, 8, 5)
    assert revisao_em_atraso(date(2026, 7, 1), hoje) is True
    assert revisao_em_atraso(date(2027, 1, 1), hoje) is False
    assert revisao_em_atraso(None, hoje) is False
