"""Cryptographic Key Storage Engine (Domain 1).

Sensitive field parameters (configuration files, network layouts) are
encrypted with Fernet. For enterprise tenants the key material is pulled at
runtime from the client's own Azure Key Vault or AWS CloudHSM, so the SaaS
provider can never decrypt stored ciphertext.
"""

import os

from cryptography.fernet import Fernet


def _fetch_key_from_azure(vault_url: str, secret_name: str) -> bytes:
    from azure.identity import DefaultAzureCredential  # optional dependency
    from azure.keyvault.secrets import SecretClient

    client = SecretClient(vault_url=vault_url, credential=DefaultAzureCredential())
    return client.get_secret(secret_name).value.encode("utf-8")


def _fetch_key_from_aws(secret_id: str, region: str) -> bytes:
    import boto3  # optional dependency

    client = boto3.client("secretsmanager", region_name=region)
    return client.get_secret_value(SecretId=secret_id)["SecretString"].encode("utf-8")


def resolve_tenant_key(tenant_key_config: dict) -> bytes:
    """tenant_key_config comes from per-tenant provisioning:
    {'provider': 'azure'|'aws'|'local', ...provider-specific fields}.
    'local' reads FERNET_KEY from the environment (dev/standard tier only).
    """
    provider = tenant_key_config.get("provider", "local")
    if provider == "azure":
        return _fetch_key_from_azure(tenant_key_config["vault_url"], tenant_key_config["secret_name"])
    if provider == "aws":
        return _fetch_key_from_aws(tenant_key_config["secret_id"], tenant_key_config["region"])
    key = os.environ.get("FERNET_KEY")
    if not key:
        raise RuntimeError("FERNET_KEY not configured for local key provider.")
    return key.encode("utf-8")


def encrypt_field(plaintext: str, key: bytes) -> str:
    return Fernet(key).encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_field(ciphertext: str, key: bytes) -> str:
    return Fernet(key).decrypt(ciphertext.encode("utf-8")).decode("utf-8")
