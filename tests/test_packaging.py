"""Packaging metadata guards.

The first 0.1.0 tree set both the PEP 639 SPDX field
``license = "MIT"`` and the legacy ``License ::`` trove
classifier in pyproject.toml. Current setuptools refuses that
combination, so ``pip install .`` failed while the test suite
stayed green: the suite imports the source tree (see
tests/conftest.py) and never installs the package. This test
keeps the two from coexisting again; CI also installs the
package non-editable before running the suite.
"""

import re
from pathlib import Path

PYPROJECT = Path(__file__).resolve().parents[1] / "pyproject.toml"


def test_no_license_classifier_with_spdx_license():
    text = PYPROJECT.read_text(encoding="utf-8")
    has_spdx = re.search(r'^license\s*=\s*"', text, re.M) is not None
    has_classifier = "License :: OSI Approved" in text
    assert not (has_spdx and has_classifier), (
        "pyproject.toml sets an SPDX license expression AND a "
        "License classifier; setuptools rejects that combination "
        "and `pip install .` fails. Keep the SPDX field and drop "
        "the classifier."
    )


def test_dunder_version_matches_pyproject():
    # 0.1.1 shipped with pyproject at 0.1.1 but __version__ still
    # "0.1.0", so spreadgate.__version__ misreported the release.
    import spreadgate

    text = PYPROJECT.read_text(encoding="utf-8")
    declared = re.search(r'^version\s*=\s*"([^"]+)"', text, re.M)
    assert declared is not None
    assert spreadgate.__version__ == declared.group(1)
