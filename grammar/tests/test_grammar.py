"""Tests for the service definition grammar.

External corpora are located with environment variables, so they can be
checked out next to this repository in CI:

    RR_STANDARD_ROBDEF_DIR  robotraconteur/robotraconteur_standard_robdef
    ROBOTRACONTEUR_DIR      robotraconteur/robotraconteur

Corpus tests are skipped when the variable is not set.
"""

import os
import re
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
GRAMMAR_DIR = HERE.parent
REPO_ROOT = GRAMMAR_DIR.parent
sys.path.insert(0, str(GRAMMAR_DIR))

import robdef_check  # noqa: E402

SPEC_PATH = REPO_ROOT / "draft" / "service_definition.md"

# Files in the robotraconteur repository that predate stdver 0.9 and use
# deprecated syntax (`option`, `end struct`, `end object`). The specification
# requires this syntax to be rejected, so these are expected to fail.
LEGACY_ROBOTRACONTEUR_FILES = {
    "test/robdef/com.robotraconteur.testing.TestService1.robdef",
    "test/robdef/com.robotraconteur.testing.TestService2.robdef",
    "test/extra/tcp_tls/experimental.tls_test.robdef",
    "examples/features/web_https_client/robdef/experimental.wstest.robdef",
    "RobotRaconteurCore/src/RobotRaconteurServiceIndex.robdef",
}


def _ids(paths, root):
    return [str(p.relative_to(root)) for p in paths]


# ---------------------------------------------------------------------------
# Hand-written cases
# ---------------------------------------------------------------------------

VALID = sorted((HERE / "valid").glob("*.robdef"))
INVALID = sorted((HERE / "invalid").glob("*.robdef"))


@pytest.mark.parametrize("path", VALID, ids=_ids(VALID, HERE))
def test_valid(path):
    robdef_check.check_file(path)


@pytest.mark.parametrize("path", INVALID, ids=_ids(INVALID, HERE))
def test_invalid(path):
    with pytest.raises(robdef_check.RobdefSyntaxError):
        robdef_check.check_text(path.read_text(encoding="utf-8"))


def test_windows_line_endings():
    text = (HERE / "valid" / "experimental.grammar_full.robdef").read_text()
    robdef_check.check_text(text.replace("\n", "\r\n"))


def test_mixed_line_endings_rejected():
    with pytest.raises(robdef_check.RobdefSyntaxError):
        robdef_check.check_text("service experimental.a\r\nexception E\n")


def test_error_reports_source_line():
    text = "# comment\nservice experimental.a\n\n\\\n\nstruct S\n    field void x\nend\n"
    with pytest.raises(robdef_check.RobdefSyntaxError) as e:
        robdef_check.check_text(text)
    assert e.value.line == 7


# ---------------------------------------------------------------------------
# External corpora
# ---------------------------------------------------------------------------


def _corpus(env):
    root = os.environ.get(env)
    if not root:
        return None, []
    root = Path(root).resolve()
    return root, sorted(robdef_check.iter_robdefs([root]))


STANDARD_ROOT, STANDARD_FILES = _corpus("RR_STANDARD_ROBDEF_DIR")
RR_ROOT, RR_FILES = _corpus("ROBOTRACONTEUR_DIR")


@pytest.mark.skipif(STANDARD_ROOT is None, reason="RR_STANDARD_ROBDEF_DIR not set")
@pytest.mark.parametrize(
    "path", STANDARD_FILES, ids=_ids(STANDARD_FILES, STANDARD_ROOT) if STANDARD_ROOT else []
)
def test_standard_robdef(path):
    robdef_check.check_file(path)


def _rr_params():
    params = []
    for p in RR_FILES:
        rel = p.relative_to(RR_ROOT).as_posix()
        marks = []
        if rel in LEGACY_ROBOTRACONTEUR_FILES:
            marks.append(pytest.mark.xfail(raises=robdef_check.RobdefSyntaxError, reason="deprecated syntax"))
        params.append(pytest.param(p, id=rel, marks=marks))
    return params


@pytest.mark.skipif(RR_ROOT is None, reason="ROBOTRACONTEUR_DIR not set")
@pytest.mark.parametrize("path", _rr_params())
def test_robotraconteur_robdef(path):
    robdef_check.check_file(path)


def test_corpus_not_empty():
    """Guard against a checkout path mistake silently skipping everything."""
    if STANDARD_ROOT is not None:
        assert STANDARD_FILES, f"no .robdef files under {STANDARD_ROOT}"
    if RR_ROOT is not None:
        assert RR_FILES, f"no .robdef files under {RR_ROOT}"


# ---------------------------------------------------------------------------
# Specification is in sync with the grammar file
# ---------------------------------------------------------------------------


def _normalize_ebnf(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    return [line.rstrip() for line in text.splitlines() if line.strip()]


def test_spec_matches_grammar_file():
    spec = SPEC_PATH.read_text()
    blocks = re.findall(r"^```ebnf\n(.*?)^```", spec, flags=re.DOTALL | re.MULTILINE)
    assert blocks, "no ```ebnf blocks found in the specification"
    spec_rules = _normalize_ebnf("\n".join(blocks))
    file_rules = _normalize_ebnf(robdef_check.GRAMMAR_PATH.read_text())
    assert spec_rules == file_rules, (
        "the ```ebnf blocks in draft/service_definition.md must contain exactly the rules in "
        "grammar/service_definition.ebnf, in the same order"
    )
