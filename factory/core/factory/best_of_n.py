"""Best-of-N: several tries at once, keep the first green one."""


class BestOfN:
    def __init__(self, chatbot, sandbox, fingerprints):
        self._chatbot = chatbot
        self._sandbox = sandbox
        self._fp = fingerprints

    def run(self, prompt, n=1):
        if not 1 <= n <= 4:
            raise AssertionError("best-of-N cap is 4")

        attempts = []
        for i in range(n):
            reply = self._chatbot.complete(prompt)
            code = self._extract(reply)
            checks = self._sandbox.run_checks(code)
            attempt = {
                "n": i + 1,
                "ok": checks["ok"],
                "code": code,
                "error": checks["error"],
            }
            attempts.append(attempt)
            if checks["ok"]:
                return attempt

        return attempts[-1]

    @staticmethod
    def _extract(reply):
        if "```python" in reply:
            return (
                reply.split("```python", 1)[1]
                .split("```", 1)[0]
                .strip()
                + "\n"
            )
        return reply.strip() + "\n"
