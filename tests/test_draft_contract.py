"""Inspect graph structure and signatures. Never run a workflow."""

import ast
from graphlib import TopologicalSorter

from app import doc_state, render
from app.build import ACTIONS, build


def test_all_branches_and_sandbox_inputs():
    graph = build("")["workflow"]["graph"]
    nodes = {n["id"]: n["data"] for n in graph["nodes"]}
    order = TopologicalSorter()
    for edge in graph["edges"]:
        order.add(edge["target"], edge["source"])
    assert set(order.static_order()) == set(nodes)
    assert {n["tool_name"] for n in nodes.values() if n["type"] == "tool"} == set(
        ACTIONS
    )
    for key, data in nodes.items():
        edges = [e for e in graph["edges"] if e["source"] == key]
        if data["type"] == "if-else":
            assert {e["sourceHandle"] for e in edges} == {
                "false",
                *(c["case_id"] for c in data["cases"]),
            }
        if data["type"] == "code":
            tree = ast.parse(data["code"])
            assert not any(
                isinstance(n, ast.ImportFrom) and (n.module or "").startswith("app")
                for n in tree.body
            )
            sig = [
                n.args
                for n in tree.body
                if isinstance(n, ast.FunctionDef) and n.name == "main"
            ][-1]
            assert {a.arg for a in sig.args} == {
                v["variable"] for v in data["variables"]
            }
    assert nodes["107"]["type"] == "answer"
    assert nodes["400"]["type"] == "answer"
    assert all(
        e["target"] == "107"
        for e in graph["edges"]
        if e["source"] == "106" and e["sourceHandle"] == "false"
    )
    assert nodes["103"]["items"][0]["value"] == ["241", "state"]


def test_failures_cannot_commit_candidate():
    for raw in ('{"ok":false,"error":{"code":"INVALID_FILTER"}}', "bad", "{}"):
        assert render.main(raw, "en", candidate="new", previous="old")["state"] == "old"
    assert doc_state.main("unsupported", "[rule]", "new", "old")["state"] == "old"
    assert doc_state.main("supported\nrule", "[rule]", "new", "old")["state"] == "new"
