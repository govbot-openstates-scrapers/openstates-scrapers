from collections import defaultdict

import lxml.html

from ..bills import BILL_OVERVIEW_LINK, BillList, BillTabDetail

BASE = "https://www.leg.state.nv.us/App/NELIS/REL/84th2027"

# Links the 84th (2027) bills tab puts under ".row a": bills, plus the site's
# navigation, which the scraper used to fetch as bills (each one failed after retries).
BILL_LINKS = [
    (f"{BASE}/Bill/12001/Overview", "AB1"),
    (f"{BASE}/Bill/12345/Overview", "SJR2"),
    ("/App/NELIS/REL/84th2027/Bill/7262/Overview", "AB20"),
]
NAV_LINKS = [
    ("https://www.leg.state.nv.us/", "Home"),
    ("https://www.leg.state.nv.us/Privacy.html", "Privacy"),
    (f"{BASE}/Committee/507/Overview", "Legislative Operations and Elections"),
    (f"{BASE}/Legislator/1234/Overview", "Senator"),
    ("/App/NELIS/REL/83rd2025", "83rd (2025) Session"),
    ("https://www.leg.state.nv.us/Session/84th2027/Reports/BillsList.pdf", "PDF"),
]


def make_page():
    page = BillList({"session": "84", "session_slug": "84th2027"})
    page.subject_mapping = defaultdict(list)
    return page


def anchors(links):
    html = "".join(f'<div class="row"><a href="{h}">{t}</a></div>' for h, t in links)
    return lxml.html.fromstring(f"<div>{html}</div>").cssselect(".row a")


def test_bill_links_are_followed():
    page = make_page()
    for (href, ident), a in zip(BILL_LINKS, anchors(BILL_LINKS)):
        result = page.process_item(a)
        assert isinstance(result, BillTabDetail)
        assert result.input.source_url == href
        assert result.input.identifier == ident


def test_navigation_links_are_skipped():
    page = make_page()
    for a in anchors(NAV_LINKS):
        assert page.process_item(a) is None


def test_anchor_without_href_is_skipped():
    page = make_page()
    (a,) = lxml.html.fromstring('<div class="row"><a>AB1</a></div>').cssselect(".row a")
    assert page.process_item(a) is None


def test_pattern_accepts_trailing_slash_and_query():
    assert BILL_OVERVIEW_LINK.search(f"{BASE}/Bill/12001/Overview/")
    assert BILL_OVERVIEW_LINK.search(f"{BASE}/Bill/12001/Overview?x=1")
    assert not BILL_OVERVIEW_LINK.search(f"{BASE}/Bill/12001/Votes")
