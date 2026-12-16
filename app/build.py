
import argparse
from pathlib import Path
from uuid import UUID

import yaml

from app.approved_passages import APPROVED

ROOT = Path(__file__).parent
PROMPTS = ROOT / "prompts"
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

    def code(i, file, x, y, inputs, outputs, title=None):
        # Titles are kept stable so the generated graph matches the published export.
        node(
            i,
            "code",
            title or file.title(),
            x,
            y,
            code_language="python3",
            code=(ROOT / (file + ".py"))
            .read_text("utf8")
            .replace(
                "from app.approved_passages import APPROVED",
                "APPROVED = " + repr(sorted(APPROVED)),
            ),
            variables=[
                {"variable": k, "value_selector": v.split(".")}
                for k, v in inputs.items()
            ],
            outputs={k: {"type": "string", "children": None} for k in outputs.split()},
        )

    def model(i, prompt, title, x, y, user):
        node(
            i,
            "llm",
            title,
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
                {"role": "system", "text": (PROMPTS / prompt).read_text("utf8")},
                {"role": "user", "text": user},
            ],
        )

    def answer(i, x, y, selector):
        node(i, "answer", "Respond", x, y, answer=ref(selector), variables=[])

    node("100", "start", "Question", 0, 1, variables=[])
    code("105", "input_guard", 0, 2, {"question": "sys.query"}, "question")
    model("101", "intent_extraction.txt", "Plan", 1, 1, ref("105.question"))
    code(
        "102",
        "route",
        2,
        1,
        {
            "question": "sys.query",
            "proposal": "101.text",
            "state": "conversation.last_request",
        },
        "action language payload state query message",
    )
    node(
        "103",
        "assigner",
        "Remember request",
        3,
        1,
        version="2",
        items=[
            {
                "variable_selector": ["conversation", "last_request"],
                "input_type": "variable",
                "operation": "over-write",
                "value": ["102", "state"],
            }
        ],
    )
    cases = []
    for a in ACTIONS + ["rag"]:
        cases.append(
            {
                "case_id": a,
                "logical_operator": "and",
                "conditions": [
                    {
                        "id": "is-" + a,
                        "variable_selector": ["102", "action"],
                        "varType": "string",
                        "comparison_operator": "is",
                        "value": a,
                    }
                ],
            }
        )
    node("104", "if-else", "Select evidence", 4, 1, cases=cases)
    link("100", "105")
    link("105", "101")
    for i in range(101, 104):
        link(str(i), str(i + 1))
    for row, a in enumerate(ACTIONS):
        i = str(200 + row * 10)
        j = str(int(i) + 1)
        k = str(int(i) + 2)
        node(
            i,
            "tool",
            a,
            5,
            row,
            provider_id="suhailbank/suhail_analytics/suhail_analytics",
            provider_name="suhailbank/suhail_analytics/suhail_analytics",
            provider_type="builtin",
            tool_name=a,
            tool_label=a,
            tool_configurations={},
            tool_parameters={"payload": {"type": "mixed", "value": ref("102.payload")}},
        )
        code(
            j,
            "render",
            6,
            row,
            {"text": i + ".text", "language": "102.language", "query": "102.query"},
            "answer route",
        )
        answer(k, 7, row, j + ".answer")
        link("104", i, a)
        link(i, j)
        link(j, k)
    code("300", "query", 5, 4, {"query": "102.query"}, "search")
    node(
        "301",
        "knowledge-retrieval",
        "Bank policies",
        6,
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
        7,
        4,
        {"query": "102.query", "results": "301.result"},
        "context",
    )
    model(
        "303",
        "policy_answer.txt",
        "Answer",
        8,
        4,
        "Language "
        + ref("102.language")
        + "\nQuestion "
        + ref("sys.query")
        + "\nExcerpts\n"
        + ref("302.context"),
    )
    code(
        "304",
        "verify_answer",
        9,
        4,
        {"context": "302.context", "draft": "303.text", "language": "102.language"},
        "answer",
        title="Ground",
    )
    answer("305", 10, 4, "304.answer")
    link("104", "300", "rag")
    for i in range(300, 305):
        link(str(i), str(i + 1))
    answer("400", 5, 5, "102.message")
    link("104", "400", "false")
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
                    "description": "Previous query parameters",
                }
            ],
            "features": {
                "opening_statement": "Ask Suhail Bank · اسأل بنك سهيل",
                "file_upload": {"enabled": False},
                "retriever_resource": {"enabled": True},
            },
            "graph": {
                "nodes": nodes,
                "edges": edges,
                "viewport": {"x": 0, "y": 0, "zoom": 0.55},
            },
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=UUID)
    args = parser.parse_args()
    name = (
        Path(".local/unbound.yml") if not args.dataset else Path(".local/bound.yml")
    )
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
