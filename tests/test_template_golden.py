from __future__ import annotations

from fastapi.testclient import TestClient

from src.main import app


# Golden defaults for CAD templates: deterministic outputs from the real engine.
CAD_GOLDEN = {
    "cad-enclosure": {
        "type": "enclosure",
        "status": "VALIDATED",
        "bounding_box_mm": [[-50.0, -30.0, 0.0], [50.0, 30.0, 40.0]],
        "triangle_count": 60,
    },
    "cad-l_bracket": {
        "type": "l_bracket",
        "status": "VALIDATED",
        "bounding_box_mm": [[-20.0, -10.0, 0.0], [20.0, 10.0, 40.0]],
        "triangle_count": 24,
    },
    "cad-mounting_plate": {
        "type": "mounting_plate",
        "status": "VALIDATED",
        "bounding_box_mm": [[-50.0, -30.0, 0.0], [50.0, 30.0, 5.0]],
        "triangle_count": 524,
    },
    "cad-quadcopter_frame": {
        "type": "quadcopter_frame",
        "status": "VALIDATED",
        "bounding_box_mm": [[-23.61736649163069, -23.61736649163069, -1.125], [23.617366491630687, 23.617366491630687, 1.125]],
        "triangle_count": 108,
    },
    "cad-standoff": {
        "type": "standoff",
        "status": "VALIDATED",
        "bounding_box_mm": [[-5.0, -5.0, 0.0], [5.0, 5.0, 10.0]],
        "triangle_count": 256,
    },
}


def test_cad_template_defaults_golden():
    with TestClient(app) as client:
        templates = client.get("/api/templates").json()
        cad = [t for t in templates if t["kind"] == "cad"]
        assert {t["id"] for t in cad} == set(CAD_GOLDEN.keys())
        for t in cad:
            values = {f["name"]: f["default"] for f in t["fields"]}
            resp = client.post(f"/api/templates/{t['id']}/generate", json={"values": values})
            assert resp.status_code == 200
            body = resp.json()
            assert body["success"] is True
            expected = CAD_GOLDEN[t["id"]]
            assert body["result"]["type"] == expected["type"]
            assert body["validation"]["status"] == expected["status"]
            assert body["result"]["bounding_box_mm"] == expected["bounding_box_mm"]
            assert body["result"]["triangle_count"] == expected["triangle_count"]


def test_pcb_board_templates_golden_defaults():
    with TestClient(app) as client:
        templates = client.get("/api/templates").json()
        boards = [t for t in templates if t["id"].startswith("pcb-board-")]
        assert len(boards) >= 6
        for t in boards:
            values = {f["name"]: f["default"] for f in t["fields"]}
            resp = client.post(f"/api/templates/{t['id']}/generate", json={"values": values})
            assert resp.status_code == 200
            body = resp.json()
            # Real engine result, no fake success.
            assert body["success"] is True
            assert body["result"]["board_width_mm"] == float(values["width_mm"])
            assert body["result"]["board_height_mm"] == float(values["height_mm"])
            assert body["result"]["component_count"] >= 2
            assert body["validation"]["status"] in ("VALIDATED", "FAILED", "WARNING", "VERIFIED", "GENERATED")
