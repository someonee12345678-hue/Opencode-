"""The publish rule, proven: no bot may publish unless the rules pass."""

import pytest

from factory.publish import PublishRefused, Publisher


def packaged(proof_ok=True, rollback=True):
    result = {
        "status": "packaged",
        "artifact": {
            "code.py": "def solved():\n    return 42\n"
        },
        "proof": {"ok": proof_ok},
    }
    if rollback:
        result["rollback_plan"] = {
            "previous": None,
            "restore": "reinstall",
        }
    return result


def test_publish_writes_files_when_rules_pass(tmp_path):
    pub = Publisher(str(tmp_path / "art"))
    job = {"id": "j1"}
    result = pub.publish(job, packaged())
    assert "published" in result
    assert (
        tmp_path / "art" / "j1" / "code.py"
    ).read_text().startswith("def solved")


def test_publish_refused_when_not_packaged(tmp_path):
    pub = Publisher(str(tmp_path / "art"))
    with pytest.raises(PublishRefused):
        pub.publish({"id": "j2"}, {"status": "failed"})


def test_publish_refused_when_proof_red(tmp_path):
    pub = Publisher(str(tmp_path / "art"))
    with pytest.raises(PublishRefused):
        pub.publish({"id": "j3"}, packaged(proof_ok=False))


def test_publish_refused_without_rollback_plan(tmp_path):
    pub = Publisher(str(tmp_path / "art"))
    with pytest.raises(PublishRefused):
        pub.publish({"id": "j4"}, packaged(rollback=False))

 
def test_publish_refused_when_artifact_is_empty(tmp_path):
    pub = Publisher(str(tmp_path / "art"))
    result = packaged()
    result["artifact"] = {}
    with pytest.raises(PublishRefused):
        pub.publish({"id": "j5"}, result)


@pytest.mark.parametrize(
    "artifact_name",
    ["../escape.py", "nested/code.py", "."],
)
def test_publish_refuses_unsafe_artifact_names(
    tmp_path,
    artifact_name,
):
    pub = Publisher(str(tmp_path / "art"))
    result = packaged()
    result["artifact"] = {artifact_name: "bad"}
    with pytest.raises(PublishRefused):
        pub.publish({"id": "j6"}, result)


@pytest.mark.parametrize(
    "job_id",
    ["../escape", "nested/job", "."],
)
def test_publish_refuses_unsafe_job_ids(tmp_path, job_id):
    pub = Publisher(str(tmp_path / "art"))
    with pytest.raises(PublishRefused):
        pub.publish({"id": job_id}, packaged())
