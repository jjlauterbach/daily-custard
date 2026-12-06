"""Tests for static flavor generation."""

import json
from datetime import datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest

from scripts import generate_flavors


@pytest.fixture
def generation(monkeypatch, tmp_path):
    """Run the generator against a temporary output file and mocked scrapers."""
    monkeypatch.setattr(
        generate_flavors, "__file__", str(tmp_path / "scripts" / "generate_flavors.py")
    )
    flavor = {
        "location_id": "test-location",
        "location": "Test Location",
        "flavor": "Vanilla",
        "date": "2026-12-05",
    }
    monkeypatch.setattr(generate_flavors, "scrape_all", lambda: [flavor.copy()])
    return tmp_path / "static" / "data" / "flavors.json", flavor


def run_at(hour, day=5):
    """Generate at a specified Central time."""
    now = datetime(2026, 12, day, hour, tzinfo=ZoneInfo("America/Chicago"))
    with patch.object(generate_flavors, "datetime") as mock_datetime:
        mock_datetime.now.return_value = now
        return generate_flavors.generate_static_json()


def test_unchanged_data_keeps_original_file_and_timestamp(generation):
    path, _ = generation
    result = run_at(8)
    original = path.read_bytes()

    assert run_at(10) == result
    assert path.read_bytes() == original
    assert json.loads(original)["generated_at"].startswith("2026-12-05T08:00:00")


def test_flavor_changes_are_published(generation):
    path, flavor = generation
    run_at(8)
    flavor["flavor"] = "Chocolate"
    run_at(10)

    output = json.loads(path.read_text())
    assert output["locations"][0]["flavors"][0]["name"] == "Chocolate"
    assert output["generated_at"].startswith("2026-12-05T10:00:00")


def test_new_day_is_published_even_if_flavors_match(generation):
    path, _ = generation
    run_at(8)
    run_at(8, day=6)

    assert json.loads(path.read_text())["generated_date"] == "2026-12-06"


def test_flavor_date_changes_are_published(generation):
    path, flavor = generation
    run_at(8)
    flavor["date"] = "2026-12-06"
    run_at(10)

    assert json.loads(path.read_text())["locations"][0]["flavors"][0]["date"] == "2026-12-06"


def test_invalid_existing_json_is_not_silently_overwritten(generation):
    path, _ = generation
    path.parent.mkdir(parents=True)
    path.write_text("invalid json")

    with pytest.raises(json.JSONDecodeError):
        run_at(8)
    assert path.read_text() == "invalid json"
