import time
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, field_validator

app = FastAPI(title="Page Pulse")

# CORS: lets your frontend (served separately) call this API from the browser
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class AuditRequest(BaseModel):
    url: str

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        v = v.strip()
        parsed = urlparse(v)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("URL must include http:// or https:// and a valid domain")
        return v


@app.get("/")
def root():
    # Sanity check route so you know the API is alive when deployed
    return {"status": "Page Pulse API is running"}


@app.post("/audit")
def audit(payload: AuditRequest):
    url = payload.url

    # --- Fetch the page, timing it ourselves ---
    start = time.time()
    try:
        resp = requests.get(
            url,
            timeout=8,
            headers={"User-Agent": "PagePulse/1.0"},
            allow_redirects=True,
        )
    except requests.exceptions.Timeout:
        raise HTTPException(status_code=408, detail="Request timed out fetching the URL")
    except requests.exceptions.ConnectionError:
        raise HTTPException(status_code=400, detail="Could not connect to that URL")
    except requests.exceptions.RequestException as e:
        raise HTTPException(status_code=400, detail=f"Failed to fetch URL: {e}")

    elapsed_ms = round((time.time() - start) * 1000, 1)

    # --- Handle non-HTML responses (PDFs, JSON APIs, images, etc.) ---
    content_type = resp.headers.get("Content-Type", "")
    if "text/html" not in content_type:
        return {
            "url": url,
            "final_url": resp.url,
            "status_code": resp.status_code,
            "response_time_ms": elapsed_ms,
            "content_type": content_type,
            "error": "Response is not HTML — no page content to audit",
        }

    # --- Parse HTML ---
    soup = BeautifulSoup(resp.text, "html.parser")

    title_tag = soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else None

    meta_desc_tag = soup.find("meta", attrs={"name": "description"})
    meta_description = meta_desc_tag.get("content", "").strip() if meta_desc_tag else None

    h1_count = len(soup.find_all("h1"))

    images = soup.find_all("img")
    images_missing_alt = sum(1 for img in images if not img.get("alt", "").strip())

    # Rough word count: visible text only, strip scripts/styles first
    for tag in soup(["script", "style"]):
        tag.decompose()
    text = soup.get_text(separator=" ")
    word_count = len(text.split())

    return {
        "url": url,
        "final_url": resp.url,
        "status_code": resp.status_code,
        "response_time_ms": elapsed_ms,
        "title": title,
        "meta_description": meta_description,
        "h1_count": h1_count,
        "images_total": len(images),
        "images_missing_alt": images_missing_alt,
        "approx_word_count": word_count,
    }
