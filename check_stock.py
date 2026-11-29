"""Check whether size M is purchasable on the watched product pages.

Prints one JSON line per site and writes a summary to $GITHUB_OUTPUT-friendly
file `result.json`. Exit code is always 0 unless every fetch failed.
"""

import html
import json
import os
import re
import sys
import urllib.request

SITES = [
    {
        "key": "lpostore",
        "name": "LPO STORE",
        "url": "https://lpostore.com/product/rayon-blend-half-snap-pullover/287/",
        "size_label": "48(M)",
    },
    {
        "key": "wynd",
        "name": "wynd",
        "url": "https://wyndshop.co.kr/product/26fw-rayon-blend-half-snap-pullover/6592/",
        "size_label": "M(95)",
    },
]

# A test run can point the same logic at other pages without touching the watched list.
if os.environ.get("SITES_JSON"):
    SITES = json.loads(os.environ["SITES_JSON"])

DEBUG = bool(os.environ.get("DEBUG"))


def matches(value: str, label: str) -> bool:
    """Exact label like "M(95)", or "re:<regex>" for a pattern."""
    if label.startswith("re:"):
        return re.search(label[3:], value) is not None
    return label in value


UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)


def fetch(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": UA,
            "Accept-Language": "ko-KR,ko;q=0.9",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read()
    for enc in ("utf-8", "euc-kr", "cp949"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def from_stock_data(page: str, label: str):
    """Cafe24 pages embed `var option_stock_data = '{...}';`.

    Returns True/False when the option is found there, else None.
    """
    m = re.search(r"option_stock_data\s*=\s*'(.*?)';", page, re.S)
    if not m:
        return None
    try:
        data = json.loads(m.group(1).encode().decode("unicode_escape"))
    except Exception:
        try:
            data = json.loads(m.group(1).replace("\\'", "'").replace('\\"', '"'))
        except Exception:
            return None
    for item in data.values():
        value = str(item.get("option_value_orginal") or item.get("option_value") or "")
        if DEBUG:
            print("  stock_data:", value, "stock_number=", item.get("stock_number"),
                  "use_stock=", item.get("use_stock"), "is_selling=", item.get("is_selling"),
                  file=sys.stderr)
        if matches(value, label):
            selling = str(item.get("is_selling", "T")) == "T"
            display = str(item.get("is_display", "T")) == "T"
            stock = item.get("stock_number")
            use_stock = item.get("use_stock") in (True, "T", "true")
            try:
                stock = int(stock)
            except (TypeError, ValueError):
                stock = None
            in_stock = selling and display
            if use_stock and stock is not None:
                in_stock = in_stock and stock > 0
            return in_stock
    return None


def from_option_text(page: str, label: str):
    """Fallback: look at the <option> text for the size."""
    for m in re.finditer(r"<option[^>]*>(.*?)</option>", page, re.S | re.I):
        text = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()
        if DEBUG and text and not text.startswith("-"):
            print("  option:", text, file=sys.stderr)
        if matches(text, label):
            return "품절" not in text and "sold out" not in text.lower()
    return None


def check(site: dict) -> dict:
    result = {"key": site["key"], "name": site["name"], "url": site["url"]}
    try:
        page = fetch(site["url"])
    except Exception as exc:  # noqa: BLE001
        result.update(status="error", detail=repr(exc))
        return result
    by_data = from_stock_data(page, site["size_label"])
    by_text = from_option_text(page, site["size_label"])
    # Both signals come from the same page; any "sold out" wins, to avoid false alarms.
    signals = [v for v in (by_data, by_text) if v is not None]
    available = None if not signals else all(signals)
    result.update(
        status="unknown" if available is None else ("available" if available else "soldout"),
        by_stock_data=by_data,
        by_option_text=by_text,
    )
    return result


def main() -> int:
    results = [check(s) for s in SITES]
    for r in results:
        print(json.dumps(r, ensure_ascii=False))
    with open("result.json", "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False)
    return 1 if all(r["status"] == "error" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
