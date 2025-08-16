#!/usr/bin/env python3
import re, sys, argparse, asyncio, csv
from datetime import date, timedelta, datetime
from playwright.async_api import async_playwright
from playwright.async_api import TimeoutError as PWTimeout


MONTHS = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
TARGET_TIMES = ["5:30 PM", "7:30 PM"]

TIME_RE = re.compile(r"\b\d{1,2}:\d{2}\s?[AP]M\b", re.I)

def date_chip(d: date) -> str:
    return f"{MONTHS[d.month-1]} {d.day}"

def chrono_key(t: str):
    m = re.match(r"(\d{1,2}):(\d{2})\s?([AP]M)", t.upper().strip())
    if not m: return (99,99)
    h, mm, ap = int(m.group(1)), int(m.group(2)), m.group(3)
    if h == 12: h = 0
    if ap == "PM": h += 12
    return (h, mm)

async def set_party_size(page, n: int):
    try:
        await page.get_by_text(re.compile(r"\b(person|people)\b", re.I)).first.click(timeout=2000)
        label = "1 person" if n == 1 else f"{n} people"
        await page.get_by_text(label, exact=False).first.click(timeout=2000)
        await page.wait_for_timeout(500)
    except:
        return

async def set_date(page, open_label: str, d: date) -> str | None:
    """Click the date dropdown using whatever label is currently shown, then pick d.
    Returns the label we just selected (e.g., 'Sep 3') for the next iteration."""
    try:
        target = date_chip(d)
        await page.get_by_text(open_label, exact=True).first.click(timeout=2000)
        await page.get_by_text(target,  exact=True).first.click(timeout=2000)
        await page.wait_for_timeout(800)

        return target
    except:
        return None

sorry_txt = "Looks like there are no reservations available near this time. Try selecting a different time."

async def _collect_visible_times(page):
    # pills are buttons with class timePill
    pills = page.locator(".timePill")
    try:
        await page.wait_for_selector(".timePill", timeout=2000)
    except PWTimeout:
        # fall back: explicit “no availability” message check
        if await page.get_by_text(sorry_txt, exact=True).count():
            return []
        return []  # nothing visible yet
    # got pills — collect texts
    texts = await pills.all_inner_texts()
    times = {t.strip() for t in texts if TIME_RE.search(t)}
    return sorted(times, key=chrono_key)


async def set_time(page, open_label: str, requested_time: str):
    # Open the dropdown by clicking whatever label is currently shown
    await page.get_by_text(open_label, exact=True).first.click(timeout=2000)
    # Pick the requested time
    await page.get_by_text(requested_time, exact=True).first.click(timeout=2000)
    await page.wait_for_timeout(1000)

    # Otherwise, collect valid time pills
    return await _collect_visible_times(page)


async def main_async(args):
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=not args.debug, slow_mo=200 if args.debug else 0)

        ua = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36")

        ctx = await browser.new_context(
            timezone_id=args.tz,
            locale="en-US",
            viewport={"width": 1366, "height": 900},
            user_agent=ua,
        )
        page = await ctx.new_page()

        await page.goto(args.url, wait_until="domcontentloaded")
        await page.wait_for_timeout(800)
        await set_party_size(page, args.party_size)

        if args.date:
            targets = [datetime.strptime(args.date, "%Y-%m-%d").date()]
        else:
            start = datetime.strptime(args.start_date, "%Y-%m-%d").date() if args.start_date else date.today()
            targets = [start + timedelta(days=i) for i in range(args.days)]

        results = []
        open_date_label = "Select a date"

        for d in targets:
            selected = await set_date(page, open_date_label, d)
            if not selected:
                continue
            open_date_label = selected  # next iteration opens the chip we just picked
            await page.wait_for_timeout(500)
            # times:
            alt_530 = await set_time(page, "Select a time", "5:30 PM")
            results.append({"date": d.isoformat(),"requested": TARGET_TIMES[0],"alternatives": ", ".join(alt_530)})
            alt_730 = await set_time(page, "5:30 PM",      "7:30 PM")
            results.append({"date": d.isoformat(), "requested": TARGET_TIMES[1], "alternatives": ", ".join(alt_730)})

        results = consolidate_by_date(results)
        # CSV + stdout
        with open(args.out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["date","requested","alternatives"])
            w.writeheader(); w.writerows(results)
        
        for r in results:
            print(r["date"], r["requested"], "→", r["alternatives"] or "no availability")

        await browser.close()


def consolidate_by_date(results):
    by = {}
    for r in results:
        alts = [x.strip() for x in r["alternatives"].split(",") if x.strip()]
        by.setdefault(r["date"], set()).update(alts)
    out = []
    for d, times in by.items():
        out.append({
            "date": d,
            "requested": "*",
            "alternatives": ", ".join(sorted(times, key=chrono_key))
        })
    # optional: sort by date
    out.sort(key=lambda r: r["date"])
    return out

def parse_args():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="https://tendonkohakuusa.com/1")
    ap.add_argument("--days", type=int, default=7, help="Ignored if --date is provided")
    ap.add_argument("--party-size", type=int, default=2)
    ap.add_argument("--out", default="availability.csv")
    ap.add_argument("--date", help="YYYY-MM-DD to check a single day")
    ap.add_argument("--start-date", help="YYYY-MM-DD to start checking from (default today)")
    ap.add_argument("--debug", action="store_true")
    ap.add_argument("--tz", default="America/Los_Angeles")
    return ap.parse_args()

if __name__ == "__main__":
    args = parse_args()
    asyncio.run(main_async(args))
