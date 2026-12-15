"""A withheld term is found however it is written in an outgoing query or address."""

import pytest

from novirhyza_quoin.withheld import names


@pytest.mark.parametrize(
    "outgoing",
    [
        "news about Acme Corp",
        "ACME-CORP results",
        "acmecorp",
        "https://news.example/acme_corp/today",
        "https://news.example/?q=acme%20corp",
        "https://news.example/?q=acme%2520corp",
        "https://news.example/?q=acme+corp",
        "https://news.example/%61cme-corp",
        "Ácme Córp",
    ],
)
def test_a_term_is_found(outgoing: str) -> None:
    assert names(outgoing, ["other", "Acme Corp"])


def test_a_term_is_found_in_the_ascii_form_of_a_host_name() -> None:
    assert names("https://xn--mller-kva.example/", ["Müller"])


def test_other_text_and_no_terms_pass() -> None:
    assert not names("acme plans", ["Acme Corp"])
    assert not names("anything", [])
