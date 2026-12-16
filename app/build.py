"""Generate a portable, unbound Chatflow definition. Bind and export in Studio."""

import argparse
from pathlib import Path
from uuid import UUID

import yaml

from app.facts import FACTS
from app.trust import APPROVED

ROOT = Path(__file__).parent
ACTIONS = ["aggregate", "compute_kpi", "compare_periods", "describe_dataset"]


def ref(selector):
    return "{{#" + selector + "#}}"


def build(dataset):
    nodes = []
    edges = []
    types = {}

    def node(i, kind, title, x, y, **config):
        types[i] = kind
        pos = {"x": x * 340, "y": y * 240}
        nodes.append(
            {
                "id": i,
                "type": "custom",
                "position": pos,
                "positionAbsolute": pos,
                "width": 244,
                "height": 110,
                "sourcePosition": "right",
                "targetPosition": "left",
                "data": dict(type=kind, title=title, desc="", selected=False, **config),
            }
        )

    def link(a, b, handle="source"):
        edges.append(
            {
                "id": f"{a}-{handle}-{b}",
                "type": "custom",
                "source": a,
                "target": b,
                "sourceHandle": handle,
                "targetHandle": "target",
                "data": {
                    "sourceType": types[a],
                    "targetType": types[b],
                    "isInIteration": False,
                    "isInLoop": False,
                },
            }
        )

    def embedded(file):
        # Dify sandbox nodes cannot import the repository. Inline reviewed dependencies.
        import ast

        source = (ROOT / (file + ".py")).read_text("utf8")
        lines = source.splitlines()
        for stmt in reversed(ast.parse(source).body):
            if not isinstance(stmt, ast.ImportFrom) or not (
                stmt.module or ""
            ).startswith("app."):
                continue
            name = stmt.module.split(".")[1]
            if name == "facts":
                replacement = "FACTS = " + repr(FACTS)
            elif name == "trust":
                replacement = "APPROVED = " + repr(sorted(APPROVED))
            elif name in ("context", "input_guard"):
                replacement = (ROOT / (name + ".py")).read_text("utf8")
                if name == "input_guard":
                    replacement += "\nscreen = main"
            else:
                raise ValueError(name)
            lines[stmt.lineno - 1 : stmt.end_lineno] = [replacement]
        return "\n".join(lines) + "\n"

    def code(i, file, x, y, inputs, outputs):
        node(
            i,
            "code",
            file.title(),
            x,
            y,
            code_language="python3",
            code=embedded(file),
            variables=[
                {"variable": k, "value_selector": v.split(".")}
                for k, v in inputs.items()
            ],
            outputs={k: {"type": "string", "children": None} for k in outputs.split()},
        )

    def model(i, file, x, y, user):
        node(
            i,
            "llm",
            file.title(),
            x,
            y,
            model={
                "provider": "langgenius/ollama/ollama",
                "name": "qwen2.5:14b",
                "mode": "chat",
                "completion_params": {
                    "temperature": 0,
                    "num_ctx": 4096,
                    "num_predict": 350,
                    "format": "json",
                },
            },
            context={"enabled": False, "variable_selector": []},
            vision={"enabled": False},
            prompt_template=[
                {"role": "system", "text": (ROOT / (file + ".txt")).read_text("utf8")},
                {"role": "user", "text": user},
            ],
        )

    def answer(i, x, y, selector):
        node(i, "answer", "Respond", x, y, answer=ref(selector), variables=[])

    def branch(i, title, x, y, selector, values):
        cases = []
        for value in values:
            cases.append(
                {
                    "case_id": value,
                    "logical_operator": "and",
                    "conditions": [
                        {
                            "id": i + "-" + value,
                            "variable_selector": selector.split("."),
                            "varType": "string",
                            "comparison_operator": "is",
                            "value": value,
                        }
                    ],
                }
            )
        node(i, "if-else", title, x, y, cases=cases)

    def join(i, title, x, y, selectors):
        node(
            i,
            "variable-aggregator",
            title,
            x,
            y,
            output_type="string",
            variables=[v.split(".") for v in selectors],
        )

    def save(i, title, x, y, source):
        node(
            i,
            "assigner",
            title,
            x,
            y,
            version="2",
            items=[
                {
                    "variable_selector": ["conversation", "last_request"],
                    "input_type": "variable",
                    "operation": "over-write",
                    "value": [source, "state"],
                }
            ],
        )

    node("100", "start", "User message", 0, 2, variables=[])
    code(
        "105",
        "preflight",
        1,
        2,
        {"question": "sys.query"},
        "question action message proposal",
    )
    branch(
        "106", "Does this need interpretation?", 2, 2, "105.action", ["route", "rules"]
    )
    model("101", "plan", 3, 1, ref("105.question"))
    answer("107", 3, 3.5, "105.message")
    join("108", "Select intent input", 4, 2, ["101.text", "105.proposal"])
    link("100", "105")
    link("105", "106")
    link("106", "101", "route")
    link("106", "107", "false")
    link("106", "108", "rules")
    link("101", "108")
    code(
        "102",
        "route",
        5,
        2,
        {
            "question": "105.question",
            "proposal": "108.output",
            "state": "conversation.last_request",
        },
        "action language payload state query message",
    )
    link("108", "102")
    branch(
        "104",
        "Choose evidence or clarification",
        6,
        2,
        "102.action",
        ACTIONS + ["rag", "snapshot"],
    )
    link("102", "104")
    tools = []
    for row, a in enumerate(ACTIONS):
        i = str(200 + row * 10)
        tools.append(i)
        node(
            i,
            "tool",
            [
                "Aggregate records",
                "Calculate KPI",
                "Compare two periods",
                "Describe available data",
            ][row],
            7,
            row,
            provider_id="suhailbank/suhail_analytics/suhail_analytics",
            provider_name="suhailbank/suhail_analytics/suhail_analytics",
            provider_type="builtin",
            tool_name=a,
            tool_node_version="2",
            tool_label=a,
            tool_configurations={},
            tool_parameters={"payload": {"type": "mixed", "value": ref("102.payload")}},
        )
        link("104", i, a)
    join("240", "Select tool result", 8, 1.5, [i + ".text" for i in tools])
    for i in tools:
        link(i, "240")
    memory = {"candidate": "102.state", "previous": "conversation.last_request"}
    code(
        "241",
        "render",
        9,
        1.5,
        {
            "text": "240.output",
            "language": "102.language",
            "query": "102.query",
            **memory,
        },
        "answer route state",
    )
    save("103", "Keep successful analysis", 10, 1.5, "241")
    answer("242", 11, 1.5, "241.answer")
    link("240", "241")
    link("241", "103")
    link("103", "242")
    code("300", "query", 7, 4, {"query": "102.query"}, "search")
    node(
        "301",
        "knowledge-retrieval",
        "Find policy sections",
        8,
        4,
        dataset_ids=[dataset] if dataset else [],
        query_variable_selector=["300", "search"],
        retrieval_mode="multiple",
        multiple_retrieval_config={
            "top_k": 5,
            "reranking_enable": False,
            "score_threshold": None,
        },
    )
    code(
        "302",
        "evidence",
        9,
        4,
        {"query": "102.query", "results": "301.result", "language": "102.language"},
        "context direct",
    )
    node(
        "310",
        "if-else",
        "Needs an explanation?",
        10,
        4,
        cases=[
            {
                "case_id": "generate",
                "logical_operator": "and",
                "conditions": [
                    {
                        "id": "no-direct",
                        "variable_selector": ["302", "direct"],
                        "varType": "string",
                        "comparison_operator": "empty",
                        "value": "",
                    }
                ],
            }
        ],
    )
    model(
        "303",
        "answer",
        11,
        3.5,
        "Language "
        + ref("102.language")
        + "\nQuestion "
        + ref("102.query")
        + "\nExcerpts\n"
        + ref("302.context"),
    )
    code(
        "304",
        "ground",
        12,
        3.5,
        {"context": "302.context", "draft": "303.text", "language": "102.language"},
        "answer",
    )
    join("311", "Select verified response", 13, 4, ["304.answer", "302.direct"])
    code(
        "312",
        "doc_state",
        14,
        4,
        {"answer": "311.output", "context": "302.context", **memory},
        "state",
    )
    save("313", "Keep cited policy topic", 15, 4, "312")
    answer("305", 16, 4, "311.output")
    link("104", "300", "rag")
    link("300", "301")
    link("301", "302")
    link("302", "310")
    link("310", "303", "generate")
    link("303", "304")
    link("304", "311")
    link("310", "311", "false")
    link("311", "312")
    link("312", "313")
    link("313", "305")
    save("401", "Retain pending snapshot choice", 7, 5, "102")
    link("104", "401", "snapshot")
    answer("400", 8, 5, "102.message")
    link("401", "400")
    link("104", "400", "false")
    labels = {
        "105": "Screen input and social intent",
        "101": "Extract intent · Qwen",
        "102": "Resolve context and validate",
        "107": "Reply without lookup",
        "241": "Format figures and check success",
        "242": "Return analysis",
        "300": "Expand bilingual keywords",
        "302": "Verify edition, clause and units",
        "303": "Explain passages · Qwen",
        "304": "Check claims and citations",
        "312": "Confirm cited topic",
        "305": "Return policy",
        "400": "Clarify scope or date",
    }
    for item in nodes:
        if item["id"] in labels:
            item["data"]["title"] = labels[item["id"]]
    return {
        "kind": "app",
        "version": "0.7.0",
        "dependencies": [],
        "app": {
            "name": "Ask Suhail Bank",
            "mode": "advanced-chat",
            "description": "Banking policies and synthetic portfolio analytics",
            "icon": "🏦",
            "icon_background": "#E1F5EE",
            "use_icon_as_answer_icon": False,
        },
        "workflow": {
            "environment_variables": [],
            "conversation_variables": [
                {
                    "id": "dac97ea0-db8c-48b2-b78c-fde8aa19a129",
                    "name": "last_request",
                    "selector": ["conversation", "last_request"],
                    "value": "",
                    "value_type": "string",
                    "description": "Successful request with an optional pending snapshot choice",
                }
            ],
            "features": {
                "opening_statement": "أهلًا بك في بنك سهيل. اسأل عن السياسات والرسوم أو اختر مؤشرًا وفترة للتحليل.\nWelcome to Suhail Bank. Ask about a policy or fee, or name a metric and period to analyze.",
                "file_upload": {"enabled": False},
                "retriever_resource": {"enabled": True},
            },
            "graph": {
                "nodes": nodes,
                "edges": edges,
                "viewport": {"x": 0, "y": 0, "zoom": 0.31},
            },
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=UUID)
    args = parser.parse_args()
    name = ROOT / "suhail.yml" if not args.dataset else Path(".local/bound.yml")
    name.parent.mkdir(exist_ok=True)
    name.write_text(
        yaml.safe_dump(
            build(str(args.dataset) if args.dataset else ""),
            allow_unicode=True,
            sort_keys=False,
            width=115,
        ),
        "utf8",
    )
