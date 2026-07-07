"""OpenRouter API Resiliency & Dynamic Model Fallback Engine (spec 1.3).

Fallback matrix: Claude 3.5 Sonnet -> GPT-4o -> Llama 3.3 70B. Every prompt
passes through the outbound scrubbing pipeline before leaving the platform.
"""

import json
import re
import time

import requests
import streamlit as st

from utils.sanitizer import sanitize_payload

FALLBACK_MODELS = [
    "anthropic/claude-3.5-sonnet",
    "openai/gpt-4o",
    "meta-llama/llama-3.3-70b-instruct",
]

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
RETRYABLE_STATUS_CODES = (429, 500, 502, 503)
REQUEST_TIMEOUT_SECONDS = 30


def execute_openrouter_call(payload: dict, attempt: int = 1) -> dict:
    current_model = FALLBACK_MODELS[min(attempt - 1, len(FALLBACK_MODELS) - 1)]
    payload["model"] = current_model

    headers = {
        "Authorization": f"Bearer {st.secrets['OPENROUTER_API_KEY']}",
        "Content-Type": "application/json",
    }

    try:
        response = requests.post(
            OPENROUTER_URL, json=payload, headers=headers, timeout=REQUEST_TIMEOUT_SECONDS
        )
        if response.status_code == 200:
            return response.json()
        elif response.status_code in RETRYABLE_STATUS_CODES and attempt < len(FALLBACK_MODELS):
            time.sleep(2 * attempt)  # Exponential backoff
            return execute_openrouter_call(payload, attempt + 1)
        else:
            raise Exception(f"OpenRouter Connection Failure: Status Code {response.status_code}")
    except requests.exceptions.RequestException:
        if attempt < len(FALLBACK_MODELS):
            return execute_openrouter_call(payload, attempt + 1)
        raise Exception("All upstream model endpoints are currently unreachable.")


def _chat(system_prompt: str, user_content: str) -> str:
    """Scrub, send, and return the assistant message text."""
    payload = {
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": sanitize_payload(user_content)},
        ],
        "temperature": 0.2,
    }
    result = execute_openrouter_call(payload)
    return result["choices"][0]["message"]["content"]


def _extract_json(text: str) -> dict:
    """Models occasionally wrap JSON in markdown fences; recover the object."""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError("AI response contained no JSON object.")
    return json.loads(match.group(0))


def generate_bilingual_policy(policy_topic: str, company_context: str) -> dict:
    """Domain 5: returns {'portuguese_policy': str, 'english_policy': str}."""
    system_prompt = (
        "You are a corporate governance policy writer for critical infrastructure "
        "operators in Angola. Respond ONLY with a flat, non-nested JSON object with "
        "exactly two string keys: 'portuguese_policy' (European Portuguese, formal "
        "register, referencing applicable Angolan frameworks such as Decreto 263/25 "
        "and Lei 22/11 where relevant) and 'english_policy' (equivalent content in "
        "professional English). No markdown, no extra keys."
    )
    text = _chat(system_prompt, f"Policy topic: {policy_topic}\nCompany context: {company_context}")
    parsed = _extract_json(text)
    return {
        "portuguese_policy": str(parsed.get("portuguese_policy", "")),
        "english_policy": str(parsed.get("english_policy", "")),
    }


def verify_configuration_evidence(control_id: str, control_description: str,
                                  configuration_text: str) -> dict:
    """Domain 12: evaluate a device configuration dump against a policy control.

    Returns {'control_id', 'status': 'PASSED'|'FAILED', 'evidence_found',
    'remediation_advice'}.
    """
    system_prompt = (
        "You are an automated compliance evidence verifier for industrial "
        "control systems. You receive a control requirement and a raw device "
        "configuration. Determine whether the configuration satisfies the "
        "control. Respond ONLY with a JSON object with keys: 'control_id', "
        "'status' ('PASSED' or 'FAILED'), 'evidence_found' (quote the exact "
        "line(s) with line numbers), 'remediation_advice' ('None required.' "
        "when passed)."
    )
    user_content = (
        f"Control ID: {control_id}\n"
        f"Control requirement: {control_description}\n"
        f"Configuration script:\n{configuration_text}"
    )
    parsed = _extract_json(_chat(system_prompt, user_content))
    parsed.setdefault("control_id", control_id)
    return parsed


def analyze_evidence_compliance(compliance_requirement: str, evidence_text: str) -> dict:
    """Domain 5 Audit Evidence Parsing: router/firewall rule dumps vs a stated
    requirement. Returns {'status': 'Compliant'|'Non-Compliant', 'explanation'}."""
    system_prompt = (
        "You are an audit evidence analyst. Compare the supplied firewall/router "
        "rules against the stated compliance requirement. Respond ONLY with a JSON "
        "object: {'status': 'Compliant' or 'Non-Compliant', 'explanation': short "
        "justification citing the relevant rules}."
    )
    user_content = f"Requirement: {compliance_requirement}\nEvidence:\n{evidence_text}"
    return _extract_json(_chat(system_prompt, user_content))


def analyze_sbom_components(components: list) -> dict:
    """Domain 7: flag known-vulnerable components from a CycloneDX SBOM.

    `components` is a list of {'name', 'version'} dicts extracted by the caller.
    """
    system_prompt = (
        "You are a supply-chain vulnerability analyst. For each software "
        "component and version supplied, flag any well-known published "
        "vulnerabilities (CVEs) affecting that version. Respond ONLY with a JSON "
        "object: {'findings': [{'component', 'version', 'known_cves': [..], "
        "'risk_note'}], 'summary': str}. If uncertain, say so in risk_note rather "
        "than inventing CVE identifiers."
    )
    return _extract_json(_chat(system_prompt, json.dumps(components, ensure_ascii=False)))


def generate_tabletop_scenario(context: str, previous_steps: list, user_choice: str = "") -> str:
    """Domain 8: OT incident tabletop simulation step generator."""
    system_prompt = (
        "You conduct OT cybersecurity tabletop exercises for oil & gas operators. "
        "Given the scenario so far and the participant's latest response, describe "
        "(in European Portuguese) the next realistic development of the incident — "
        "how the malware or attacker activity evolves across the industrial "
        "network — and end with 2-4 lettered response options. Keep each step "
        "under 200 words. Purely defensive training narrative: describe impacts "
        "and detection opportunities, never operational attack instructions."
    )
    history = "\n".join(previous_steps)
    user_content = (
        f"Scenario context: {context}\nSteps so far:\n{history}\n"
        f"Participant chose: {user_choice or 'N/A — generate the opening alert.'}"
    )
    return _chat(system_prompt, user_content)
