import re
from math import log

from app.permissions import Caller
from app.repository import Record, Repository
from app.schemas import FaqOut, FaqsResult, SearchFaqsArgs

# Words too common to show what a question is about.
COMMON = """
a about after all am an and any are as at be been before by can child could daughter
did do does during for from get give have help how i if in is it its kid many may me
much my need of offer on or our please s should son t take tell that the their there
they this to up us want was we what when where which who why will with would you your
"""
STOP_WORDS = set(COMMON.split())
# Everyday words that mean the same as a word in the FAQs.
SYNONYMS = {
    "class": "session",
    "classes": "session",
    "duration": "long",
    "holiday": "break",
    "length": "long",
    "money": "refund",
    "move": "reschedule",
    "pay": "payment",
    "policies": "policy",
    "postpone": "reschedule",
    "program": "programme",
    "reach": "contact",
    "vacation": "break",
}
# An entry must match more than half of what was asked, or we return nothing.
MIN_SCORE = 0.5


def stem(word: str) -> str:
    """Make reschedule, rescheduled and rescheduling count as one word."""
    word = SYNONYMS.get(word, word)
    if word.endswith("ss"):
        return word
    for ending in ("ing", "ed", "es", "s", "e"):
        if word.endswith(ending) and len(word) - len(ending) >= 3:
            return word.removesuffix(ending)
    return word


def split_words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.casefold())


def keywords(text: str) -> set[str]:
    return {stem(word) for word in split_words(text) if word not in STOP_WORDS}


def visible_faqs(repo: Repository, caller: Caller) -> list[Record]:
    """Entries this caller may read, keeping only the newest of repeated questions."""
    newest: dict[str, Record] = {}

    for faq in repo.faqs:
        if faq["audience"] != "all" and caller.role != "coach":
            continue

        question = " ".join(split_words(faq["question"]))
        if question not in newest or faq["updated_at"] > newest[question]["updated_at"]:
            newest[question] = faq

    return list(newest.values())


def search_faqs(repo: Repository, caller: Caller, args: SearchFaqsArgs) -> FaqsResult:
    entries = [
        (faq, keywords(faq["question"]), keywords(faq["answer"]))
        for faq in visible_faqs(repo, caller)
    ]
    query = split_words(args.query)
    wanted = keywords(args.query)
    uses = {w: sum(w in q | a for _, q, a in entries) for w in wanted}
    # A word found in few entries says more than a word found in many.
    weights = {w: log((len(entries) + 1) / max(uses[w], 1)) for w in wanted}
    total = sum(weights.values())
    ranked = []

    for faq, question, answer in entries:
        in_question = wanted & question
        in_answer = wanted & answer - question
        found = sum(weights[w] for w in in_question)
        found += sum(weights[w] for w in in_answer) / 2

        only_here = any(uses[w] == 1 for w in in_question)
        if only_here or (total and found / total > MIN_SCORE):
            extra_words = len(question - wanted)
            exact = split_words(faq["question"]) == query
            ranked.append((not exact, -found, extra_words, faq["faq_id"], faq))

    ranked.sort(key=lambda row: row[:4])
    return FaqsResult(results=[FaqOut.model_validate(row[4]) for row in ranked])
