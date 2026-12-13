"""Public, explicitly curated source snapshots used for the no-key demo."""

from copy import deepcopy
import json
from pathlib import Path

_DATA = Path(__file__).resolve().parent / "data" / "examples.json"


def _examples() -> list[dict]:
    with _DATA.open(encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, list):
        raise ValueError("The demo fixture file must contain a JSON array.")
    return data


def list_examples() -> list[dict]:
    fields = ("id", "title", "topic", "description", "tags", "source_count", "estimated_seconds")
    return [{key: deepcopy(item[key]) for key in fields} for item in _examples()]


def load_example(example_id: str) -> dict:
    for item in _examples():
        if item["id"] == example_id:
            return deepcopy(item)
    raise ValueError("Unknown demo example. Choose one of the available curated examples.")
