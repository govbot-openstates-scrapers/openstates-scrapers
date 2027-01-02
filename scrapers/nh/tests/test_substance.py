from pathlib import Path
from types import SimpleNamespace

from openstates.scrape import Bill

from ..bills import (
    NHBillScraper,
    bill_text_paragraphs,
    cut_analysis,
    cut_fiscal_note,
    parse_subject_codes,
)

# Saved from gc.nh.gov (2027-01-02): SubjectCodes.txt and SB 18-FN's introduced text.
FIXTURES = Path(__file__).parent / "fixtures"
SB18 = (FIXTURES / "billtext-2027-SB18-introduced.html").read_text(encoding="utf-8")


def test_subject_codes():
    names = parse_subject_codes(
        (FIXTURES / "SubjectCodes.txt").read_text(encoding="utf-8-sig")
    )
    assert names["MIL"] == "Military & Veterans' Affairs"
    assert names["CCP"] == "Crimes, Crim.Proc. & Corr."
    assert names["ENC"] == "Environment - Conservation"


def test_analysis():
    analysis = cut_analysis(bill_text_paragraphs(SB18))
    assert analysis.startswith(
        "This bill:\nI. Makes certain offenses against sports officials"
    )
    assert analysis.endswith("within the offense of sports bribery.")
    assert "Explanation" not in analysis


def test_amended_analysis_and_no_analysis():
    assert cut_analysis(["AMENDED ANALYSIS", "This bill now x.", "- - - -", "y"]) == (
        "This bill now x."
    )
    assert cut_analysis(["AN ACT relative to x.", "1 Section."]) is None


def test_fiscal_note():
    note = cut_fiscal_note(bill_text_paragraphs(SB18))
    assert note.startswith("SB 18-FN- Fiscal Note\nBill As Introduced\n")
    assert "FISCAL IMPACT" in note and "METHODOLOGY" in note
    assert note.splitlines()[-2] == "SOURCE(S)"
    # a bill without -FN prints none
    assert cut_fiscal_note(["ANALYSIS", "This bill x.", "6 Effective Date."]) is None


def test_abstracts_come_from_the_current_html_text():
    s = NHBillScraper.__new__(NHBillScraper)
    s.warning = lambda *a, **k: None
    fetched = []

    def get(url, **kwargs):
        fetched.append((url, kwargs))
        return SimpleNamespace(content=SB18.encode("utf-8"))

    s.get = get
    bill = Bill("SB18", "2027", "x", chamber="upper", classification="bill")
    base = "https://gc.nh.gov/bill_status/legacy/bs2016/"
    bill.add_version_link(
        "Introduced", f"{base}pdf.aspx?id=3132", media_type="application/pdf"
    )
    bill.add_version_link(
        "Introduced",
        f"{base}billText.aspx?sy=2027&v=SI&id=284&txtFormat=html",
        media_type="text/html",
    )
    bill.add_version_link(
        "Amendment: 2027-0001s",
        f"{base}billText.aspx?sy=2027&txtFormat=amend&id=2027-0001s",
        media_type="text/html",
        classification="amendment",
    )
    s.scrape_analysis_and_fiscal_note(bill)
    # one page: the latest bill text, not the amendment; certificates checked
    assert fetched == [(f"{base}billText.aspx?sy=2027&v=SI&id=284&txtFormat=html", {})]
    assert [a["note"] for a in bill.abstracts] == [
        "Analysis (Office of Legislative Services)",
        "Fiscal Note (Office of Legislative Budget Assistant)",
    ]


def test_a_refused_text_page_stops_the_scrape():
    import pytest
    import requests

    s = NHBillScraper.__new__(NHBillScraper)
    s.warning = lambda *a, **k: None

    def get(url, **kwargs):
        raise requests.HTTPError("403 Client Error: Forbidden")

    s.get = get
    bill = Bill("SB18", "2027", "x", chamber="upper", classification="bill")
    bill.add_version_link(
        "Introduced",
        "https://gc.nh.gov/bill_status/legacy/bs2016/billText.aspx?sy=2027&v=SI&id=284&txtFormat=html",
        media_type="text/html",
    )
    with pytest.raises(requests.HTTPError):
        s.scrape_analysis_and_fiscal_note(bill)
    assert bill.abstracts == []
