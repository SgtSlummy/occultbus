"""Verify dynamic Solomon LLM keys without static Tarot-card pairing or secret exposure."""
import json
import os
import subprocess
import urllib.request
from pathlib import Path

import tarot_router as router

ROOT = Path(__file__).resolve().parent
ENV_PATH = Path(os.environ.get("OCCULTBUS_ENV_PATH", str(ROOT / ".env")))
OUT = ROOT / "provider_verification.json"


def http_json(url, headers=None):
    request = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(request, timeout=45) as response:
        return response.status, json.load(response)


def hermes_probe(provider, model, marker):
    command = ["hermes", "--profile", "warden", "chat", "-Q", "-q", f"Reply with exactly {marker} and nothing else.", "-m", model, "--provider", provider, "--reasoning", "none", "--toolsets", "safe", "--max-turns", "2"]
    result = subprocess.run(command, text=True, capture_output=True, timeout=180, check=False)
    return result.returncode == 0 and marker in result.stdout


def main():
    keys = json.loads((ROOT / "solomons_keys.json").read_text(encoding="utf-8"))
    env = router.parse_env(ENV_PATH)
    records = []
    for handle in keys["handles"]:
        llm = handle["llm"]
        provider, model = llm["provider"], llm["model"]
        status, detail = "unverified", "no probe performed"
        try:
            if provider == "local-ollama":
                code, body = http_json("http://127.0.0.1:11434/api/tags")
                available = {item.get("name") for item in body.get("models", [])}
                status, detail = ("verified", "local model available") if code == 200 and model in available else ("unverified", "local model unavailable")
            elif provider == "nvidia" and handle["id"] == "key-nvidia-nim":
                key = env.get("NVIDIA_API_KEY", "")
                if not key:
                    status, detail = "unverified", "NVIDIA_API_KEY reference missing"
                else:
                    code, body = http_json("https://integrate.api.nvidia.com/v1/models", {"Authorization": "Bearer " + key})
                    ids = {item.get("id") for item in body.get("data", [])}
                    status, detail = ("verified", "NVIDIA catalog includes bound model") if code == 200 and model in ids else ("unverified", "bound NVIDIA model absent")
            elif provider == "openai-codex":
                status, detail = ("verified", "Codex OAuth probe passed") if hermes_probe("openai-codex", model, "SOLOMON_CODEX_OK") else ("unverified", "Codex OAuth probe failed")
            elif provider == "nous":
                status, detail = ("verified", "Nous OAuth free-model probe passed") if hermes_probe("nous", model, "SOLOMON_NOUS_OK") else ("unverified", "Nous OAuth free-model probe failed")
            elif handle.get("env_reference") and not env.get(handle["env_reference"]):
                status, detail = "unverified", f"credential reference {handle['env_reference']} is not configured"
            elif provider == "nvidia":
                status, detail = "unverified", "provider credential exists but display model needs canonical NVIDIA model-ID verification"
            else:
                status, detail = "unverified", "provider/model route needs explicit canonical verification"
        except Exception as exc:
            status, detail = "unverified", type(exc).__name__
        records.append({"key_handle": handle["id"], "provider": provider, "model": model, "tarot_llm_card": llm.get("tarot_llm_card"), "verification": status, "detail": detail})
    OUT.write_text(json.dumps({"keys": records}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    verified = sum(item["verification"] == "verified" for item in records)
    print("LLM_KEYS_TOTAL=" + str(len(records)))
    print("LLM_KEYS_VERIFIED=" + str(verified))
    print("LLM_KEYS_UNVERIFIED=" + str(len(records) - verified))
    for item in records:
        print(item["key_handle"] + "|" + item["verification"] + "|" + item["detail"])

if __name__ == "__main__":
    main()
