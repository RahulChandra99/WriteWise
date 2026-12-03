"""Learning journal: remembers your mistakes so WriteWise can show progress and
target lessons at what you actually get wrong."""
import datetime as dt
import json
import difflib
import os
import re
import threading
import uuid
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


def _in_days(n):
    return (dt.date.today() + dt.timedelta(days=n)).isoformat()


# Spaced repetition: after each correct answer the card comes back later (days per box).
INTERVALS = [1, 3, 7, 14, 30, 60]
CARD_TYPES = {"spelling", "grammar", "punctuation", "capitalization", "word choice"}


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip().lower().rstrip(".!?"))


class Progress:
    def __init__(self):
        self.data = {"mistakes": [], "sessions": [], "practice": [], "typos": {}, "autocorrect_log": [],
                     "cards": [], "reviews": [], "voice_samples": [], "voice_profile": "", "voice_built_at": 0,
                     "meta": {}}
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
                if c.get("type") in CARD_TYPES:
                    self._add_card("fix", c.get("original", ""), c.get("suggestion", ""), c.get("rule", ""),
                                   c.get("explanation", ""))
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

    # -- spaced repetition ---------------------------------------------
    def _add_card(self, kind, front, back, rule="", note="", save=False):
        front, back = (front or "").strip(), (back or "").strip()
        if not front or not back or norm(front) == norm(back) or len(front) > 400:
            return False
        if any(c["kind"] == kind and norm(c["front"]) == norm(front) and norm(c["back"]) == norm(back)
               for c in self.data["cards"]):
            return False
        self.data["cards"].append({"id": uuid.uuid4().hex[:10], "kind": kind, "front": front, "back": back,
                                   "rule": rule or "", "note": note or "", "box": 0, "due": _in_days(1),
                                   "added": _today()})
        self.data["cards"] = self.data["cards"][-600:]
        if save:
            self.save()
        return True

    def add_vocab(self, word, meaning, example) -> bool:
        """A word from 'Explain this'. Reviewed as: meaning + example with the word blanked out."""
        blank = re.sub(re.escape(word), "____", example or "", flags=re.I)
        front = f"{meaning}" + (f"\n“{blank}”" if blank else "")
        ok = self._add_card("vocab", front, word, "Vocabulary", example, save=False)
        if ok:
            self.data["cards"][-1]["due"] = _today()  # first review right away
            self.save()
        return ok

    def vocab(self):
        return [c for c in self.data["cards"] if c["kind"] == "vocab"]

    def due_cards(self):
        today = _today()
        return [c for c in self.data["cards"] if c["due"] <= today]

    @staticmethod
    def is_right(card, answer) -> bool:
        a, b = norm(answer), norm(card["back"])
        if card["kind"] == "vocab":
            return a == b
        return a == b or difflib.SequenceMatcher(None, a, b).ratio() >= 0.93

    def answer_card(self, card_id, correct: bool):
        for c in self.data["cards"]:
            if c["id"] == card_id:
                c["box"] = min(c["box"] + 1, len(INTERVALS) - 1) if correct else 0
                c["due"] = _in_days(INTERVALS[c["box"]] if correct else 1)
                break
        self.data["reviews"].append({"date": _today(), "ok": bool(correct)})
        self.data["reviews"] = self.data["reviews"][-3000:]
        self.save()

    # -- your writing voice --------------------------------------------
    def add_voice_sample(self, text):
        text = (text or "").strip()
        if len(text.split()) < 6:
            return
        self.data["voice_samples"].append(text[:800])
        self.data["voice_samples"] = self.data["voice_samples"][-40:]
        self.data.setdefault("voice_total", 0)
        self.data["voice_total"] += 1
        self.save()

    def voice_needs_update(self, every=8) -> bool:
        return self.data.get("voice_total", 0) - self.data.get("voice_built_at", 0) >= every

    def set_voice_profile(self, profile):
        self.data["voice_profile"] = profile
        self.data["voice_built_at"] = self.data.get("voice_total", 0)
        self.save()

    # -- meta (reminder bookkeeping) -------------------------------------
    def meta(self, key, default=None):
        return self.data["meta"].get(key, default)

    def set_meta(self, key, value):
        self.data["meta"][key] = value
        self.save()

    # -- weekly report -----------------------------------------------------
    def weekly_report(self):
        today = dt.date.today()
        start = (today - dt.timedelta(days=6)).isoformat()
        prev = (today - dt.timedelta(days=13)).isoformat()

        def window(items, a, b=None):
            return [x for x in items if x.get("date", "") >= a and (b is None or x.get("date", "") < b)]

        s_now, s_prev = window(self.data["sessions"], start), window(self.data["sessions"], prev, start)
        m_now, m_prev = window(self.data["mistakes"], start), window(self.data["mistakes"], prev, start)
        r_now = window(self.data["reviews"], start)
        p_now = window(self.data["practice"], start)

        def avg(xs):
            v = [x["score"] for x in xs if x.get("score")]
            return round(sum(v) / len(v)) if v else None

        types_now = Counter(m["type"] for m in m_now if m.get("type"))
        types_prev = Counter(m["type"] for m in m_prev if m.get("type"))
        improved = [t for t in types_prev if types_prev[t] >= 2 and types_now.get(t, 0) < types_prev[t]]
        rules_now = Counter(m["rule"] for m in m_now if m.get("rule"))
        return {
            "texts": len(s_now), "texts_prev": len(s_prev),
            "mistakes": len(m_now), "mistakes_prev": len(m_prev),
            "score": avg(s_now), "score_prev": avg(s_prev),
            "top_type": types_now.most_common(1)[0][0] if types_now else None,
            "focus": rules_now.most_common(1)[0][0] if rules_now else None,
            "improved": improved[:3],
            "practiced": len(p_now),
            "reviews": len(r_now), "review_ok": sum(1 for r in r_now if r["ok"]),
        }
