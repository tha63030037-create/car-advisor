# GraphRAG (11 Dec 2026): needs -> attributes -> cars -> evidence, and the chat retrieving through it
from fastapi.testclient import TestClient

from app import graphrag, matching_config as cfg
from app.main import app

client = TestClient(app)


def test_graph_has_every_need_attribute_and_car():
    s = graphrag.summary()
    assert s["node_counts"]["need"] == 7 and s["node_counts"]["attribute"] == 12
    assert s["node_counts"]["car"] >= 250
    # weights on each need's edges add up to 1, matching the scoring config
    for ls in cfg.LIFESTYLES:
        w = sum(e["weight"] for e in s["need_attribute_edges"] if e["need"] == ls)
        assert abs(w - 1) < 1e-3
    city = {e["attribute"]: e["weight"] for e in s["need_attribute_edges"] if e["need"] == "city"}
    assert round(city["energy_cost"], 2) == 0.67 and round(city["length"], 2) == 0.33


def test_retrieve_walks_from_needs_to_car_values_with_sources():
    r = graphrag.retrieve([1], ["kids"], "")
    assert {p["attribute"] for p in r["paths"]} == {"isofix", "doors", "crash"}
    assert all(p["car_id"] == 1 and p["source"] for p in r["paths"])
    ids = {s["id"] for s in r["sources"]}
    assert all(p["source"] in ids for p in r["paths"])
    assert any(s["topic"] == "price" for s in r["sources"])
    # estimated values are flagged all the way to the context text
    assert "(ค่าประมาณ)" in r["context"]


def test_question_links_to_cars_attributes_and_owner_themes():
    e = graphrag.link_entities("Toyota Yaris Ativ กินน้ำมันไหม ศูนย์บริการเป็นไง")
    assert 1 in e["cars"] and "energy_cost" in e["attributes"] and "service" in e["themes"]
    r = graphrag.retrieve([], [], "Toyota Yaris Ativ ศูนย์บริการเป็นไง")
    assert any(s["source_kind"] == "pantip" and s["url"].startswith("https://pantip.com/") for s in r["sources"])


def test_graph_endpoints():
    s = client.get("/api/v2/graph").json()
    assert len(s["need_attribute_edges"]) == 16
    r = client.get("/api/v2/graph/retrieve", params={"car_ids": "1", "needs": "city"}).json()
    assert r["paths"] and r["sources"]


def test_unknown_citations_are_dropped():
    from app.chat import _keep_known_citations
    g = {"sources": [{"id": "S1"}]}
    assert _keep_known_citations("ราคา 1 บาท [S1] และ [S9]", g) == "ราคา 1 บาท [S1] และ"
