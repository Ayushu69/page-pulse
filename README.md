# Page Pulse

A small web tool that audits any URL — fetches the page and reports HTTP status, response time, title, meta description, H1 count, images missing alt text, and approximate word count.

**Live app:** https://ayushu69.github.io/page-pulse/
**Live API:** https://page-pulse-fl1n.onrender.com

Built for the Digital Heroes SDE Internship Qualification Task.

---

## Setup

### Backend
```bash
cd backend
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # macOS/Linux

pip install -r requirements.txt
uvicorn main:app --reload
```
Runs at `http://localhost:8000`. Interactive API docs at `http://localhost:8000/docs`.

### Frontend
Open `docs/index.html` directly in a browser, or serve it with any static server. By default it points at the deployed Render backend — change the `API_BASE` constant near the top of the `<script>` block to `http://localhost:8000` to test against a local backend instead.

### Tests
```bash
cd backend
pytest test_main.py -v
```

---

## API Contract

### `POST /audit`

**Request body:**
```json
{ "url": "https://example.com" }
```

**Success response (HTML page):**
```json
{
  "url": "https://example.com",
  "final_url": "https://example.com/",
  "status_code": 200,
  "response_time_ms": 192.9,
  "title": "Example Domain",
  "meta_description": "...",
  "h1_count": 1,
  "images_total": 3,
  "images_missing_alt": 1,
  "approx_word_count": 250
}
```

**Non-HTML response** (e.g. a JSON API, a PDF):
```json
{
  "url": "...",
  "final_url": "...",
  "status_code": 200,
  "response_time_ms": 97.5,
  "content_type": "application/json",
  "error": "Response is not HTML — no page content to audit"
}
```

**Error responses:**
| Status | Cause |
|---|---|
| `422` | URL is malformed (missing scheme/domain) |
| `400` | Domain doesn't resolve / connection refused |
| `408` | Request timed out (8s limit) |

`final_url` reflects where the request actually landed after following any redirects — it can differ from the `url` you sent (see design decision #2 below).

---

## Design Decisions

**1. Timeouts as a first-class failure mode, not an edge case.**
Auditing `https://www.irctc.co.in` returns a `408`, even though the site loads fine in a browser. IRCTC's anti-bot protection stalls non-browser clients like a bare `requests.get()` call — no JS execution, no browser-like session history. Rather than letting this hang indefinitely, an 8-second timeout with a dedicated `except Timeout` branch returns a clean error. This is a realistic scenario, not a hypothetical: several real sites behave this way toward automated tools.

**2. Surfacing the real redirect chain via `final_url`.**
Auditing `http://google.com` returns `final_url: http://www.google.com/` — and critically, verified via `curl -IL`, the server-side chain *never actually reaches https*. Browsers hide this because major domains are hardcoded into a browser-level HTTPS-preload list; a raw HTTP client has no knowledge of that list and shows the real server behavior. Added `final_url` (from `requests`' `resp.url`) so the report reflects where a URL actually resolves, not just what the user typed — verified as correct against a control case (`neverssl.com`, which has no redirect and correctly shows identical `url`/`final_url`).

**3. Counting all `<img>` tags, not just "obvious" content images.**
Auditing a Wikipedia article returns `images_total: 11` versus roughly 4 that look like content photos to a human skimmer — the rest are UI icons (edit pencils, infobox flags, sidebar icons), which are still real `<img>` tags in the DOM. Chose the unambiguous definition (every `<img>` tag) over a heuristic content-vs-decorative filter, since any such filter (by size, by class name) would be guesswork without a clearer spec. Given more time, a `min-width`/`min-height` threshold or `role="presentation"` exclusion would approximate "content images" more precisely.

---

## What I'd change with another day
- Filter `images_missing_alt` to exclude decorative/UI images (see decision #3)
- Add a small in-memory cache to avoid re-fetching the same URL within a short window
- Retry once with a browser-like `User-Agent` on timeout, since some sites (like IRCTC) throttle based on that header
