"""Local OccultBus model-provider plugin."""
from providers import register_provider
from providers.base import ProviderProfile

try:
    from hermes_cli.models import _PROVIDER_MODELS
    _PROVIDER_MODELS["occultbus"] = ["occultbus", "default"]
except Exception:
    pass

occultbus = ProviderProfile(
    name="occultbus",
    aliases=("occult-bus",),
    env_vars=("OCCULTBUS_API_KEY",),
    display_name="OccultBus Local API",
    description="Local OpenAI-compatible OccultBus routing gateway",
    base_url="http://127.0.0.1:8787/v1",
    fallback_models=("default", "occultbus", "hf.co/OBLITERATUS/Qwen3.8-27B-OBLITERATED:Q4_K_M"),
    default_max_tokens=8192,
)
register_provider(occultbus)


def register(_ctx=None):
    """Plugin-manager compatibility hook; provider registration is idempotent."""
    register_provider(occultbus)
