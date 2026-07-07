"""Protocol Threat Profiler (Domain 2).

When an asset is tagged with a legacy industrial protocol, standardized
vulnerability notes are appended to the record automatically.
"""

SUPPORTED_PROTOCOLS = ["None", "Modbus", "DNP3", "OPC-UA", "Profinet", "EtherNet/IP", "IEC 61850"]

PROTOCOL_THREAT_PROFILES = {
    "Modbus": (
        "Alerta: Protocolo não autenticado transmitido em texto limpo. "
        "Risco de injeção de comandos falsos."
    ),
    "DNP3": (
        "Alerta: Protocolo não autenticado transmitido em texto limpo. "
        "Risco de injeção de comandos falsos."
    ),
    "OPC-UA": (
        "Verificação requerida: confirmar validação criptográfica ativa dos "
        "endpoints (SecurityPolicy != None) na versão de firmware instalada."
    ),
    "Profinet": (
        "Alerta: Segmentação de rede obrigatória — tráfego em tempo real "
        "sem cifra nativa; isolar em VLAN dedicada."
    ),
    "EtherNet/IP": (
        "Alerta: CIP sem autenticação por omissão. Restringir escrita de tags "
        "a estações de engenharia autorizadas."
    ),
    "IEC 61850": (
        "Verificação requerida: mensagens GOOSE sem autenticação em perfis "
        "legados; validar suporte a IEC 62351."
    ),
}


def profile_protocol(protocol: str) -> str:
    """Return the standardized threat note for a protocol ('' when none)."""
    return PROTOCOL_THREAT_PROFILES.get(protocol, "")
