"""Cheapest possible proof that the key reaches Neon. Prints the model and the cost, never the key."""
from pathlib import Path

from harness.cli import _harness
from harness.client import Job
from harness.transport import ApiError
from spend import Brake

h = _harness(str(Path(__file__).with_name("config.neon.toml")))
google = h.transport


class Loud:
    """Shows Google's own words when it says no. They hold no key."""

    def generate(self, req):
        try:
            return google.generate(req)
        except ApiError as e:
            print("GOOGLE SAYS:", e.code, e.status, str(e.message)[:700])
            raise


h.transport = Brake(Loud(), h.cfg)
r = h.run(Job(prompt="Answer with the one word READY.", chain="research", kind="hello", thinking_level="low",
              max_output_tokens=1000))
print("NEON SAYS:", r.text.strip()[:40], "| model", r.model, "| US$", round(r.cost_usd, 5))
