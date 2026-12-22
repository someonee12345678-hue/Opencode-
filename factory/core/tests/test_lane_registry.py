"""Resource routing and single-claim lane registry tests."""

from concurrent.futures import ThreadPoolExecutor

from factory.lane_registry import LaneAwareQueue, LaneRegistry
from factory.queue import JobQueue


def registry():
    lanes = LaneRegistry()
    lanes.register("local", ["local"])
    lanes.register("phone", ["phone"], queue_lane=["phone", "github"])
    lanes.register("github", ["github"])
    lanes.register("browser", ["browser"], queue_lane="local")
    return lanes


def test_claim_routes_to_the_lane_declaring_job_resource():
    lanes, queue = registry(), JobQueue()
    queue.enqueue({"id": "phone-1", "target": "qwen4"})
    queue.enqueue({"id": "github-1", "origin": "github"})

    phone = lanes.claim(queue)
    github = lanes.claim(queue)

    assert (phone["job"]["id"], phone["registry_lane"]) == ("phone-1", "phone")
    assert (github["job"]["id"], github["registry_lane"]) == ("github-1", "github")


def test_registry_state_restores_lane_resources_and_heartbeat():
    lanes = registry()
    lanes.heartbeat("browser", now=12)
    restored = LaneRegistry()

    restored.restore(lanes.snapshot())

    assert restored.lane("browser") == {
        "resources": ["browser"], "timeout": 60.0, "heartbeat": 12.0,
        "dead": False, "queue_lanes": ["local"],
    }


def test_two_jobs_racing_for_one_lane_claim_only_one():
    lanes = registry()
    queue = JobQueue(lane_caps={"local": 2})
    queue.enqueue({"id": "first"})
    queue.enqueue({"id": "second"})
    with ThreadPoolExecutor(max_workers=2) as workers:
        claims = list(workers.map(lambda _: lanes.claim(queue), range(2)))

    held = [claim for claim in claims if claim is not None]
    assert len(held) == 1
    assert held[0]["job"]["id"] == "first"
    assert queue.depth() == 1

    claim = held[0]
    assert queue.complete(claim["job"]["id"], claim["lease_token"], {"ok": True})
    assert lanes.release("local", claim["job"]["id"], claim["lease_token"])
    next_claim = lanes.claim(queue)
    assert next_claim["job"]["id"] == "second"


def test_github_issue_declaring_phone_uses_phone_resource_lane():
    lanes, queue = registry(), JobQueue()
    queue.enqueue({
        "id": "github-phone",
        "origin": "github",
        "target": "qwen4",
        "required_resources": ["phone"],
    })

    claim = lanes.claim(queue)

    assert claim["job"]["id"] == "github-phone"
    assert claim["lane"] == "github"
    assert claim["registry_lane"] == "phone"


def test_explicit_resources_override_inferred_queue_lane():
    lanes, queue = registry(), JobQueue()
    queue = LaneAwareQueue(queue)
    queue.enqueue({
        "id": "phone-resource",
        "target": "generic",
        "required_resources": ["phone"],
    })

    claim = lanes.claim(queue)

    assert claim["job"]["id"] == "phone-resource"
    assert claim["lane"] == "phone"
    assert claim["registry_lane"] == "phone"


def test_browser_resource_uses_a_durable_single_slot_lane():
    lanes = registry()
    queue = LaneAwareQueue(JobQueue())
    queue.enqueue({
        "id": "browser-resource",
        "target": "github",
        "required_resources": ["browser"],
    })

    claim = lanes.claim(queue)

    assert claim["lane"] == "local"
    assert claim["registry_lane"] == "browser"
