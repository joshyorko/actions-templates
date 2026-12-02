"""Synthetic application journeys for the release qualification runner."""
import hashlib
import json
import uuid


def require(condition, message):
    if not condition:
        raise ValueError(message)


def exercise(name, rpc, package_dir):
    """Run one bounded, observable journey against the loopback Runtime."""
    tools = {item["name"] for item in rpc("tools/list", {}).get("tools", [])}

    def call(tool, **arguments):
        require(tool in tools, "expected application tool absent")
        result = rpc("tools/call", {"name": tool, "arguments": arguments})
        require(not result.get("isError"), "application tool returned an error")
        if "structuredContent" in result:
            value = result["structuredContent"]
            return value.get("result", value)
        return result["content"][0]["text"]

    if name in ("uv-native", "rattler-uv"):
        nonce = f"sample-{uuid.uuid4().hex}"
        require(call("echo", value=nonce) == nonce, "echo payload mismatch")
        return ["exact per-run echo"]
    if name == "minimal":
        require(call("greet") == "Hello world!\n", "greeting mismatch")
        return ["greeting including line ending"]
    if name == "basic":
        require(call("count_words", text="two\n\t words") == 2, "word count mismatch")
        require(call("count_words", text="  ") == 0, "blank count mismatch")
        return ["counted two words", "blank input returned zero"]
    if name == "advanced":
        require({"get_repository_commits", "create_repository_issue"} <= tools,
                "expected GitHub action descriptors absent")
        return ["both GitHub tools discovered through MCP"]
    if name == "canvas-query":
        report = call("canvas_fixture_search", query="alpha")
        require([row["id"] for row in report["rows"]] == ["record-001", "record-002"],
                "canvas search mismatch")
        meta = json.loads((package_dir / "canvas-resource.json").read_text(encoding="utf-8"))
        item = rpc("resources/read", {"uri": meta["uri"]})["contents"][0]
        require(hashlib.sha256(item["text"].encode()).hexdigest() == meta["sha256"],
                "served App resource differs from its manifest")
        return ["both matching records", "App resource digest"]
    if name == "mcp-v2-showcase":
        require(call("lookup_demo_item", item_id="alpha")["title"] == "Alpha field guide",
                "lookup mismatch")
        item = rpc("resources/read", {"uri": "showcase://catalog/overview"})
        require("alpha field guide" in item["contents"][0]["text"], "missing overview")
        item = rpc("prompts/get", {"name": "explain_demo_item", "arguments": {"item_id": "alpha"}})
        require("Alpha field guide" in item["messages"][0]["content"]["text"], "prompt mismatch")
        return ["typed lookup", "resource read", "prompt get"]
    if name == "workflow-producer-consumer":
        sample = {"reference": uuid.uuid4().hex}
        queued = call("producer", items=json.dumps([sample]))
        require(queued["items_created"] == 1, "one input was not queued")
        drained = call("consumer", max_items=1)
        require(drained["success"] == 1 and drained["failed"] == 0
                and drained["items"][0]["result"]["input"] == sample,
                "worker did not complete the seeded input")
        return ["seeded one work item", "consumed the identical payload"]
    if name == "csv-import-preflight":
        report = call("check_import")
        require(report["rejected"] == 4 and [r["line"] for r in report["exceptions"]] == [2, 3, 4, 5],
                "sample rejection report mismatched")
        fixed = call("check_import", batch={"csv_text": "id,name\n1,Alba\n2,Nova", "rules": {"key_column": "id", "required_columns": ["name"]}})
        require(fixed["ready"] == 2 and fixed["exceptions"] == [], "corrected export rejected")
        return ["located all four rejected rows", "accepted a corrected custom schema"]
    if name == "settlement-check":
        result = call("reconcile_settlement")
        require(result["difference_cents"] == -2150 and result["matched_count"] == 2
                and {x["kind"] for x in result["exceptions"]} ==
                {"amount_mismatch", "missing_from_settlement", "unexpected_in_settlement"},
                "settlement report mismatch")
        return ["signed 2150-cent shortage", "three distinct exception reasons"]
    raise ValueError("no approved qualification recipe")
