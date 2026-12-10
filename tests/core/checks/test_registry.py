"""Tests for invoiceai/core/checks/__init__.py. No API calls."""

from pathlib import Path

import yaml

from invoiceai.core.checks import CHECKS

CONFIG = Path(__file__).parents[3] / "config.yaml"


def test_every_check_in_config_exists():
    names = yaml.safe_load(CONFIG.read_text())["checks"]

    assert set(names) == set(CHECKS)


def test_every_check_has_name_and_run():
    for name, check in CHECKS.items():
        assert check.name == name
        assert callable(check().run)
