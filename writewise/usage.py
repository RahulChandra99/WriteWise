"""Tracks what the Claude API has cost this month (from token counts) and enforces an optional cap."""
import datetime as dt
import json
import os
import threading

from .config import DATA_DIR

PATH = os.path.join(DATA_DIR, "usage.json")
# USD per million tokens (input, output). Thinking tokens are billed as output.
PRICES = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-opus-5": (5.00, 25.00),
    "claude-opus-4-8": (5.00, 25.00),
    "claude-sonnet-5": (2.00, 10.00),
    "claude-fable-5-2": (8.00, 40.00),
}
CACHE_READ_FACTOR = 0.1
_lock = threading.Lock()


def _month():
    return dt.date.today().strftime("%Y-%m")


class Usage:
    def __init__(self):
        self.data = {}
        if os.path.exists(PATH):
            try:
                with open(PATH, "r", encoding="utf-8") as f:
                    self.data = json.load(f)
            except Exception:
                self.data = {}

    def _save(self):
        tmp = PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=1)
        os.replace(tmp, PATH)

    @staticmethod
    def cost(model: str, inp: int, out: int, cache_read: int = 0) -> float:
        pi, po = PRICES.get(model, PRICES["claude-opus-5-5"])
        return (inp * pi + cache_read * pi * CACHE_READ_FACTOR + out * po) / 1_000_000

    def record(self, model: str, usage) -> float:
        inp = getattr(usage, "input_tokens", 0) or 0
        out = getattr(usage, "output_tokens", 0) or 0
        cr = getattr(usage, "cache_read_input_tokens", 0) or 0
        cw = getattr(usage, "cache_creation_input_tokens", 0) or 0
        c = self.cost(model, inp + int(cw * 1.25), out, cr)
        with _lock:
            m = self.data.setdefault(_month(), {"requests": 0, "input": 0, "output": 0, "cost": 0.0})
            m["requests"] += 1
            m["input"] += inp + cw + cr
            m["output"] += out
            m["cost"] = round(m["cost"] + c, 6)
            self._save()
        return c

    def this_month(self) -> dict:
        return self.data.get(_month(), {"requests": 0, "input": 0, "output": 0, "cost": 0.0})

    def over_budget(self, budget: float) -> bool:
        return bool(budget) and self.this_month()["cost"] >= budget
