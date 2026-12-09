import asyncio, json
from crawler.parser import parse_page
from competitor.analyzer import select_competitors, compare_sites, content_gaps, analyze_competitors
from audit.auditor import run_onpage_audit

OWN = """<html><head><title>Acme CRM</title></head><body><h1>Acme CRM</h1>
<p>We empower businesses to unlock synergy and supercharge their growth with our robust, cutting-edge platform today.</p>
<h2>Features</h2><p>Acme tracks contacts and deals in one place for your team.</p>
<h2>Integrations</h2><p>Connect Acme to the tools your team already uses every single day.</p></body></html>"""

def rival(name, extra_headings="", qa=None, g2=True):
    qa_html = "".join(f"<h3>{q}</h3><p>{a}</p>" for q, a in (qa or []))
    return f"""<html><head><title>{name} CRM</title>
<script type="application/ld+json">{{"@type":"Organization"}}</script></head><body><h1>{name}</h1>
<p>{name} is a CRM that tracks leads and deals for small sales teams of two to twenty people.</p>
<p>Setup takes about ten minutes. Teams use it to follow up on every open deal and send reminders.</p>
<h2>Pricing</h2><p>{name} has a free plan for up to 5 users. The Pro plan costs $15 per user per month.</p>
<h2>Security and compliance</h2><p>Data is encrypted at rest and in transit across all plans.</p>
<h2>Integrations</h2><p>Connects with Gmail and Slack.</p>{extra_headings}
{"<h2>Reviews</h2><p>Rated 4.8/5 on G2 from 500 reviews. Trusted by 2,000+ teams.</p><a href='https://www.g2.com/products/x'>G2</a>" if g2 else ""}
<h2>FAQ</h2>{qa_html}</body></html>"""

QA_A = [("Is RivalA free?", "Yes. RivalA has a free plan for up to 5 users."),
        ("Does RivalA have an API?", "Yes, a REST API is included on every plan."),
        ("How long does setup take?", "Setup takes about ten minutes for most teams."),
        ("Can I import data from Excel?", "Yes, upload a CSV or Excel file and map the columns.")]
QA_B = [("Is RivalB free?", "Yes, RivalB has a free tier with limited deals."),
        ("Does RivalB have an API?", "Yes, there is a documented REST API."),
        ("Who is RivalB for?", "Small sales teams of two to twenty people.")]
PAGES = {
  "rival-a.com": parse_page(rival("RivalA", qa=QA_A)),
  "rival-b.com": parse_page(rival("RivalB", extra_headings="<h2>Customer stories</h2><p>See how teams grow with RivalB every month.</p>", qa=QA_B)),
}
OWN_P = parse_page(OWN)


R = lambda pos, url, title="t": {"position": pos, "url": url, "title": title, "snippet": ""}
RESULTS = [R(1, "https://www.reddit.com/r/crm/comments/1"), R(2, "https://rival-a.com/crm"), R(3, "https://www.g2.com/categories/crm"),
           R(4, "https://rival-b.com/"), R(5, "https://rival-c.com/")]