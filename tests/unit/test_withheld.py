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


@pytest.mark.parametrize(
    "outgoing",
    [
        "xn--northgate",
        "https://xn--northgate.example/",
        "https://news.example/?q=xn--northgate",
        "XN--NORTHGATE",
        "xn--north-gate",
        "xn--%6eorthgate",
        "%78n--northgate",
        "north%67ate",
        "north%2567ate",
        "N%4F%52THGATE",
        "north%gate",
        "north\u200bgate",
        "ｎｏｒｔｈｇａｔｅ",
        "n.o.r.t.h.g.a.t.e",
    ],
)
def test_decoding_never_hides_a_term(outgoing: str) -> None:
    assert names(outgoing, ["Northgate"])


@pytest.mark.parametrize(
    "outgoing",
    [
        "https://xn--mller-kva.example/",
        "https://XN--MLLER-KVA.example/",
        "https://news.example/?q=m%C3%BCller",
        "https://news.example/?q=m%FCller",
        "mu\u0308ller",
        "muller",
    ],
)
def test_an_accented_term_is_found_in_every_encoding(outgoing: str) -> None:
    assert names(outgoing, ["Müller"])


def test_a_term_that_is_itself_encoded_is_found() -> None:
    assert names("https://müller.example/", ["xn--mller-kva"])
    assert names("unit%67", ["Unit 67"])


@pytest.mark.parametrize("label", ["xn--99999999999", "xn--a-", "xn---", "xn--0"])
def test_a_label_that_does_not_decode_is_read_as_it_stands(label: str) -> None:
    assert names(f"https://{label}.northgate.example/", ["Northgate"])
    assert not names(f"https://{label}.example/", ["Northgate"])


def test_other_text_and_no_terms_pass() -> None:
    assert not names("acme plans", ["Acme Corp"])
    assert not names("anything", [])
