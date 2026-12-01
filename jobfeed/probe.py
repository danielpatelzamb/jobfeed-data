"""A few polite requests that show why a reader finds nothing: what Google's results page and some Taleo sites send
back. robots.txt is honored; nothing is saved. Run: python -m jobfeed.probe"""
from __future__ import annotations

import re
import sys

import requests

from jobfeed import careers
from jobfeed.sources import BoardError

TALEO = ["https://aarcorp.taleo.net", "https://acthealth.taleo.net"]


def show(label, text, n=600):
    print(f"--- {label} ---")
    print((text or "")[:n])


def google(s):
    from jobfeed.bigtech import google_queries, parse_google_results
    url = google_queries()[0]
    ok = careers.allowed(s, url)
    print("GOOGLE", url, "allowed:", ok)
    rp = careers.robots_for(s, url)
    print("robots says for other shapes:", {u: careers.allowed(s, u) for u in (
        "https://www.google.com/about/careers/applications/jobs/results/",
        "https://www.google.com/about/careers/applications/jobs/results/?q=engineer",
        "https://www.google.com/about/careers/applications/jobs/results/123-x")})
    if not ok:
        return
    try:
        page = careers._get(s, url, "text/html").text
    except BoardError as exc:
        print("error:", exc)
        return
    print("bytes", len(page), "jobs/results/:", page.count("jobs/results/"), "parsed:", len(parse_google_results(page)))
    for m in list(re.finditer(r"jobs/results/", page))[:3]:
        show("around a job link", page[max(0, m.start() - 300):m.start() + 300])
    for pat in (r"\d{15,20}", r"AF_initDataCallback", r"/jobs/results/\d+"):
        print(pat, "->", len(re.findall(pat, page)))
    hit = re.search(r"\d{15,20}", page)
    if hit:
        show("around a long id", page[max(0, hit.start() - 300):hit.start() + 200])


def taleo(s, base):
    print("TALEO", base)
    try:
        r = careers._get(s, base + "/robots.txt", "text/plain")
        show("robots.txt", r.text, 800)
    except BoardError as exc:
        print("robots.txt:", exc)
    rp = careers.robots_for(s, base)
    maps = (rp.site_maps() or []) if rp else []
    print("declared sitemaps:", maps[:5])
    for sm in maps[:2] + [base + p for p in ("/careersection/sitemap.jss", "/careersection/sitemap.jss?lang=en",
                                             "/careersection/2/jobsearch.ftl", "/careersection/1/jobsearch.ftl")]:
        if not careers.allowed(s, sm):
            print(sm, "not allowed by robots.txt")
            continue
        try:
            r = careers._get(s, sm, "application/xml")
            print(sm, "->", r.status_code, r.headers.get("content-type"), len(r.content), "bytes")
            show("start", r.text, 400)
            urls, kids = careers.parse_sitemap(r.content)
            print(sm, "->", r.status_code, len(urls), "urls,", len(kids), "child sitemaps")
            print("  sample:", [u for u, _ in urls[:3]], kids[:3])
        except BoardError as exc:
            print(sm, "->", exc)


def taleo_portal(s, url):
    if not careers.allowed(s, url):
        print(url, "not allowed")
        return
    r = careers._get(s, url, "application/xml")
    print(url, "->", r.status_code, len(r.content), "bytes")
    show("portal sitemap", r.text, 900)
    job = re.search(r"https?://[^<\s]+jobdetail\.ftl[^<\s]*", r.text)
    if job and careers.allowed(s, job.group(0)):
        page = careers._get(s, job.group(0).replace("&amp;", "&"), "text/html").text
        print("job page bytes", len(page), "ld+json:", "application/ld+json" in page,
              "parsed:", {k: str(v)[:80] for k, v in careers.parse_job_page(page).items()})
        t = re.search(r"<title>(.*?)</title>", page, re.S)
        print("title tag:", t.group(1).strip()[:120] if t else None)


def main():
    s = requests.Session()
    taleo_portal(s, "https://aarcorp.taleo.net/careersection/sitemap.jss?portalCode=2&lang=en")
    taleo_portal(s, "https://acthealth.taleo.net/careersection/sitemap.jss")
    return 0


if __name__ == "__main__":
    sys.exit(main())
