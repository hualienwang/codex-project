#!/usr/bin/env python3
"""
Parse a First Bank .eml file using BeautifulSoup, normalize transaction fields,
deduplicate, and append to transactions.csv using UTF-8 BOM to avoid Chinese garbling in Excel.

Usage: python scripts/parse_firstbank_eml.py <path-to-eml> [--message-id MSGID]

Requires: beautifulsoup4
  pip install beautifulsoup4
"""
import sys
import re
import base64
import os
from html import unescape
from typing import Optional

try:
    from bs4 import BeautifulSoup
except Exception:
    print("Missing BeautifulSoup. Install with: pip install beautifulsoup4")
    raise


def decode_html_body(body: bytes) -> str:
    """Auto-detect encoding of HTML body bytes. Falls back from UTF-8 to Big5/CP950."""
    # Try UTF-8 first
    try:
        html = body.decode("utf-8")
        if "\ufffd" not in html:
            return html
    except UnicodeDecodeError:
        pass
    for enc in ("big5", "cp950", "gbk", "gb2312"):
        try:
            html = body.decode(enc)
            return html
        except (UnicodeDecodeError, LookupError):
            continue
    return body.decode("utf-8", errors="replace")


def extract_base64_body(eml_text: str) -> bytes:
    # find the Content-Transfer-Encoding: base64 header and take the body that follows
    m = re.search(r"Content-Transfer-Encoding:\s*base64\s*\r?\n\r?\n([\s\S]+)$", eml_text, re.IGNORECASE)
    if not m:
        # fallback: take the longest base64-like block
        blocks = re.findall(r"([A-Za-z0-9+/=\n\r]{200,})", eml_text)
        if not blocks:
            return b""
        b64 = max(blocks, key=len)
        return base64.b64decode(re.sub(r"\s+", "", b64))
    b64 = m.group(1)
    # remove any trailing MIME boundaries (lines that start with --)
    b64 = re.split(r"\r?\n--", b64)[0]
    b64 = re.sub(r"\s+", "", b64)
    try:
        return base64.b64decode(b64)
    except Exception:
        # give a best-effort decode using ignore
        return base64.b64decode(b64 + "=")


def strip_tags(text: str) -> str:
    # remove HTML tags and condense whitespace
    text = re.sub(r"<[^>]+>", "|", text)
    text = unescape(text)
    text = re.sub(r"\s+", " ", text)
    # remove repeated separators
    text = re.sub(r"\|+", "|", text).strip(" |\n\r")
    return text


def parse_table_rows(html: str):
    # Use BeautifulSoup to parse tables robustly
    soup = BeautifulSoup(html, "html.parser")
    tables = []
    for table in soup.find_all("table"):
        trows = []
        for tr in table.find_all("tr"):
            cells = []
            for cell in tr.find_all(["th", "td"]):
                txt = cell.get_text(separator=' ', strip=True)
                cells.append(txt)
            if cells:
                trows.append(cells)
        if trows:
            tables.append(trows)
    return tables


def extract_transactions_from_html(html: str, message_id: Optional[str] = None):
    """Return a list of normalized transaction dicts found in HTML.
    Uses table header row mapping where possible, otherwise falls back to row-level heuristics.
    """
    tables = parse_table_rows(html)
    out = []

    # Prefer a table that contains the exact header labels from the sample
    preferred_header_keys = ['用卡名稱', '卡號', '主/附卡', '授權日期', '授權時間', '授權地區', '授權金額', '商店名稱']
    chosen_table = None
    chosen_header = None
    for trows in tables:
        first = trows[0]
        # check that each key is in a different cell
        matched_cells_pref = set()
        for k in preferred_header_keys:
            for i, cell in enumerate(first):
                if k in cell:
                    matched_cells_pref.add(i)
                    break
        if len(matched_cells_pref) >= 6:  # at least 6 of 8 keys in distinct cells
            chosen_table = trows
            chosen_header = first
            break

    # if no exact-match header table found, fallback to any header-like table
    if not chosen_table:
        header_keywords = ("授權日期", "授權時間", "授權金額", "商店", "用卡名稱", "卡號", "日期", "時間", "金額")
        for trows in tables:
            first = trows[0]
            # require at least 3 DIFFERENT cells each containing a keyword
            # (avoids matching a single blended-text cell)
            match_cells = set()
            for i, cell in enumerate(first):
                for k in header_keywords:
                    if k in cell:
                        match_cells.add(i)
                        break
            if len(match_cells) >= 3:
                chosen_table = trows
                chosen_header = first
                break

    if chosen_table and chosen_header:
        data_rows = chosen_table[1:]
        for row in data_rows:
            # if row is too short or not containing numbers, skip
            if not looks_like_transaction(row):
                continue
            norm = normalize_row_with_header(row, chosen_header, message_id)
            out.append(norm)
        return out

    # fallback: scan all tables row-wise
    for trows in tables:
        for row in trows:
            if not looks_like_transaction(row):
                continue
            norm = normalize_row(row, message_id)
            out.append(norm)
    return out


def looks_like_transaction(row):
    text = " ".join(row)
    # date like 2026/06/01
    if re.search(r"\d{4}/\d{1,2}/\d{1,2}", text):
        return True
    if any(k in text for k in ("LINEPAY","LINE PAY","VISA","MASTER","交易","消費")):
        if re.search(r"[0-9]+[,\.]?[0-9]*", text):
            return True
    if re.search(r"\d{1,3}(,\d{3})+(\.\d+)?", text):
        return True
    return False


def split_concatenated_transactions(cell_text: str, message_id: Optional[str] = None):
    """Split a long cell that contains multiple concatenated transactions into separate normalized dicts.
    Strategy:
    - Find positions of date pattern (YYYY/MM/DD) as anchors for each transaction.
    - For each slice from a date to the next date (or end), extract surrounding tokens:
      prefix (card_name, last4, card_role) before date, and time, region, amount, vendor after.
    """
    out = []
    if not cell_text or not re.search(r"\d{4}/\d{1,2}/\d{1,2}", cell_text):
        return out

    # Normalize spacing
    txt = re.sub(r"\s+", " ", cell_text).strip()
    # find all date matches with their span
    dates = list(re.finditer(r"\d{4}/\d{1,2}/\d{1,2}", txt))
    if not dates:
        return out

    spans = []
    for i, m in enumerate(dates):
        start = m.start()
        end = dates[i+1].start() if i+1 < len(dates) else len(txt)
        spans.append((start, end))

    for start, end in spans:
        segment = txt[start:end].strip()
        # attempt to capture prefix before the date in the previous 60 chars (card_name + last4 + role)
        prefix_region = txt[max(0, start-120):start].strip()
        # try to match patterns like: "<card_name> 4981 主卡 " immediately before date
        pre_m = re.search(r"(?P<card>.*?)\s+(?P<last4>\d{3,4})\s+(?P<role>主卡|附卡|主/附卡|主附)\s*$", prefix_region)
        card_name = ''
        last4 = ''
        card_role = ''
        if pre_m:
            card_name = pre_m.group('card').strip()
            last4 = pre_m.group('last4')
            card_role = pre_m.group('role')
        # now parse the segment after the date
        # expected: "YYYY/MM/DD HH:MM REGION AMOUNT VENDOR..."
        aft_m = re.search(r"(?P<date>\d{4}/\d{1,2}/\d{1,2})\s+(?P<time>\d{1,2}:\d{2})\s+(?P<region>[A-Za-z]{1,3})\s+(?P<amount>[0-9,\.,\,]+)\s*(?P<vendor>.*)$", segment)
        if aft_m:
            date = aft_m.group('date')
            time = aft_m.group('time')
            region = aft_m.group('region')
            amount = parse_amount(aft_m.group('amount'))
            vendor = aft_m.group('vendor').strip()
        else:
            # fallback: try looser parsing
            date_m = re.search(r"(\d{4}/\d{1,2}/\d{1,2})", segment)
            time_m = re.search(r"(\d{1,2}:\d{2})", segment)
            amount_m = re.search(r"([0-9\,]+(?:\.\d+)?)", segment)
            date = date_m.group(1) if date_m else ''
            time = time_m.group(1) if time_m else ''
            amount = parse_amount(amount_m.group(1)) if amount_m else None
            # vendor guess: trailing words after amount
            if amount_m:
                vendor = segment[amount_m.end():].strip()
            else:
                vendor = ''

        norm = {
            "message_id": message_id or "",
            "card_name": card_name,
            "last4": last4,
            "card_role": card_role,
            "auth_date": date or "",
            "auth_time": time or "",
            "region": region if 'region' in locals() and region else '',
            "amount": '' if amount is None else ("%.2f" % amount),
            "currency": "TWD",
            "vendor": vendor,
        }
        # basic filter
        if norm['auth_date'] and (norm['amount'] != '' or norm['vendor']):
            out.append(norm)

    return out


def parse_amount(s: str) -> Optional[float]:
    if not s:
        return None
    # normalize whitespace and NBSP
    s = s.replace("\u00A0", " ").strip()
    # remove currency symbols and parentheses, keep digits, comma and dot
    s_clean = re.sub(r"[^0-9,\.]", "", s)
    if not s_clean:
        return None
    # remove commas used as thousand separators
    s_clean = s_clean.replace(',', '')
    try:
        return float(s_clean)
    except Exception:
        return None


def normalize_row(cells, message_id: Optional[str]):
    # Heuristic mapping based on common First Bank layout seen in sample
    # Try to find date, time, amount, last4, card name, vendor
    text = " ".join(cells)
    date = None
    time = None
    amount = None
    last4 = ""
    card_name = ""
    card_role = ""
    region = ""
    vendor = ""

    # If cells are aligned with header or clear positions, try to extract by pattern
    for c in cells:
        if not date:
            m = re.search(r"(\d{4}/\d{1,2}/\d{1,2})", c)
            if m:
                date = m.group(1)
        if not time:
            m = re.search(r"(\d{1,2}:\d{2})", c)
            if m:
                time = m.group(1)
        if not amount:
            if re.search(r"\d", c):
                a = parse_amount(c)
                if a is not None:
                    amount = a
        if not last4:
            mm = re.search(r"(\d{3,4})$", c.strip())
            if mm and len(mm.group(1)) <= 4:
                last4 = mm.group(1)
        if not card_name:
            if any(k in c for k in ["VISA", "MASTER", "銀", "卡", "用卡"]):
                card_name = c.strip()

    # fallback: amount from any cell
    if amount is None:
        for c in reversed(cells):
            m = re.search(r"([0-9\,]+(?:\.\d+)?)", c)
            if m:
                try:
                    amount = float(m.group(1).replace(',', ''))
                    break
                except Exception:
                    continue

    # vendor heuristics: longest cell without digits
    vendor_candidates = [c for c in cells if not re.search(r"\d", c) and len(c) > 2]
    if vendor_candidates:
        vendor = max(vendor_candidates, key=len)

    return {
        "message_id": message_id or "",
        "card_name": card_name,
        "last4": last4,
        "card_role": card_role,
        "auth_date": date or "",
        "auth_time": time or "",
        "region": region,
        "amount": '' if amount is None else ("%.2f" % amount),
        "currency": "TWD",
        "vendor": vendor,
    }


def normalize_row_with_header(cells, header, message_id: Optional[str]):
    # map header labels to our fields by keyword matching, then extract from same index
    map_idx = {}
    for i, h in enumerate(header):
        hh = re.sub(r"\s+", "", h)
        # exact and variant matches for Chinese headers in the sample
        if any(k in hh for k in ['卡號後4碼', '卡號後4', '卡號', '後4']):
            map_idx['last4'] = i
        if any(k in hh for k in ['用卡名稱', '卡名', '卡片', '用卡']):
            map_idx['card_name'] = i
        if any(k in hh for k in ['主/附卡', '主附卡', '主/附', '主附']):
            map_idx['card_role'] = i
        if any(k in hh for k in ['授權日期', '授權日', '日期']):
            map_idx['auth_date'] = i
        if any(k in hh for k in ['授權時間', '授權時刻', '時間']):
            map_idx['auth_time'] = i
        if any(k in hh for k in ['授權地區', '地區', '國別']):
            map_idx['region'] = i
        if any(k in hh for k in ['授權金額', '授權金額(約當臺幣)', '金額', '授權金額(約當臺幣)']):
            map_idx['amount'] = i
        if any(k in hh for k in ['商店名稱', '商店', '店家', '商戶']):
            map_idx['vendor'] = i

    # build a cells_by_field dict
    fields = {}
    for field, idx in map_idx.items():
        if idx < len(cells):
            fields[field] = cells[idx]
        else:
            fields[field] = ''

    # fallback to generic normalize_row for missing fields
    norm = normalize_row(cells, message_id)
    # override with header-extracted where available
    for k in ('card_name', 'last4', 'card_role', 'auth_date', 'auth_time', 'region', 'amount', 'vendor'):
        if k in fields and fields[k]:
            if k == 'amount':
                amt = parse_amount(fields[k])
                norm['amount'] = '' if amt is None else ("%.2f" % amt)
            else:
                norm[k] = fields[k]
    return norm


def make_dedup_key(row: list, header: list) -> str:
    """Build a dedup key from message_id + card+date+time+amount+vendor."""
    mid = row[0] if len(row) > 0 else ''
    composite = "|".join(row[i] if i < len(row) else '' for i in range(1, 6))
    return f"{mid}|{composite}"


def read_existing_keys(csvpath: str, header: list):
    keys = set()
    if not os.path.exists(csvpath):
        return keys
    try:
        with open(csvpath, "r", encoding="utf-8-sig") as f:
            f.readline()  # skip header
            for line in f:
                parts = [p.strip().strip('"') for p in line.split(',')]
                if parts:
                    keys.add(make_dedup_key(parts, header))
    except Exception:
        pass
    return keys


def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("eml", help="path to .eml file")
    p.add_argument("--message-id", help="optional message id from Gmail", default=None)
    args = p.parse_args()

    path = args.eml
    if not os.path.exists(path):
        print("file not found:", path)
        sys.exit(1)

    with open(path, "rb") as f:
        raw = f.read()
    try:
        eml_text = raw.decode("utf-8", errors="replace")
    except Exception:
        eml_text = raw.decode("latin-1", errors="replace")

    body = extract_base64_body(eml_text)
    if not body:
        print("no base64 HTML body found")
        sys.exit(1)
    html = decode_html_body(body)

    # use new table-aware extractor
    txns = extract_transactions_from_html(html, args.message_id)
    # post-process: if we found any normalized rows with vendor containing many lines (concatenated),
    # attempt splitting
    final_txns = []
    for t in txns:
        # if the vendor field contains multiple date markers, it's likely a concatenated blob
        if t.get('vendor') and re.search(r"\d{4}/\d{1,2}/\d{1,2}", t.get('vendor')):
            splits = split_concatenated_transactions(t.get('vendor'), t.get('message_id'))
            if splits:
                # fill missing prefix fields from t
                for s in splits:
                    if not s.get('card_name'):
                        s['card_name'] = t.get('card_name','')
                    if not s.get('last4'):
                        s['last4'] = t.get('last4','')
                    final_txns.append(s)
                continue
        # also if the card_name field contains repeated dates => split there too
        if t.get('card_name') and re.search(r"\d{4}/\d{1,2}/\d{1,2}", t.get('card_name')):
            splits = split_concatenated_transactions(t.get('card_name'), t.get('message_id'))
            if splits:
                for s in splits:
                    final_txns.append(s)
                continue
        final_txns.append(t)
    txns = final_txns
    if not txns:
        print("no transactions parsed from HTML")
        sys.exit(0)

    outcsv = "transactions.csv"
    header = ["message_id","card_name","last4","card_role","auth_date","auth_time","region","amount","currency","vendor"]
    existing = read_existing_keys(outcsv, header)
    appended = 0
    # ensure we write with BOM (utf-8-sig) so Excel can open Chinese correctly
    need_header = not os.path.exists(outcsv) or os.path.getsize(outcsv) == 0
    with open(outcsv, "a", encoding="utf-8-sig", newline="") as f:
        if need_header:
            f.write(','.join(header) + "\n")
        for norm in txns:
            row = [norm.get(h, "") for h in header]
            key = make_dedup_key(row, header)
            if key in existing:
                continue
            existing.add(key)
            f.write(','.join('"{}"'.format((c or '').replace('"','""')) for c in row) + "\n")
            appended += 1

    print(f"appended {appended} rows to {outcsv}")


if __name__ == '__main__':
    main()
