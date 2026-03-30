#!/usr/bin/env python3
"""
/herb — Herbert Park Hotel TripAdvisor staff name extractor.
Finds top 10 staff names mentioned in reviews from the current month.
"""

import sys, re, json, subprocess, os
from datetime import date, datetime, timedelta
from collections import Counter
from difflib import SequenceMatcher

# Auto-install dependencies
def _ensure():
    try:
        import requests
    except ImportError:
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-q', 'requests'])
_ensure()

import requests

FIRECRAWL_API_KEY = os.environ.get('FIRECRAWL_API_KEY', '')
FIRECRAWL_BASE_URL = 'https://api.firecrawl.dev'


URL = "https://www.tripadvisor.ie/Hotel_Review-g186605-d214540-Reviews-Herbert_Park_Hotel_Park_Residence-Dublin_County_Dublin.html"

SESSION_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
    'Accept-Language': 'en-IE,en;q=0.9',
    'Accept-Encoding': 'gzip, deflate, br',
    'Connection': 'keep-alive',
    'Upgrade-Insecure-Requests': '1',
    'Sec-Fetch-Dest': 'document',
    'Sec-Fetch-Mode': 'navigate',
    'Sec-Fetch-Site': 'none',
}

# Words that look like names but aren't
SKIP = {
    'The','A','An','We','I','My','Our','They','It','He','She','You',
    'This','That','His','Her','Its','Their',
    'Hotel','Room','Staff','Service','Bar','Restaurant','Spa','Park',
    'Pool','Gym','Dublin','Ireland','Herbert','Berkeley','Merrion',
    'Check','Front','Desk','Manager','Reception','Suite','Floor',
    'Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday',
    'January','February','March','April','June','July',
    'August','September','October','November','December',
    'Very','Really','Great','Good','Nice','Amazing','Excellent',
    'Beautiful','Lovely','Perfect','Wonderful','Fantastic','Super',
    'Would','Could','Should','Will','Had','Have','Has','Was','Were',
    'Also','Even','Just','Only','However','Although','When','Where','Which',
    'Thanks','Thank','Highly','Recommend','Overall','Best','Never',
    'Breakfast','Dinner','Lunch','Food','Menu','Drink',
    'King','Queen','Twin','Double','Standard','Executive',
    'Irish','City','Centre','Center',
    'First','Second','Third','Next','Last','Every',
    'Night','Day','Week','Month','Year','Morning','Evening',
    'Trip','Stay','Visit','Experience','Time',
    'Well','Then','With','From','Into','Over','Under',
    'After','Before','About','Above','Between','During',
    'Within','Along','Around','Behind','Beyond','Despite',
    'Inside','Near','Off','Out','Outside','Since',
    'Unless','Until','Upon','While','Whether',
    'And','Or','But','Not','For','Nor','Yet','So',
    'Who','Whom','What','How','Why','Where','When',
    'Team','Itself','Welcome','Appreciate','Appreciated','Give','Given',
    'Recommend','Recommended','Amazing','Wonderful','Fantastic',
    'Helpful','Friendly','Professional','Brilliant','Attentive',
    'Accommodating','Excellent','Outstanding','Exceptional',
    'Definitely','Absolutely','Completely','Especially','Particularly',
}

# Patterns that strongly suggest a name follows or precedes
NAME_PATTERNS = [
    # Passive: "helped by / served by / service by / greeted by Name"
    r'(?:spoke(?:\s+to)?|speak(?:\s+to)?|talked(?:\s+to)?|chatted(?:\s+to)?'
    r'|dealt(?:\s+with)?|helped\s+by|assisted\s+by|served\s+by|service\s+by'
    r'|greeted\s+by|welcomed\s+by|met\s+by)\s+([A-Z][a-z]{2,})',

    # Active: "Name helped / sorted / checked / assisted us"
    r'([A-Z][a-z]{2,})\s+(?:helped|assisted|checked|sorted|arranged|handled'
    r'|organised|organized|upgraded|escorted|welcomed|greeted|served'
    r'|looked\s+after|took\s+care|went\s+above|went\s+out\s+of)',

    # Gratitude / shoutouts
    r'(?:credit\s+to|thanks\s+to|thank(?:\s+you)?\s+(?:to\s+)?|shout\s*out\s+to'
    r'|kudos\s+to|mention\s+(?:to|for)|in\s+particular'
    r'|particularly|especially(?:\s+to)?|ask\s+for|request)[,\s]+([A-Z][a-z]{2,})',

    # Role + name
    r'(?:manager|receptionist|concierge|bartender|waiter|waitress'
    r'|chef|porter|valet|host|hostess|coordinator|director'
    r'|supervisor|team\s+member|member\s+of\s+staff)\s+([A-Z][a-z]{2,})',

    # Name at front desk / location
    r'([A-Z][a-z]{2,})\s+(?:at|on)\s+(?:the\s+)?(?:front\s+desk|reception|bar|restaurant|spa)',

    # Name + positive quality (extended adjective/noun list, incl. superlatives)
    r'([A-Z][a-z]{2,})(?:[,\s]+who)?\s+(?:was|were|is|are|has\s+been|have\s+been)\s+(?:\w+\s+){0,2}'
    r'(?:helpful|friendly|kind|wonderful|amazing|fantastic|brilliant|attentive|professional'
    r'|accommodating|lovely|welcoming|warm(?:est)?|exceptional|outstanding|superb|delight(?:ful)?|charming'
    r'|efficient|knowledgeable|courteous|gracious|polite|hospitable|respectful|pleasant|caring'
    r'|gem|star|credit|legend)',

    # Name went above and beyond
    r'([A-Z][a-z]{2,})\s+(?:exceeded|made\s+(?:our|my|the)\s+stay)',

    # "called/named Name"
    r'(?:called|named)\s+([A-Z][a-z]{2,})',

    # "speak with/to Name" / "look for Name"
    r'(?:speak\s+(?:with|to)|look\s+for)\s+([A-Z][a-z]{2,})',
]


def month_range():
    today = date.today()
    start = today.replace(day=1)
    return start, today


def parse_date(s):
    if not s:
        return None
    s = re.sub(r'(?i)(reviewed|written)\s+', '', s).strip()
    today = date.today()

    # Relative
    m = re.match(r'(\d+)\s+days?\s+ago', s, re.I)
    if m:
        return today - timedelta(days=int(m.group(1)))
    if re.match(r'yesterday', s, re.I):
        return today - timedelta(days=1)
    if re.match(r'today', s, re.I):
        return today
    if re.match(r'a?\s*week\s+ago', s, re.I):
        return today - timedelta(weeks=1)

    # Absolute
    for fmt in ['%B %d, %Y', '%b %d, %Y', '%d %B %Y', '%d %b %Y', '%Y-%m-%d', '%B %Y', '%b %Y']:
        try:
            return datetime.strptime(s.strip(), fmt).date()
        except ValueError:
            pass
    # Day+month without year (e.g. "18 Mar") — assume current year
    for fmt in ['%d %b', '%d %B']:
        try:
            d = datetime.strptime(s.strip(), fmt)
            return d.replace(year=date.today().year).date()
        except ValueError:
            pass
    return None


def extract_names(text):
    found = []
    for pat in NAME_PATTERNS:
        for m in re.finditer(pat, text, re.IGNORECASE):
            raw = m.group(1).strip().title()
            for word in raw.split():
                if (len(word) >= 3
                        and word not in SKIP
                        and re.match(r'^[A-Z][a-z]+$', word)):
                    found.append(word)
    return found


def page_url(n):
    if n == 0:
        return URL
    return URL.replace('-Reviews-', f'-Reviews-or{n * 10}-')


def fetch_html(url):
    """Fetch page HTML via Firecrawl if configured, otherwise direct HTTP."""
    if FIRECRAWL_BASE_URL and FIRECRAWL_API_KEY:
        try:
            resp = requests.post(
                f"{FIRECRAWL_BASE_URL}/v1/scrape",
                headers={
                    'Authorization': f'Bearer {FIRECRAWL_API_KEY}',
                    'Content-Type': 'application/json',
                },
                json={'url': url, 'formats': ['markdown']},
                timeout=60,
            )
            resp.raise_for_status()
            data = resp.json()
            return data.get('data', {}).get('markdown', ''), None
        except Exception as e:
            return None, f"Firecrawl error: {e}"
    else:
        try:
            session = requests.Session()
            session.headers.update(SESSION_HEADERS)
            resp = session.get(url, timeout=20)
            resp.raise_for_status()
            return resp.text, None
        except Exception as e:
            return None, str(e)


def parse_markdown_reviews(markdown):
    """Parse reviews from Firecrawl markdown output."""
    page_reviews = []
    # Each review block starts after "wrote a review <date>"
    chunks = re.split(r'wrote a review ', markdown)
    for chunk in chunks[1:]:
        lines = chunk.strip().splitlines()
        if not lines:
            continue
        date_str = lines[0].strip()
        d = parse_date(date_str)
        # Review text: skip header lines (contributions, bubbles, title link, "Read more")
        text_lines = []
        skip_next = False
        for line in lines[1:]:
            line = line.strip()
            if not line:
                continue
            if re.match(r'\d+ contribution|of 5 bubbles|Read more|Hotel\'s favourite|^Value$|^Rooms$|^Location$|^Cleanliness$|^Service$|^Sleep Quality$', line, re.I):
                continue
            if re.match(r'\[.*\]\(https?://', line):  # linked title
                continue
            text_lines.append(line)
        text = ' '.join(text_lines)
        if text and len(text) > 40:
            page_reviews.append({'text': text, 'date': d})
    return page_reviews


def scrape():
    all_reviews = []
    pages_fetched = 0

    for page in range(10):
        html, err = fetch_html(page_url(page))
        if err or not html:
            if page == 0:
                return None, None, err or 'Failed to fetch page'
            break

        page_reviews = parse_markdown_reviews(html)

        if not page_reviews:
            break

        pages_fetched += 1
        all_reviews.extend(page_reviews)

        # Stop paginating if all dates on this page are before this month
        start, _ = month_range()
        dated = [r['date'] for r in page_reviews if r['date']]
        if dated and all(d < start for d in dated):
            break

    return all_reviews, pages_fetched, None


def normalize_names(counter):
    """Merge variant spellings using fuzzy string similarity (e.g. Vitaly/Vitalii/Vitaliy)."""
    if not counter:
        return counter
    # Process names highest-count first so the canonical form is the most-mentioned spelling
    names = sorted(counter.keys(), key=lambda n: -counter[n])
    assigned = {}  # name -> canonical
    for canonical in names:
        if canonical in assigned:
            continue
        assigned[canonical] = canonical
        for other in names:
            if other in assigned:
                continue
            ratio = SequenceMatcher(None, canonical.lower(), other.lower()).ratio()
            if ratio >= 0.72 and abs(len(canonical) - len(other)) <= 3:
                assigned[other] = canonical
    result = Counter()
    for name, count in counter.items():
        result[assigned[name]] += count
    return result


def main():
    start, end = month_range()
    reviews, pages_fetched, err = scrape()

    if err or not reviews:
        print("TripAdvisor is blocking automated access. To fix this, add a Firecrawl API key "
              "(free tier at firecrawl.dev) to your .env as FIRECRAWL_API_KEY=... and restart the container.")
        return

    # Filter to current month; fall back to all if none found
    month_reviews = [r for r in reviews if r['date'] and start <= r['date'] <= end]
    if month_reviews:
        note = f"Based on {len(month_reviews)} review(s) across {pages_fetched} page(s) for {start:%B %Y}."
    else:
        month_reviews = reviews
        note = (f"No reviews found for {start:%B %Y}. "
                f"Showing results from all {len(reviews)} available review(s) across {pages_fetched} page(s).")

    counter = Counter()
    for r in month_reviews:
        for name in extract_names(r['text']):
            counter[name] += 1

    counter = normalize_names(counter)
    top = counter.most_common(10)

    lines = [f"🌿 Top 10 names — {start.strftime('%B %Y')}", ""]
    if top:
        for i, (name, count) in enumerate(top, 1):
            lines.append(f"{i}. {name} — {count} mention{'s' if count != 1 else ''}")
    else:
        lines.append("No staff names found in reviews.")
    lines += ["", f"📊 {note}"]
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
