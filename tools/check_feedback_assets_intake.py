"""Check both independent source histories against the verified EXT merge."""
import sys

from check_common_abi_intake import REGISTER, UPDATED, check_intake


BASE = "b06d556291883006d530590a12663059c510184e"
INPUTS = {"6", "7"}
ADDED = {
    ".github/workflows/feedback-visual-integration.yml",
    "tools/check_feedback_assets_intake.py",
    "tests_feedback_assets/exchange.py",
    "tests_feedback_assets/console.mjs",
    REGISTER + "/feedback-visual.md",
}

# The two pre-existing Markdown line breaks after RFC status and date
# trigger git diff --check. Preserve this exact blob including both breaks.
BREAKS = (("contracts/feedback/v0.1.0/RFC.md", "8458243d1ba1645e9239680d57c5de6a5d8de9bd"),)


if __name__ == "__main__":
    check_intake(
        sys.argv[1] if len(sys.argv) > 1 else "HEAD",
        base=BASE, inputs=INPUTS, added=ADDED,
        updated=UPDATED | {"tools/check_common_abi_intake.py"},
        markdown_breaks=BREAKS,
    )
