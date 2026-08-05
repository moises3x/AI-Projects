"""Canal de Denúncias — regras de negócio (Domínio 14).

Princípios que o código impõe, não que a documentação promete:

  * O código de seguimento é gerado uma vez, mostrado uma vez, e só o seu
    resumo SHA-256 fica guardado. Perdido o código, ninguém — nem o
    operador, nem nós — o recupera.
  * A identidade do denunciante só é aceite se houver chave de cifra do
    cliente disponível. Sem chave, o canal aceita apenas denúncias
    anónimas: recusar a identidade é melhor do que guardá-la em claro.
  * Os prazos são configuráveis por cliente. Os valores por omissão (7
    dias para aviso de receção, 90 para retorno) seguem a referência da
    Diretiva (UE) 2019/1937 e servem de ponto de partida, não de
    afirmação sobre o direito angolano.
"""

import os
import secrets
from datetime import date, datetime, timedelta, timezone

from services.field_encryption import decrypt_field, encrypt_field, resolve_tenant_key
from services.invites import hash_token

CATEGORIAS = [
    "Corrupção ou suborno",
    "Fraude ou apropriação indevida",
    "Conflito de interesses",
    "Segurança de pessoas ou do processo",
    "Dano ambiental",
    "Assédio ou discriminação",
    "Violação de proteção de dados",
    "Irregularidade em contratação pública",
    "Outra",
]

ESTADOS = ["Recebida", "Em_Triagem", "Em_Investigacao", "Concluida", "Arquivada"]
SEVERIDADES = ["Baixa", "Media", "Alta", "Critica"]

# Perfis autorizados a abrir casos. Deliberadamente estreito: a separação
# de funções é o que dá credibilidade ao canal.
PERFIS_AUTORIZADOS = {"Ethics_Officer", "Org_Admin"}


def gerar_codigo_acesso() -> tuple[str, str]:
    """Devolve (código legível, resumo). O código é agrupado em blocos para
    poder ser copiado à mão de um ecrã para um papel sem erros."""
    bruto = secrets.token_hex(9).upper()
    codigo = "-".join(bruto[i:i + 6] for i in range(0, 18, 6))
    return codigo, hash_token(codigo)


def gerar_referencia(agora: datetime | None = None) -> str:
    """Referência do caso, legível por humanos: DEN-2026-XXXXX."""
    agora = agora or datetime.now(timezone.utc)
    return f"DEN-{agora.year}-{secrets.randbelow(100000):05d}"


def cifra_disponivel(config_chave: dict | None = None) -> bool:
    """A identidade só pode ser aceite se houver chave do cliente."""
    try:
        resolve_tenant_key(config_chave or {"provider": os.environ.get("KEY_PROVIDER", "local")})
        return True
    except Exception:
        return False


def cifrar_identidade(identidade: str, config_chave: dict | None = None) -> str:
    chave = resolve_tenant_key(config_chave or {"provider": os.environ.get("KEY_PROVIDER", "local")})
    return encrypt_field(identidade, chave)


def decifrar_identidade(cifrado: str, config_chave: dict | None = None) -> str:
    chave = resolve_tenant_key(config_chave or {"provider": os.environ.get("KEY_PROVIDER", "local")})
    return decrypt_field(cifrado, chave)


def prazos_do_caso(recebida_em: datetime, ack_dias: int, retorno_dias: int) -> dict:
    """Datas-limite de aviso de receção e de retorno ao denunciante."""
    return {
        "limite_aviso": recebida_em + timedelta(days=ack_dias),
        "limite_retorno": recebida_em + timedelta(days=retorno_dias),
    }


def estado_dos_prazos(caso: dict, ack_dias: int, retorno_dias: int,
                      agora: datetime | None = None) -> dict:
    """Avalia se o caso está dentro do prazo, em risco ou incumprido.

    'Em risco' é o aviso útil: faltam 2 dias ou menos e ainda não houve
    aviso de receção — é aí que se evita o incumprimento, não depois.
    """
    agora = agora or datetime.now(timezone.utc)
    prazos = prazos_do_caso(caso["received_at"], ack_dias, retorno_dias)

    if caso.get("acknowledged_at"):
        aviso = "Cumprido" if caso["acknowledged_at"] <= prazos["limite_aviso"] else "Incumprido"
    elif agora > prazos["limite_aviso"]:
        aviso = "Incumprido"
    elif (prazos["limite_aviso"] - agora) <= timedelta(days=2):
        aviso = "Em risco"
    else:
        aviso = "Dentro do prazo"

    if caso.get("closed_at"):
        retorno = "Cumprido" if caso["closed_at"] <= prazos["limite_retorno"] else "Incumprido"
    elif agora > prazos["limite_retorno"]:
        retorno = "Incumprido"
    elif (prazos["limite_retorno"] - agora) <= timedelta(days=7):
        retorno = "Em risco"
    else:
        retorno = "Dentro do prazo"

    return {
        "aviso_rececao": aviso,
        "retorno": retorno,
        "limite_aviso": prazos["limite_aviso"],
        "limite_retorno": prazos["limite_retorno"],
    }


def slug_valido(slug: str) -> bool:
    """Endereço público do canal: minúsculas, dígitos e hífens."""
    if not 3 <= len(slug) <= 60:
        return False
    return all(c.isalnum() and c.isascii() and not c.isupper() or c == "-" for c in slug)


# --- Políticas (Domínio 15) --------------------------------------------

ESTADOS_POLITICA = ["Rascunho", "Em_Aprovacao", "Publicada", "Revogada"]


def cobertura_de_atestacao(total_utilizadores: int, atestacoes: int) -> float:
    if total_utilizadores == 0:
        return 0.0
    return round(atestacoes / total_utilizadores * 100.0, 1)


def excecao_expirada(expira_em: date, hoje: date | None = None) -> bool:
    return expira_em < (hoje or date.today())


def revisao_em_atraso(review_due: date | None, hoje: date | None = None) -> bool:
    """Uma política publicada sem revisão em dia é uma política que já não
    descreve a organização."""
    if review_due is None:
        return False
    return review_due < (hoje or date.today())
