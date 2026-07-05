#!/usr/bin/env python3
"""
Migrate an existing transactions.csv (mixed old formats) to the new schema:
message_id,card_name,last4,card_role,auth_date,auth_time,region,amount,currency,vendor

Behavior:
- Backs up transactions.csv to transactions.csv.bak.<ts>
- Attempts to map known old-row formats to the new schema.
- Rows that cannot be migrated automatically are written to migration_debug.csv for manual review.
"""
import csv
import os
import shutil
import time
from typing import List


def read_rows(path: str) -> List[List[str]]:
    rows = []
    with open(path, 'r', encoding='utf-8-sig', newline='') as f:
        reader = csv.reader(f)
        for r in reader:
            rows.append(r)
    return rows


def map_old_row(r: List[str]):
    # Heuristic mapping for the older rows found in repository
    # Example old row (9 cols): card_name,last4,card_role,auth_date,auth_time,region,amount,vendor,empty
    if len(r) >= 8:
        # detect if second col is 3-4 digit last4
        if len(r[1].strip()) in (3,4) or any('VISA' in c or 'VISA' in r[0] for c in r[:2]):
            return {
                'message_id': '',
                'card_name': r[0].strip(),
                'last4': r[1].strip(),
                'card_role': r[2].strip() if len(r)>2 else '',
                'auth_date': r[3].strip() if len(r)>3 else '',
                'auth_time': r[4].strip() if len(r)>4 else '',
                'region': r[5].strip() if len(r)>5 else '',
                'amount': normalize_amount(r[6]) if len(r)>6 else '',
                'currency': 'TWD',
                'vendor': r[7].strip() if len(r)>7 else '',
            }
    return None


def normalize_amount(s: str):
    s = s or ''
    s = s.replace('\u00A0', ' ').replace(',', '')
    s = ''.join(ch for ch in s if (ch.isdigit() or ch=='.'))
    if not s:
        return ''
    try:
        return "%.2f" % float(s)
    except Exception:
        return ''


def migrate(path: str):
    if not os.path.exists(path):
        print('transactions.csv not found at', path)
        return
    ts = time.strftime('%Y%m%d%H%M%S')
    bak = f"{path}.bak.{ts}"
    shutil.copy2(path, bak)
    print('backup created:', bak)

    rows = read_rows(path)
    if not rows:
        print('no rows found')
        return

    outpath = 'transactions_new.csv'
    debugpath = 'migration_debug.csv'
    header = ['message_id','card_name','last4','card_role','auth_date','auth_time','region','amount','currency','vendor']

    migrated = 0
    debuged = 0
    with open(outpath, 'w', encoding='utf-8-sig', newline='') as outf, open(debugpath, 'w', encoding='utf-8-sig', newline='') as dbg:
        writer = csv.writer(outf)
        dbg_w = csv.writer(dbg)
        writer.writerow(header)
        dbg_w.writerow(['original_row'])

        # skip header if present and looks like 'col1' or old header
        start = 0
        first = rows[0]
        if any('col1' in c or '親愛的' in c or '用卡名稱' in c for c in first):
            start = 1

        for r in rows[start:]:
            # try old mapping
            mapped = map_old_row(r)
            if mapped:
                writer.writerow([mapped[h] for h in header])
                migrated += 1
                continue
            # try if already in new schema (10 cols)
            if len(r) >= 10 and r[0].strip() != '':
                # assume already new schema; normalize amount
                r[7] = normalize_amount(r[7]) if len(r)>7 else r[7]
                # ensure length >=10
                while len(r) < 10:
                    r.append('')
                writer.writerow([r[0].strip(), r[1].strip(), r[2].strip(), r[3].strip(), r[4].strip(), r[5].strip(), r[6].strip(), r[7].strip(), r[8].strip(), r[9].strip()])
                migrated += 1
                continue
            # cannot map automatically -> debug
            dbg_w.writerow(["|".join(r)])
            debuged += 1

    print('migration complete. migrated=', migrated, 'debuged=', debuged)
    print('new file:', outpath, 'debug file:', debugpath)


if __name__ == '__main__':
    migrate('transactions.csv')
