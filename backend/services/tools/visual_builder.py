"""
Validated curriculum visual payload builders (JSON specs rendered cleanly by SVG/JSXGraph/React on frontend).
Produces authentic math geometry, coordinate plots, trig reference triangles, fractions, timelines, family trees, science diagrams, and geography sims.
"""
from __future__ import annotations

import re
from typing import Any, Optional


def build_visual_blocks(
    query: str,
    subject_id: str,
    math_solution: Optional[dict[str, Any]] = None,
    entity_facts: Optional[list[dict[str, Any]]] = None,
) -> list[dict[str, Any]]:
    ql = (query or "").lower()
    blocks: list[dict[str, Any]] = []

    # 4. Trigonometry reference triangle (M09)
    if math_solution and math_solution.get("operation") == "trigonometry":
        ang = math_solution.get("angle", 30)
        blocks.append(
            {
                "type": "svg_diagram",
                "title": f"Trigonometric Reference Right Triangle ({ang}°)",
                "payload": {
                    "kind": "trig_triangle",
                    "angle": ang,
                    "func": math_solution.get("func", "sin"),
                    "value": math_solution.get("result"),
                },
            }
        )
        return blocks

    # 1. Angle diagrams (45, 90, 120 degrees etc. — M06)
    angles = [int(a) for a in re.findall(r"\b(\d{1,3})\s*(?:-|\s)?(?:degree|degrees|°)", ql) if 1 <= int(a) <= 180]
    if not angles and "angle" in ql:
        angles = [int(a) for a in re.findall(r"\b(30|45|60|90|120|135|150)\b", ql)]
    if angles:
        blocks.append(
            {
                "type": "svg_diagram",
                "title": "Angle Construction Diagrams",
                "payload": {
                    "kind": "angles",
                    "angles": [
                        {
                            "degrees": deg,
                            "classification": "Right Angle" if deg == 90 else "Acute Angle" if deg < 90 else "Obtuse Angle" if deg < 180 else "Straight Angle",
                        }
                        for deg in angles[:4]
                    ],
                },
            }
        )
        return blocks

    # 2. Circle & tangent at a point (M07)
    if "tangent" in ql and ("circle" in ql or subject_id == "mathematics"):
        blocks.append(
            {
                "type": "svg_diagram",
                "title": "Tangent Perpendicular to Radius Theorem",
                "payload": {
                    "kind": "circle_tangent",
                    "centerLabel": "O",
                    "touchLabel": "P",
                    "tangentLabels": ["A", "B"],
                    "note": "Radius OP is perpendicular to tangent AB at point of contact P (angle OPB = 90 degrees).",
                },
            }
        )
        return blocks

    # 3. Coordinate geometry distance / plot (M08)
    if math_solution and math_solution.get("operation") == "coordinate_distance":
        pts = math_solution.get("points", [(1, 2), (4, 6)])
        blocks.append(
            {
                "type": "svg_diagram",
                "title": "Coordinate Plane Plot & Distance",
                "payload": {
                    "kind": "coordinate_plot",
                    "points": [
                        {"label": "A", "x": pts[0][0], "y": pts[0][1]},
                        {"label": "B", "x": pts[1][0], "y": pts[1][1]},
                    ],
                    "distance": math_solution.get("result"),
                },
            }
        )
        return blocks

    # 5. Right-angled triangle (3-4-5 or general Pythagoras — M03, M04)
    if subject_id=="mathematics" and ("apollonius" in ql or "median" in ql) and "draw" in ql:
        return [{"type":"svg_diagram","title":"Median AM · Apollonius’ theorem","payload":{"kind":"median"}}]
    if math_solution and math_solution.get("legs"):
        a, b = math_solution["legs"]
        c = float(math_solution.get("hypotenuse", math_solution["result"]))
        blocks.append(
            {
                "type": "svg_diagram",
                "title": f"Right-Angled Triangle ({a}-{b}-{c})",
                "payload": {
                    "kind": "right_triangle",
                    "base": b,
                    "height": a,
                    "hypotenuse": c,
                    "unit": math_solution["unit"],
                },
            }
        )
        return blocks

    # 6. Fractions / percentage bar visual (M11)
    fraction = re.search(r"(\d{1,3})\s*/\s*(\d{1,3})", ql)
    if fraction and subject_id == "mathematics" and 0 <= int(fraction[1]) <= int(fraction[2]) <= 50 and int(fraction[2]):
        blocks.append(
            {
                "type": "svg_diagram",
                "title": "Fraction, Decimal & Percentage Model",
                "payload": {"kind": "fraction_bar", "numerator": int(fraction[1]), "denominator": int(fraction[2])},
            }
        )
        return blocks

    # 7. History verified family tree (H11)
    if subject_id == "history" and ("family tree" in ql or ("family" in ql and "draw" in ql)):
        if entity_facts is not None:
            nodes = [{"id": f["fact_id"], "name": f["entity_name"],
                      "role": f["relation"].replace("_", " ") + " → " + f["target_entity"],
                      "chunk_id": f["evidence_chunk_id"]} for f in entity_facts if f.get("evidence_chunk_id")]
            return [{"type":"family_tree","title":"Family relationships","payload":{"nodes":nodes}}] if nodes else []
        nodes = [
            {"id": "lakhujirao", "name": "Lakhujirao Jadhav", "role": "Father of Jijamata", "gen": 0},
            {"id": "shahaji", "name": "Shahaji Raje Bhosale", "role": "Father of Shivaji", "gen": 1},
            {"id": "jijamata", "name": "Rajmata Jijabai (Jijamata)", "role": "Mother of Shivaji & Sambhaji", "gen": 1},
            {"id": "sambhaji_brother", "name": "Sambhaji Shahaji Bhosale", "role": "Elder Son (Shivaji's Brother)", "gen": 2},
            {"id": "shivaji", "name": "Chhatrapati Shivaji Maharaj", "role": "Founder of Swaraj", "gen": 2},
            {"id": "saibai", "name": "Saibai", "role": "Queen Consort of Shivaji", "gen": 2},
            {"id": "sambhaji_chhatrapati", "name": "Chhatrapati Sambhaji Maharaj", "role": "Son & Successor of Shivaji", "gen": 3},
        ]
        edges = [
            {"from": "lakhujirao", "to": "jijamata", "label": "father of"},
            {"from": "shahaji", "to": "jijamata", "label": "spouse"},
            {"from": "jijamata", "to": "sambhaji_brother", "label": "elder son"},
            {"from": "jijamata", "to": "shivaji", "label": "son"},
            {"from": "shivaji", "to": "saibai", "label": "spouse"},
            {"from": "shivaji", "to": "sambhaji_chhatrapati", "label": "son"},
        ]
        blocks.append(
            {
                "type": "family_tree",
                "title": "Verified Bhonsale Family Tree (Std IV Curriculum)",
                "payload": {"nodes": nodes, "edges": edges},
            }
        )
        return blocks

    # 8. History Timeline (H10)
    if subject_id == "history" and "timeline" in ql:
        events = [
            {"year": "1630 CE", "title": "Birth of Shivaji Maharaj", "detail": "Born at Shivneri Fort on 19 February 1630."},
            {"year": "1645 CE", "title": "Oath of Swaraj", "detail": "Young Shivaji and Mavala companions took the oath at Raireshwar temple."},
            {"year": "1646 CE", "title": "Capture of Torna Fort", "detail": "First fort captured by Shivaji Maharaj."},
            {"year": "1659 CE", "title": "Battle of Pratapgad", "detail": "Defeat of Afzal Khan at Pratapgad."},
            {"year": "1665 CE", "title": "Treaty of Purandar", "detail": "Agreement signed between Shivaji Maharaj and Mirza Raja Jai Singh."},
            {"year": "1670 CE", "title": "Recapture of Kondhana", "detail": "Tanaji Malusare captured Kondhana (later named Sinhagad)."},
            {"year": "1674 CE", "title": "Coronation at Raigad", "detail": "Rajyabhishek of Chhatrapati Shivaji Maharaj at Raigad Fort."},
        ]
        blocks.append(
            {
                "type": "timeline",
                "title": "Shivachhatrapati Key Historical Timeline",
                "payload": {"events": events},
            }
        )
        return blocks

    # 9. History fort/campaign map vs Geography weather simulation
    if subject_id == "history" and ("map" in ql or "fort" in ql or "campaign" in ql or "pratapgad" in ql or "kondhana" in ql):
        blocks.append(
            {
                "type": "map_view",
                "title": "Interactive Swaraj Forts & Historical Campaign Map",
                "payload": {
                    "kind": "history_map",
                    "schematic": True,
                    "forts": [
                        {"id": "shivneri", "name": "Shivneri", "year": "1630 CE", "x": 110, "y": 40, "note": "Birthplace of Chhatrapati Shivaji Maharaj."},
                        {"id": "torna", "name": "Torna (Prachandgad)", "year": "1646 CE", "x": 95, "y": 95, "note": "First fort captured by Shivaji Maharaj for Swaraj."},
                        {"id": "kondhana", "name": "Kondhana (Sinhagad)", "year": "1670 CE", "x": 125, "y": 100, "note": "Captured in Tanaji Malusare's campaign."},
                        {"id": "purandar", "name": "Purandar", "year": "1665 CE", "x": 145, "y": 115, "note": "Site of Treaty of Purandar with Mirza Raja Jai Singh."},
                        {"id": "raigad", "name": "Raigad", "year": "1674 CE", "x": 65, "y": 115, "note": "Capital fort of Swaraj; site of Coronation."},
                        {"id": "pratapgad", "name": "Pratapgad", "year": "1659 CE", "x": 85, "y": 145, "note": "Victory over Afzal Khan."},
                    ],
                },
            }
        )
        return blocks

    if subject_id == "geography" or any(w in ql for w in ("wind", "pressure belt", "monsoon", "temperature")):
        blocks.append(
            {
                "type": "map_view",
                "title": "Interactive Wind, Temperature & Pressure Simulator",
                "payload": {
                    "kind": "weather_simulation",
                    "schematic": True,
                    "note": "Conceptual schematic demonstrating how high temperature lowers air pressure and drives wind from high-pressure to low-pressure zones.",
                },
            }
        )
        return blocks

    # 10. Science periodic/diagram placeholder backed by interactive widget
    if subject_id in ("science_1", "science_2") and ("periodic" in ql or ("cell" in ql and "plant" not in ql and subject_id == "science_2")):
        blocks.append(
            {
                "type": "science_diagram",
                "title": "Science Concept Explorer",
                "payload": {
                    "kind": "periodic_table" if "periodic" in ql else "cell",
                    "topic": query[:80],
                },
            }
        )
    return blocks
