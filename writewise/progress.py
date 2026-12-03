"""Learning journal: remembers your mistakes so WriteWise can show progress and
target lessons at what you actually get wrong."""
import datetime as dt
import json
import os
import threading
from collections import Counter

from .config import DATA_DIR

PATH = os.path.join(DATA_DIR, "progress.json")
_lock = threading.Lock()

TIPS = [
    "Read your message out loud before sending. Your ear catches what your eye misses.",
    "One idea per sentence. If a sentence has two 'and's, try splitting it.",
    "Prefer active voice: 'We fixed the bug' beats 'The bug was fixed by us'.",
    "'Its' = belonging to it. 'It's' = it is. Try replacing with 'it is' to check.",
    "Put the main point first in emails. Details come after.",
    "Cut filler words: 'just', 'really', 'very', 'actually' rarely add meaning.",
    "'Affect' is usually a verb, 'effect' is usually a noun.",
    "Use 'fewer' for things you can count and 'less' for things you can't.",
    "A polite request often starts with 'Could you…' or 'Would you mind…'.",
    "'Then' is about time; 'than' is for comparisons.",
    "Don't fear short sentences. They are clear.",
    "'Your' = belonging to you. 'You're' = you are.",
    "In formal writing, avoid contractions like 'don't' → 'do not' only when tone requires it.",
    "Commas don't join two full sentences. Use a full stop or a semicolon.",
]


def _today():
    return dt.date.today().isoformat()


class Progress:
    def __init__(self):
        self.data = {"mistakes": [], "sessions": [], "practice": [], "typos": {}, "autocorrect_log": []}
        if os.path.exists(PATH):
            try:
                with open(PATH, "r", encoding="utf-8") as f:
                    self.data.update(json.load(f))
            except Exception:
                pass

    def save(self):
        with _lock:
            tmp = PATH + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=1)
            os.replace(tmp, PATH)

    # -- recording -----------------------------------------------------
    def record_result(self, action: str, result: dict):
        day = _today()
        self.data["sessions"].append({"date": day, "action": action, "score": result.get("score", 0),
                                      "n": len(result.get("changes", []))})
        if action in ("fix", "improve", "polite", "casual", "shorten", "custom"):
            for c in result.get("changes", []):
                self.data["mistakes"].append({"date": day, "type": c.get("type"), "rule": c.get("rule"),
                                              "original": c.get("original", "")[:80],
                                              "suggestion": c.get("suggestion", "")[:80]})
        self.data["mistakes"] = self.data["mistakes"][-2000:]
        self.data["sessions"] = self.data["sessions"][-2000:]
        self.save()

    def record_practice(self, score: int, verdict: str):
        self.data["practice"].append({"date": _today(), "score": score, "verdict": verdict})
        self.save()

    def learn_typos(self, changes: list) -> int:
        """Single-word spelling fixes become personal autocorrect entries."""
        added = 0
        for c in changes:
            o, s = c.get("original", "").strip(), c.get("suggestion", "").strip()
            if (c.get("type") == "spelling" and o and s and " " not in o and " " not in s
                    and o.isalpha() and s.replace("'", "").isalpha() and o.lower() != s.lower()):
                self.data["typos"][o.lower()] = s.lower()
                added += 1
        if added:
            self.save()
        return added

    def log_autocorrect(self, wrong: str, right: str):
        self.data["autocorrect_log"].append({"date": _today(), "wrong": wrong, "right": right})
        self.data["autocorrect_log"] = self.data["autocorrect_log"][-2000:]
        self.save()

    # -- stats ---------------------------------------------------------
    def streak(self) -> int:
        days = {s["date"] for s in self.data["sessions"]} | {p["date"] for p in self.data["practice"]}
        n, d = 0, dt.date.today()
        while d.isoformat() in days:
            n += 1
            d -= dt.timedelta(days=1)
        return n

    def top_rules(self, n=6):
        return Counter(m["rule"] for m in self.data["mistakes"] if m.get("rule")).most_common(n)

    def by_type(self):
        return Counter(m["type"] for m in self.data["mistakes"] if m.get("type"))

    def top_typos(self, n=8):
        return Counter(f'{a["wrong"]} → {a["right"]}' for a in self.data["autocorrect_log"]).most_common(n)

    def score_trend(self, n=20):
        return [s["score"] for s in self.data["sessions"] if s.get("score")][-n:]

    def weak_areas(self):
        recent = self.data["mistakes"][-150:]
        c = Counter((m.get("type"), m.get("rule")) for m in recent)
        out = []
        for (t, r), k in c.most_common(5):
            ex = next((m for m in reversed(recent) if m.get("rule") == r), {})
            out.append({"type": t, "rule": r, "count": k,
                        "example": f'{ex.get("original", "")} → {ex.get("suggestion", "")}'})
        return out

    def tip_of_day(self):
        return TIPS[dt.date.today().toordinal() % len(TIPS)]

    def totals(self):
        return {"texts": len(self.data["sessions"]), "mistakes": len(self.data["mistakes"]),
                "practice": len(self.data["practice"]),
                "self_fixed": sum(1 for p in self.data["practice"] if p["verdict"] == "perfect"),
                "autocorrects": len(self.data["autocorrect_log"])}
