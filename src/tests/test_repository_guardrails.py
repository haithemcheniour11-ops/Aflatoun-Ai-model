import json
import re
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


def test_all_github_workflow_uses_are_pinned_to_full_commit_shas():
    workflows = REPOSITORY_ROOT / ".github" / "workflows"
    uses_pattern = re.compile(r"^\s*uses:\s*(\S+)\s*$")
    sha_pattern = re.compile(r"[0-9a-f]{40}")

    for workflow in workflows.glob("*.yml"):
        for line_number, line in enumerate(
            workflow.read_text(encoding="utf-8").splitlines(), start=1
        ):
            match = uses_pattern.match(line)
            if match:
                reference = match.group(1).rsplit("@", 1)
                assert len(reference) == 2 and sha_pattern.fullmatch(reference[1]), (
                    f"{workflow.name}:{line_number} uses an unpinned action: "
                    f"{match.group(1)}"
                )


def test_checked_in_openapi_file_matches_live_fastapi_contract():
    from app import app

    contract = REPOSITORY_ROOT / "docs" / "api" / "openapi.json"
    assert json.loads(contract.read_text(encoding="utf-8")) == app.openapi()
