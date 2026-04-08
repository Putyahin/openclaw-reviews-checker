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
    'January','February','March','April','May','June','July',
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
    'Tripadvisor','Google','Booking','Expedia','Airbnb',
    'Mr','Mrs','Ms','Miss','Dr','Sir','Madam',
    'Guest','Guests','Family','Couple',
}

# Lowercase-only stop words for easier comparison after title-casing candidates.
SKIP_LOWER = {word.lower() for word in SKIP}

# Common capitalized words seen in review prose that are still not names.
NON_NAME_WORDS = {
    'absolutely', 'actually', 'again', 'all', 'always', 'anyone', 'anything',
    'arrivals', 'beautifully', 'breakfast', 'brilliantly', 'certainly',
    'checkin', 'checkout', 'cleanliness', 'comfort', 'communication',
    'cocktails', 'complimentary', 'concierge', 'conference', 'connection', 'contribution',
    'courtesy', 'department', 'disappointed', 'dublin', 'efficiently',
    'deserves',
    'especially', 'everyone', 'everything', 'exceptionally', 'facilities',
    'favourite', 'favorites', 'friendliness', 'generally', 'grateful',
    'helpfully', 'hospitality', 'however', 'immediately', 'incredible',
    'indeed', 'information', 'initially', 'kindly', 'location',
    'management', 'memorable', 'notable', 'particularly', 'pleasantly', 'professionalism',
    'quality', 'quickly', 'recommendation', 'respectfully', 'restaurant',
    'service', 'smoothly', 'special', 'spotlessly', 'support', 'surprisingly',
    'thankfully', 'thoughtfully', 'tripadvisor', 'venue', 'warmly',
    'weekend', 'wonderfully',
}

# Some English words are valid names too, so keep a short allowlist for hotel-review contexts.
ALLOWED_AMBIGUOUS_NAMES = {
    'Amber', 'April', 'Ariel', 'Bella', 'Chase', 'Faith', 'Grace', 'Hope',
    'Jack', 'Leo', 'May', 'Mark', 'Rose', 'Summer',
}

NAME_PART = r'(?-i:(?:[A-Z][a-z]{2,}|[A-Z]{2,3}))'
NAME_RE = rf'{NAME_PART}(?:\s+{NAME_PART}){{0,2}}'

# Patterns that strongly suggest a name follows or precedes
NAME_PATTERNS = [
    # Passive: "helped by / served by / service by / greeted by Name"
    r'(?:spoke(?:\s+to)?|speak(?:\s+to)?|talked(?:\s+to)?|chatted(?:\s+to)?'
    r'|dealt(?:\s+with)?|helped\s+by|assisted\s+by|served\s+by|service\s+by'
    r'|greeted\s+by|welcomed\s+by|met\s+by)\s+(' + NAME_RE + r')',

    # Active: "Name helped / sorted / checked / assisted us"
    r'(' + NAME_RE + r')\s+(?:helped|assisted|checked|sorted|arranged|handled'
    r'|organised|organized|upgraded|escorted|welcomed|greeted|served'
    r'|looked\s+after|took\s+care|went\s+above|went\s+out\s+of)',

    # Gratitude / shoutouts
    r'(?:credit\s+to|thanks\s+to|thank(?:\s+you)?\s+(?:to\s+)?|shout\s*out\s+to'
    r'|kudos\s+to|mention\s+to|in\s+particular'
    r'|particularly|especially(?:\s+to)?|ask\s+for|request)[,\s]+(' + NAME_RE + r')',

    # "Thank you X for..."
    r'thank(?:\s+you)?\s+(' + NAME_RE + r')\s+for\b',

    # "Notable Julio" / "Notably Giuliana"
    r'(?:notable|notably)\s+(' + NAME_RE + r')',

    # Role + name
    r'(?:manager|receptionist|concierge|bartender|waiter|waitress'
    r'|chef|porter|valet|host|hostess|coordinator|director'
    r'|supervisor|team\s+member|member\s+of\s+staff|lobby\s+manager)\s+(' + NAME_RE + r')',

    # Name at front desk / location
    r'(' + NAME_RE + r')\s+(?:at|on)\s+(?:the\s+)?(?:front\s+desk|reception|bar|restaurant|spa)',

    # Name followed by a hotel role
    r'(' + NAME_RE + r')\s+(?:,?\s+)?(?:an?\s+)?(?:\w+\s+){0,5}'
    r'(?:waiter|server|host|manager|receptionist|concierge|chef|porter|bartender)\b',

    # Name + positive quality (extended adjective/noun list, incl. superlatives)
    r'(' + NAME_RE + r')(?:[,\s]+who)?\s+(?:was|were|is|are|has\s+been|have\s+been)\s+(?:\w+\s+){0,2}'
    r'(?:helpful|friendly|kind|wonderful|amazing|fantastic|brilliant|attentive|professional'
    r'|accommodating|lovely|welcoming|warm(?:est)?|exceptional|outstanding|superb|delight(?:ful)?|charming'
    r'|efficient|knowledgeable|courteous|gracious|polite|hospitable|respectful|pleasant|caring'
    r'|gem|star|credit|legend|impressive)',

    # Name went above and beyond
    r'(' + NAME_RE + r')\s+(?:exceeded|made\s+(?:our|my|the)\s+stay)',

    # "called/named Name"
    r'(?:called|named)\s+(' + NAME_RE + r')',

    # "speak with/to Name" / "look for Name" / "see Name"
    r'(?:speak\s+(?:with|to)|look\s+for|see)\s+(' + NAME_RE + r')',

    # "service from Name" / "expertise from Name"
    r'(?:service|expertise|help|assistance|welcome)\s+from\s+(' + NAME_RE + r')',
]

LIST_PATTERNS = [
    # "X, Y and Z are taking care of you..."
    r'((?:' + NAME_RE + r'\s*(?:,\s*|\s+and\s+))+'
    + NAME_RE + r')\s+are\s+taking\s+care\b',

    # "X and Y took great care of us"
    r'((?:' + NAME_RE + r'\s*(?:,\s*|\s+and\s+))+'
    + NAME_RE + r')\s+took\s+great\s+care\b',

    # "our servers Cedric and JM who..."
    r'our\s+servers?\s+((?:' + NAME_RE + r'\s*(?:,\s*|\s+and\s+))+'
    + NAME_RE + r')\s+who\b',

    # "Joe and Vitalii are impressive"
    r'((?:' + NAME_RE + r'\s*(?:,\s*|\s+and\s+))+'
    + NAME_RE + r')\s+(?:is|are|was|were)\s+(?:\w+\s+){0,2}'
    r'(?:impressive|attentive|helpful|friendly|professional|excellent|superb)\b',

    # "they are - Jenny, Natalia, Sam and Paolo"
    r'they\s+are\s*[-:]\s*((?:' + NAME_RE + r'\s*(?:,\s*|\s+and\s+))+'
    + NAME_RE + r')',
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
            candidate = normalize_candidate_name(m.group(1))
            if is_valid_name(candidate):
                found.append(candidate)
    for pat in LIST_PATTERNS:
        for m in re.finditer(pat, text, re.IGNORECASE):
            found.extend(extract_name_list(m.group(1)))
    return list(dict.fromkeys(found))


def normalize_candidate_name(raw):
    parts = []
    for part in re.split(r'\s+', raw.strip()):
        clean = re.sub(r'^[^A-Za-z]+|[^A-Za-z]+$', '', part)
        if not clean:
            continue
        if re.fullmatch(r'[A-Z]{2,3}', clean):
            parts.append(clean)
        else:
            parts.append(clean.title())
    return ' '.join(parts)


def extract_name_list(segment):
    names = []
    for raw in re.findall(NAME_RE, segment):
        candidate = normalize_candidate_name(raw)
        if is_valid_name(candidate):
            names.append(candidate)
    return names


def is_valid_name(name):
    if len(name) < 2 or len(name) > 40:
        return False
    parts = name.split()
    if not parts or len(parts) > 3:
        return False

    return all(is_valid_name_part(part) for part in parts)


def is_valid_name_part(part):
    if re.fullmatch(r'[A-Z]{2,3}', part):
        return True
    if len(part) < 3 or len(part) > 20:
        return False
    if not re.fullmatch(r'[A-Z][a-z]+', part):
        return False

    lower = part.lower()
    if part in ALLOWED_AMBIGUOUS_NAMES:
        return True
    if lower in SKIP_LOWER or lower in NON_NAME_WORDS:
        return False
    if lower.endswith('tion') or lower.endswith('ment') or lower.endswith('tails'):
        return False
    if lower.endswith('ly') or lower.endswith('ing'):
        return False

    return True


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
        response_lines = []
        in_response = False
        for line in lines[1:]:
            line = line.strip()
            if not line:
                continue
            if re.match(r'^Response from\b', line, re.I):
                in_response = True
                continue
            if re.match(r'\d+ contribution|of 5 bubbles|Read more|Hotel\'s favourite|^Value$|^Rooms$|^Location$|^Cleanliness$|^Service$|^Sleep Quality$', line, re.I):
                continue
            if re.match(r'\[.*\]\(https?://', line):  # linked title
                continue
            if re.match(r'!\[.*\]\(https?://', line):  # image markdown
                continue
            if in_response:
                response_lines.append(line)
            else:
                text_lines.append(line)
        text = ' '.join(text_lines)
        response_text = ' '.join(response_lines)
        if text and len(text) > 40:
            page_reviews.append({'text': text, 'response_text': response_text, 'date': d})
    return page_reviews


def merge_review_names(review_text, response_text=''):
    guest_names = extract_names(review_text)
    if not response_text:
        return guest_names

    response_names = extract_names(response_text)
    if not response_names:
        return guest_names

    merged = list(guest_names)
    mentioned_names = extract_confirmed_response_names(response_text)

    if guest_names:
        for response_name in response_names:
            if any(names_match(response_name, guest_name) for guest_name in guest_names):
                merged.append(response_name)
    elif len(mentioned_names) == 1:
        merged.extend(mentioned_names)

    return list(dict.fromkeys(merged))


def extract_confirmed_response_names(response_text):
    confirmed = []
    patterns = [
        r'(' + NAME_RE + r')\s+in\s+particular\s+whom\s+you\s+kindly\s+mentioned',
        r'(' + NAME_RE + r')\s+whom\s+you\s+kindly\s+mentioned',
        r'(' + NAME_RE + r')\s+in\s+particular',
    ]
    for pat in patterns:
        for m in re.finditer(pat, response_text, re.IGNORECASE):
            candidate = normalize_candidate_name(m.group(1))
            if is_valid_name(candidate):
                confirmed.append(candidate)
    return list(dict.fromkeys(confirmed))


def names_match(left, right):
    left_norm = left.lower().replace(' ', '')
    right_norm = right.lower().replace(' ', '')
    return SequenceMatcher(None, left_norm, right_norm).ratio() >= 0.72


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
    # If a full name and its uppercase initials both appear, attribute the initials to the full name.
    full_names = [name for name in result if ' ' in name]
    initials_map = {}
    for full_name in full_names:
        initials = ''.join(part[0] for part in full_name.split())
        initials_map.setdefault(initials, []).append(full_name)
    for initials, full_name_matches in initials_map.items():
        if len(full_name_matches) == 1 and initials in result:
            result[full_name_matches[0]] += result.pop(initials)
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
        for name in merge_review_names(r['text'], r.get('response_text', '')):
            counter[name] += 1

    counter = normalize_names(counter)
    top = counter.most_common(10)

    lines = ["BEGIN_HERB_OUTPUT", f"🌿 Top 10 names — {start.strftime('%B %Y')}", ""]
    if top:
        for i, (name, count) in enumerate(top, 1):
            lines.append(f"{i}. {name} — {count} mention{'s' if count != 1 else ''}")
    else:
        lines.append("No staff names found in reviews.")
    lines += ["", f"📊 {note}", "END_HERB_OUTPUT"]
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
