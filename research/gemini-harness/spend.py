"""The money brake for paid Gemini calls. It stands in front of every call.

Before a call it books the most that call could cost. If the day or the month would go over, the call
isn't made. Afterwards the booking becomes the real cost. A call that timed out keeps its full booking,
because Google may still charge for it. SPEND_FILE says where the book is kept; it must outlive the run.
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from harness.errors import BudgetExceeded
from harness.transport import ApiError, estimate_tokens

DAY_USD, MONTH_USD = 1.00, 10.00
FILE = Path(os.environ.get("SPEND_FILE") or Path(__file__).with_name("spend.json"))


class Brake:
    def __init__(self, inner, cfg, file: Path = FILE):
        self.inner, self.cfg, self.file = inner, cfg, file

    def _read(self) -> dict:
        # A damaged file must stop spending, so a bad read is an error and never "nothing spent".
        return json.loads(self.file.read_text(encoding="utf-8")) if self.file.exists() else {}

    def generate(self, req):
        day = datetime.now(ZoneInfo(self.cfg.quota_timezone)).strftime("%Y-%m-%d")
        model = self.cfg.models[req.model]
        if not req.max_output_tokens:
            raise BudgetExceeded("a paid call needs an output limit")
        # x2: the token estimate is rough, and the answer's shape is sent along as well.
        most = model.cost_usd(2 * estimate_tokens(req.prompt + (req.system or "")) + 2000, req.max_output_tokens, 0)
        book = self._read()
        month = sum(v for k, v in book.items() if k[:7] == day[:7])
        if book.get(day, 0) + most > DAY_USD or month + most > MONTH_USD:
            raise BudgetExceeded(f"limit reached: {book.get(day, 0):.2f} today, {month:.2f} this month, "
                                 f"next call could cost {most:.2f} US$")
        before = book.get(day, 0)

        def write(cost):
            book[day] = round(before + cost, 6)
            self.file.write_text(json.dumps(book, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        write(most)
        try:
            resp = self.inner.generate(req)
        except ApiError as e:
            if 400 <= e.code < 500:   # refused before any work
                write(0)
            raise
        u = resp.usage
        if u:
            write(model.cost_usd(u.get("prompt_tokens", 0), u.get("output_tokens", 0), u.get("thought_tokens", 0)))
        return resp
