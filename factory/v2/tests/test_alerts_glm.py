import tempfile
import unittest
import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[3]))
from pathlib import Path

from factory.v2.alerts import check_stalls, job_link
from factory.v2.core import Job, Queue
from factory.v2.glm_adapter import GLMAdapter, MockAdapter, glm_status, make_adapter


class StallAlertTests(unittest.TestCase):
    def test_stalled_running_job_alerts_once_with_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            queue = Queue(Path(tmp))
            job = Job("long job")
            queue.add(job)
            queue.approve(job.id, "Micah")
            queue.claim(job.id, "Muse")
            queue.heartbeat(job.id, "Muse")
            job = queue.get(job.id)
            sent = []
            alerts = check_stalls(queue, sent.append,
                                  now=job.heartbeat_at + 1000,
                                  base_url="https://example.invalid/jobs")
            self.assertEqual(len(alerts), 1)
            self.assertEqual(sent[0]["job"], job.id)
            self.assertIn(job.id, sent[0]["link"])
            self.assertIn("no heartbeat", sent[0]["line"])
            self.assertEqual(queue.get(job.id).state, "blocked")

    def test_fresh_heartbeat_does_not_alert(self):
        with tempfile.TemporaryDirectory() as tmp:
            queue = Queue(Path(tmp))
            job = Job("long job")
            queue.add(job)
            queue.approve(job.id, "Micah")
            queue.claim(job.id, "Muse")
            queue.heartbeat(job.id, "Muse")
            job = queue.get(job.id)
            sent = []
            self.assertEqual(check_stalls(queue, sent.append,
                                          now=job.heartbeat_at + 10), [])
            self.assertEqual(sent, [])

    def test_job_link(self):
        self.assertEqual(job_link("j-1"), "job:j-1")
        self.assertEqual(job_link("j-1", "https://x.invalid/"), "https://x.invalid/j-1")


class GlmAdapterTests(unittest.TestCase):
    def test_no_key_means_mock_and_status_says_not_wired(self):
        self.assertIsInstance(make_adapter(env={}), MockAdapter)
        self.assertIn("not wired", glm_status(env={}))

    def test_fake_env_key_selects_glm_without_exposing_it(self):
        # F6 (acceptance fix): a key with no sender wired is NOT ready.
        # The adapter falls back to the mock and the status says so, instead
        # of reporting "wired" when it could never send.
        adapter = make_adapter(env={"GLM_API_KEY": "made-up-key"})
        self.assertIsInstance(adapter, MockAdapter)
        self.assertFalse(GLMAdapter(env={"GLM_API_KEY": "made-up-key"}).wired())
        self.assertIn("not wired", glm_status(env={"GLM_API_KEY": "made-up-key"}))
        # No post wired: the seam returns no edit and never calls a network.
        self.assertEqual(
            GLMAdapter(env={"GLM_API_KEY": "made-up-key"}).propose_edit("goal", "errors"), "")
        # With a sender wired, the same key is genuinely ready.
        ready = make_adapter(env={"GLM_API_KEY": "made-up-key"},
                             post=lambda key, goal, errors: "edit")
        self.assertIsInstance(ready, GLMAdapter)
        self.assertTrue(ready.wired())
        self.assertEqual(
            glm_status(env={"GLM_API_KEY": "made-up-key"},
                       post=lambda key, goal, errors: "edit"), "wired")

    def test_glm_edit_comes_from_the_injected_post(self):
        seen = {}

        def post(key, goal, errors):
            seen["used"] = True
            return "sed -i s/a/b/ file.py"

        adapter = GLMAdapter(post=post, env={"GLM_API_KEY": "made-up-key"})
        self.assertEqual(adapter.propose_edit("goal", "boom"),
                         "sed -i s/a/b/ file.py")
        self.assertTrue(seen["used"])


if __name__ == "__main__":
    unittest.main()
