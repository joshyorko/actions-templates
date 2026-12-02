import json

from workflow_actions import consumer, producer


def test_consumes_the_seeded_payload(tmp_path, monkeypatch):
    monkeypatch.setenv("RC_WORKITEM_DB_PATH", str(tmp_path / "queue.db"))
    item = {"reference": "sample-42"}
    next_item = {"reference": "sample-43"}
    assert producer(json.dumps([item, next_item])).result["items_created"] == 2
    result = consumer(1).result
    assert (result["success"], result["failed"]) == (1, 0)
    assert result["items"][0]["result"]["input"] == item
    assert consumer(1).result["items"][0]["result"]["input"] == next_item
