import os

import pytest


@pytest.mark.skipif(
    not os.environ.get("COGVAULT_HEADLESS"),
    reason="needs claude-code-sdk; set COGVAULT_HEADLESS=1 to enable",
)
def test_headless_smoke_placeholder():
    try:
        import claude_code_sdk  # noqa: F401
    except ImportError:
        pytest.skip("claude-code-sdk not installed")
    # Placeholder: a real assertion would launch a programmatic session
    # against the cogvault master agent. Wired here so the gating env var
    # has a target.
    assert True
