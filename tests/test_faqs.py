import pytest

from tests.conftest import code


def faq_ids(response):
    return [faq["faq_id"] for faq in response["data"]["results"]]


@pytest.mark.parametrize(
    ("query", "best", "outdated"),
    [
        ("How do I reschedule a session?", "F017", "F002"),
        ("rescheduling rules", "F017", "F002"),
        ("can I get a refund", "F018", "F003"),
        ("can I get my money back if we leave in March", "F018", "F003"),
    ],
)
def test_only_the_newest_policy_is_returned(call, query, best, outdated):
    ids = faq_ids(call("search_faqs", "P001", query=query))

    assert ids[0] == best
    assert outdated not in ids


@pytest.mark.parametrize(
    ("query", "best"),
    [
        ("how long is a mentor session", "F004"),
        ("what if my child missed a session", "F005"),
        ("when are the workshops", "F009"),
        ("is there a winter holiday", "F016"),
        ("sibling discount", "F015"),
        ("can I change my mentor?", "F010"),
    ],
)
def test_best_match_comes_first(call, query, best):
    assert faq_ids(call("search_faqs", "ST004", query=query))[0] == best


@pytest.mark.parametrize("caller", ["P001", "ST001"])
@pytest.mark.parametrize(
    "query",
    ["What retention discount can a coach offer?", "What is the escalation SLA?"],
)
def test_internal_entries_are_hidden_from_families(call, caller, query):
    ids = faq_ids(call("search_faqs", caller, query=query))

    assert not {"F020", "F021"} & set(ids)


def test_coach_can_read_internal_entries(call):
    assert faq_ids(call("search_faqs", "C02", query="escalation SLA"))[0] == "F021"


@pytest.mark.parametrize(
    "query",
    ["lunar geology", "school bus timings", "how much is the programme fee", "what is"],
)
def test_no_answer_is_an_empty_list(call, query):
    assert faq_ids(call("search_faqs", "ST001", query=query)) == []


def test_blank_query_is_refused(call):
    assert code(call("search_faqs", "ST001", query="   ")) == "invalid_request"
