"""Tests for the bot web protocol, steps 1-4 (BOT WEB PROTOCOL BUILD spec).

Offline by design: replay uses SavedTransport with the recipe's own
tests/ files, so no network and no credentials are needed.
"""

import json
from pathlib import Path

import pytest

from panel.web_recipes import yaml_mini
from panel.web_recipes.validate import RecipeInvalid, validate_recipe
from panel.web_recipes.replay import Replay, ReplayError, SavedTransport, shape_hash
from panel.web_recipes.messages import RecordStore, OwnerRules, apply_answer_or_wait
from panel.web_recipes import mapper

RECIPE_ROOT = Path(__file__).resolve().parents[2] / "web_recipes"
LIST_POSTS = RECIPE_ROOT / "jsonplaceholder" / "list-posts"
GET_POST = RECIPE_ROOT / "jsonplaceholder" / "get-post"


# -- step 1: recipe schema + validator -------------------------------------

def test_sample_recipes_validate():
    validate_recipe(LIST_POSTS)
    validate_recipe(GET_POST)


def test_validator_rejects_missing_recipe_file(tmp_path):
    with pytest.raises(RecipeInvalid):
        validate_recipe(tmp_path)


def test_validator_rejects_secret_values(tmp_path):
    import shutil
    shutil.copytree(LIST_POSTS, tmp_path / "r")
    recipe = tmp_path / "r" / "recipe.arazzo.yaml"
    recipe.write_text(recipe.read_text() + "  # token=abc123secret\n")
    with pytest.raises(RecipeInvalid):
        validate_recipe(tmp_path / "r")


# -- step 2: replay engine --------------------------------------------------

def test_yaml_mini_roundtrip():
    doc = yaml_mini.loads((LIST_POSTS / "recipe.arazzo.yaml").read_text())
    assert doc["arazzo"] == "1.0" or doc["arazzo"] == "1.1.0"
    assert doc["workflows"][0]["workflowId"] == "listPosts"


def test_offline_replay_list_posts():
    r = Replay(LIST_POSTS, transport=SavedTransport(LIST_POSTS))
    result = r.run()
    assert result["outputs"]["posts"]
    posts = result["outputs"]["posts"]
    assert isinstance(posts[0], dict) and "id" in posts[0]


def test_offline_replay_get_post_with_input():
    r = Replay(GET_POST, transport=SavedTransport(GET_POST))
    result = r.run(inputs={"id": 1})
    assert result["outputs"]["post"]["id"] == 1


def test_replay_missing_saved_response_fails_named():
    class DropOp:
        def __call__(self, method, url, *, params, headers, body,
                     operation_id=None):
            raise ReplayError("no saved response for %r" % operation_id)
    r = Replay(LIST_POSTS, transport=DropOp())
    with pytest.raises(ReplayError):
        r.run()


def test_saved_transport_missing_response_raises_named():
    t = SavedTransport(LIST_POSTS)
    with pytest.raises(ReplayError, match="no-such-op"):
        t("GET", "https://x", params={}, headers={}, body=None,
          operation_id="no-such-op")


def test_shape_hash_ignores_values():
    assert shape_hash({"a": 1}) == shape_hash({"a": 2})
    assert shape_hash({"a": 1}) != shape_hash({"a": "1"})
    assert shape_hash([1, 2]) == shape_hash([3])


# -- step 3: message types + send/receive record store ----------------------

def test_record_store_send_receive_roundtrip(tmp_path):
    store = RecordStore(str(tmp_path / "store.json"))
    job = store.create_job(recipe="r", inputs={"id": 1})
    msg = store.send_message(job["id"], "approve", "Allow sign-in?")
    store.answer(msg["msg_id"], {"approved": True})
    got = store.get_answer(msg["msg_id"])
    assert got["answer"] == {"approved": True}
    assert store.open_messages() == []


def test_apply_answer_or_wait_rule_pre_answer(tmp_path):
    store = RecordStore(str(tmp_path / "store.json"))
    job = store.create_job(recipe="r", inputs={})
    msg = store.send_message(job["id"], "approve", "Allow the rerun?",
                             rule_hint="rerun")
    rules = OwnerRules([{"id": "r1", "when": "rerun",
                         "answer": "yes", "area": "rerun"}])
    record, problem = apply_answer_or_wait(store, msg, rules=rules)
    assert problem is None and record["by"] == "rule:r1"


def test_apply_answer_or_wait_never_preapproves_money(tmp_path):
    store = RecordStore(str(tmp_path / "store.json"))
    job = store.create_job(recipe="r", inputs={})
    msg = store.send_message(job["id"], "approve", "Approve the payment?",
                             rule_hint="money")
    rules = OwnerRules([{"id": "r1", "when": "payment",
                         "answer": "yes", "area": "money"}])
    record, problem = apply_answer_or_wait(store, msg, rules=rules,
                                           timeout_seconds=0)
    assert record is None
    assert problem["type"] == "problem"


# -- step 4: HAR mapper ------------------------------------------------------

HAR = {
    "log": {
        "entries": [
            {
                "request": {
                    "method": "GET",
                    "url": "https://api.example.com/v1/posts?limit=5",
                    "headers": [],
                    "postData": None,
                },
                "response": {
                    "status": 200,
                    "content": {"text": json.dumps([{"id": 1, "title": "x"}])},
                },
            }
        ]
    }
}


def test_map_har_makes_a_recipe_draft():
    draft = mapper.map_har(HAR, goal="list posts", title="list-posts")
    assert draft["arazzo"]["info"]["title"] == "list-posts"
    steps = draft["arazzo"]["workflows"][0]["steps"]
    assert steps
    assert steps[0]["operationId"].startswith("api.")


def test_map_har_draft_id_stable():
    draft = mapper.map_har(HAR, title="same")
    assert mapper.draft_id(draft) == mapper.draft_id(draft)


def test_write_draft(tmp_path):
    draft = mapper.map_har(HAR, title="w")
    out = tmp_path / "out"
    mapper.write_draft(draft, out, har=HAR)
    assert (out / "recipe.arazzo.yaml").exists()
    assert (out / "meta.json").exists()
