"""Checks on the golden answer keys in datasets/golden/. No API calls."""

from pathlib import Path

import pytest

from evaluation.answer_key import load_key

GOLDEN = Path(__file__).parents[2] / "datasets" / "golden"
KEY_FILES = sorted((GOLDEN / "keys").glob("*.json"))


@pytest.mark.parametrize("path", KEY_FILES, ids=lambda path: path.name)
def test_key_loads_and_points_at_its_file(path):
    key = load_key(path)  # fails on a typo, a missing key or a badly written value

    assert path.name == f"{key.file}.json"
    assert (GOLDEN / "files" / key.file).is_file()


def test_every_file_has_a_key():
    files = {path.name for path in (GOLDEN / "files").iterdir() if path.is_file() and not path.name.startswith(".")}
    keys = {path.name.removesuffix(".json") for path in KEY_FILES}

    assert files == keys
