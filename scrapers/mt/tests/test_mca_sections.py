import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import requests
from openstates.scrape import Bill

from ..bills import MTBillScraper, mca_sections

# Saved from api.legmt.gov (2027-01-02): affectedMcaBillSections for 2025 SB 12 (billId 277)
# and SB 52 (billId 1440, one new section only).
FIXTURES = Path(__file__).parent / "fixtures"


def rows(name):
    return json.loads((FIXTURES / name).read_text())


def scraper(answer):
    s = MTBillScraper.__new__(MTBillScraper)
    s.warning = lambda *a, **k: None
    s.urls = []

    def get(url, **kwargs):
        s.urls.append(url)
        return answer(url)

    s.get = get
    return s


def test_mca_sections():
    assert mca_sections(rows("mca-2025-SB12.json")) == [
        {"section": "18-7-401", "action": "AMEND"},
        {"section": "18-7-402", "action": "AMEND"},
        {"section": "18-7-403", "action": "REPEAL"},
        {"section": "18-7-404", "action": "AMEND"},
        {"section": "18-7-405", "action": "AMEND"},
        {"section": "2-15-1026", "action": "REPEAL"},
    ]
    # a new section has no MCA number yet
    assert mca_sections(rows("mca-2025-SB52.json")) == []
    assert mca_sections([]) == []


def test_citations_and_extras():
    answer = rows("mca-2025-SB12.json")
    s = scraper(lambda url: SimpleNamespace(json=lambda: answer))
    bill = Bill("SB 12", "2025", "x", chamber="upper", classification="bill")
    s.scrape_mca_sections(bill, "277")
    assert s.urls == [
        "https://api.legmt.gov/bills/v1/affectedMcaBillSections/findByBillId?billId=277"
    ]
    assert [c["citation"] for c in bill.citations] == [
        "18-7-401",
        "18-7-402",
        "18-7-403",
        "18-7-404",
        "18-7-405",
        "2-15-1026",
    ]
    assert {c["publication"] for c in bill.citations} == {"Montana Code Annotated"}
    assert {c["citation_type"] for c in bill.citations} == {"proposed"}
    assert bill.extras["mca_sections"][2] == {"section": "18-7-403", "action": "REPEAL"}


def test_no_sections_no_extras():
    answer = rows("mca-2025-SB52.json")
    s = scraper(lambda url: SimpleNamespace(json=lambda: answer))
    bill = Bill("SB 52", "2025", "x", chamber="upper", classification="bill")
    s.scrape_mca_sections(bill, "1440")
    assert bill.citations == [] and "mca_sections" not in bill.extras


def test_a_refusal_stops_the_scrape():
    def refuse(url):
        raise requests.HTTPError("403 Client Error: Forbidden")

    s = scraper(refuse)
    bill = Bill("SB 12", "2025", "x", chamber="upper", classification="bill")
    with pytest.raises(requests.HTTPError):
        s.scrape_mca_sections(bill, "277")
