"""Offline grammar check. No AI and no internet: catches common typos, repeated words, missing
capitals, a/an slips and spacing problems. Used when there is no API key or no connection.
Returns the same shape as the AI's rewrite result so every card can show it."""
import re

from .autocorrect import BUILTIN, _match_case

TOKEN = re.compile(r"[A-Za-z']+|\s+|[^\sA-Za-z']")
SILENT_H = ("hour", "honest", "honor", "honour", "heir", "herb")
YOU_SOUND = ("uni", "use", "usu", "uti", "ure", "eu", "one", "once", "ubiq", "uk", "us ")
CONTRACTION_I = {"i": "I", "i'm": "I'm", "i've": "I've", "i'd": "I'd", "i'll": "I'll", "im": "I'm", "ive": "I've"}

TIP = ("Offline check: spelling, capitals, a/an, repeated words and spacing. Add an API key or connect "
       "to the internet for full grammar, tone and explanations.")


def _change(original, suggestion, typ, rule, explanation, hint):
    return {"original": original, "suggestion": suggestion, "type": typ, "rule": rule,
            "explanation": explanation, "hint": hint}


def _wants_an(word: str) -> bool:
    w = word.lower()
    if w.startswith(SILENT_H):
        return True
    if w.startswith(YOU_SOUND) or w + " " in YOU_SOUND:
        return False
    return w[:1] in "aeiou"


def check(text: str, personal: dict | None = None) -> dict:
    typos = dict(BUILTIN)
    typos.update(personal or {})
    toks = TOKEN.findall(text)
    out, changes = [], []
    sentence_start = True
    prev_word, prev_word_idx, prev_raw = None, None, ""

    def is_word(t):
        return bool(re.fullmatch(r"[A-Za-z']+", t))

    for i, tok in enumerate(toks):
        if tok.isspace():
            if "  " in tok and "\n" not in tok:
                changes.append(_change(f"{prev_raw}{tok}", f"{prev_raw} ", "punctuation", "One space between words",
                                       "Two or more spaces in a row look like a typo.", "Look at the gaps between words."))
                tok = " "
            out.append(tok)
            continue
        if not is_word(tok):
            # space before , . ! ? ; :
            if tok in ",.!?;:" and out and out[-1] == " " and prev_word:
                out.pop()
                changes.append(_change(f"{prev_word} {tok}", f"{prev_word}{tok}", "punctuation",
                                       "No space before punctuation",
                                       "Punctuation sits right after the word, with the space after it.",
                                       f"Check the space before â€œ{tok}â€."))
            out.append(tok)
            if tok in ".!?":
                sentence_start = True
            elif tok == "\n":
                sentence_start = True
            continue

        word = prev_raw = tok
        low = word.lower()
        # spelling
        if low in typos:
            fixed = _match_case(word, typos[low])
            changes.append(_change(word, fixed, "spelling", "Spelling", f"â€œ{word}â€ is usually spelled â€œ{fixed}â€.",
                                   "One word here is misspelled."))
            word = fixed
            low = word.lower()
        # I / I'm
        if low in CONTRACTION_I and word != CONTRACTION_I[low]:
            fixed = CONTRACTION_I[low]
            changes.append(_change(word, fixed, "capitalization", "Capital I",
                                   "The pronoun â€œIâ€ is always a capital letter, also in I'm, I've and I'll.",
                                   "Look for the word that means â€œmeâ€."))
            word = fixed
        # repeated word
        elif prev_word and low == prev_word.lower() and low not in ("had", "that") and out and out[-1].isspace():
            changes.append(_change(f"{prev_word} {word}", prev_word, "grammar", "Repeated word",
                                   "The same word appears twice in a row.", "One word is doubled."))
            out.pop()  # drop the space
            prev_word = word
            continue
        # a / an
        if prev_word and prev_word.lower() in ("a", "an") and out and out[-1] == " ":
            want = "an" if _wants_an(word) else "a"
            if prev_word.lower() != want:
                fixed = _match_case(prev_word, want)
                changes.append(_change(f"{prev_word} {word}", f"{fixed} {word}", "grammar", "A or an",
                                       "Use â€œanâ€ before a vowel sound and â€œaâ€ before a consonant sound.",
                                       f"Say â€œ{prev_word} {word}â€ out loud."))
                out[prev_word_idx] = fixed
        # sentence start capital
        if sentence_start and word[:1].islower():
            fixed = word[:1].upper() + word[1:]
            changes.append(_change(word, fixed, "capitalization", "Capital at the start of a sentence",
                                   "Every sentence begins with a capital letter.", "Look at how this sentence starts."))
            word = fixed
        sentence_start = False
        out.append(word)
        prev_word, prev_word_idx = word, len(out) - 1

    result = "".join(out)
    stripped = result.rstrip()
    if len(re.findall(r"[A-Za-z']+", stripped)) >= 4 and stripped[-1:].isalpha() and "\n" not in stripped:
        last = re.findall(r"[A-Za-z']+", stripped)[-1]
        changes.append(_change(last, last + ".", "punctuation", "End with a full stop",
                               "A complete sentence ends with a full stop, question mark or exclamation mark.",
                               "How does the last sentence end?"))
        result = stripped + "." + result[len(stripped):]
    return {"result": result, "changes": changes, "tip": TIP, "score": max(20, 100 - 9 * len(changes)),
            "offline": True}
