from __future__ import annotations

from fastapi.testclient import TestClient

from src.engines.cad.parts import list_supported_types
from src.engines.crosscheck import library
from src.main import app


def test_templates_list_contains_all_cad_parts_and_reference_designs():
    with TestClient(app) as client:
        resp = client.get("/api/templates")
    assert resp.status_code == 200
    templates = resp.json()
    ids = {t["id"] for t in templates}

    for name in list_supported_types():
        assert f"cad-{name}" in ids
    for design in library.library_designs():
        assert f"pcb-{design['design_id']}" in ids


def test_template_fields_have_min_max_default():
    with TestClient(app) as client:
        templates = client.get("/api/templates").json()
    for t in templates:
        assert t["id"]
        assert t["kind"] in ("cad", "pcb")
        assert isinstance(t["fields"], list)
        for f in t["fields"]:
            assert f["name"]
            assert f["label"]
            assert "default" in f and f["default"] is not None
            if f.get("type") in ("number", "integer"):
                assert "min" in f and f["min"] is not None
                assert "max" in f and f["max"] is not None
            else:
                # non-numeric fields must declare allowed values
                assert f.get("allowed_values")


def test_template_generate_out_of_range_returns_422_shape():
    with TestClient(app) as client:
        resp = client.post(
            "/api/templates/cad-enclosure/generate",
            json={"values": {"length": 0, "width": 60, "height": 40, "wall_thickness": 2}},
        )
    assert resp.status_code == 422
    body = resp.json()
    assert body["field"] == "length"
    assert "allowed_range" in body
    assert body["allowed_range"]["min"] == 0
    assert body["allowed_range"]["max"] == 1000
    assert body["value_received"] == 0
    assert "min_exclusive" in body["allowed_range"]


def test_template_generate_cad_matches_execute():
    params = {"length": 100, "width": 60, "height": 40, "wall_thickness": 2}
    with TestClient(app) as client:
        via_template = client.post(
            "/api/templates/cad-enclosure/generate",
            json={"values": params},
        )
        via_execute = client.post(
            "/api/execute",
            json={"engine": "cad", "operation": "generate", "parameters": {"type": "enclosure", "parameters": params, "outputs": ["stl", "json"]}},
        )
    assert via_template.status_code == 200
    assert via_execute.status_code == 200
    t = via_template.json()
    e = via_execute.json()
    assert t["success"] is True
    assert e["success"] is True
    assert t["result"]["type"] == e["result"]["type"] == "enclosure"
    assert t["result"]["bounding_box_mm"] == e["result"]["bounding_box_mm"]
    assert t["result"]["triangle_count"] == e["result"]["triangle_count"]
    assert sorted(a["type"] for a in t["artifacts"]) == sorted(a["type"] for a in e["artifacts"])


def test_template_generate_pcb_reference():
    with TestClient(app) as client:
        templates = client.get("/api/templates").json()
        pcb = next(t for t in templates if t["id"] == "pcb-ref-esp32-i2c")
        resp = client.post(f"/api/templates/{pcb['id']}/generate", json={"values": {"width_mm": 50, "height_mm": 40}})
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["kind"] == "pcb"
    assert body["record"]["record_id"]


def test_fab_preset_blocks_bad_board():
    with TestClient(app) as client:
        # track width below JLC standard minimum should be blocked
        resp = client.post(
            "/api/templates/pcb-board-led-blinker/generate",
            json={"values": {"width_mm": 60, "height_mm": 40, "track_width_mm": 0.1, "clearance_mm": 0.2, "fab_preset": "jlc_standard"}},
        )
    assert resp.status_code == 422
    body = resp.json()
    assert body["field"] == "track_width_mm"
    assert body["allowed_range"]["min"] == 0.127
    assert body["allowed_range"]["preset"] == "jlc_standard"
    assert body["value_received"] == 0.1


def test_fab_preset_blocks_bad_clearance():
    with TestClient(app) as client:
        resp = client.post(
            "/api/templates/pcb-board-led-blinker/generate",
            json={"values": {"width_mm": 60, "height_mm": 40, "track_width_mm": 0.2, "clearance_mm": 0.1, "fab_preset": "oshpark_2layer"}},
        )
    assert resp.status_code == 422
    body = resp.json()
    assert body["field"] == "clearance_mm"
    assert body["allowed_range"]["preset"] == "oshpark_2layer"


def test_pcb_board_templates_exist_and_generate():
    with TestClient(app) as client:
        templates = client.get("/api/templates").json()
        boards = [t for t in templates if t["id"].startswith("pcb-board-")]
        assert len(boards) >= 6
        # each board template has width/height fields with bounds
        for t in boards:
            names = {f["name"] for f in t["fields"]}
            assert {"width_mm", "height_mm", "track_width_mm", "clearance_mm", "fab_preset"} <= names
            for f in t["fields"]:
                assert f["default"] is not None
                if f.get("type") in ("number", "integer"):
                    assert f["min"] is not None
                    assert f["max"] is not None
                else:
                    assert f.get("allowed_values")
        resp = client.post(
            "/api/templates/pcb-board-led-blinker/generate",
            json={"values": {"width_mm": 60, "height_mm": 40, "track_width_mm": 0.2, "clearance_mm": 0.2}},
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["result"]["board_width_mm"] == 60.0
    assert body["result"]["board_height_mm"] == 40.0
    assert isinstance(body["result"]["components"], list)
    assert body["validation"]["status"] in ("VALIDATED", "FAILED", "WARNING", "VERIFIED", "GENERATED")

