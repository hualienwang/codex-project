#!/usr/bin/env python3
"""
Fetch matching Gmail messages via Gmail API and run the local .eml parser on them.

Prerequisites:
 - pip install --upgrade google-api-python-client google-auth-httplib2 google-auth-oauthlib
 - Create OAuth credentials in Google Cloud Console (Desktop app) and save as credentials.json

Usage: python scripts/fetch_and_parse_gmail.py [--query "from:firstbank.com.tw subject:信用卡"]

The script saves processed message ids in .processed_message_ids to avoid re-processing.
"""
import os
import sys
import json
import argparse
import subprocess
from base64 import urlsafe_b64decode

SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
]
CREDS_FILE = "credentials.json"
TOKEN_FILE = "token.json"
PROCESSED_FILE = ".processed_message_ids"


def load_processed():
    if not os.path.exists(PROCESSED_FILE):
        return set()
    with open(PROCESSED_FILE, "r", encoding="utf-8") as f:
        return set(l.strip() for l in f if l.strip())


def save_processed(s):
    with open(PROCESSED_FILE, "w", encoding="utf-8") as f:
        for mid in sorted(s):
            f.write(mid + "\n")


def ensure_credentials():
    # lazy-import Google libs so script can still be read without them
    try:
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from google.auth.transport.requests import Request
    except Exception:
        print("Missing Google auth libraries. Install with:")
        print("  pip install --upgrade google-api-python-client google-auth-httplib2 google-auth-oauthlib")
        raise

    creds = None
    if os.path.exists(TOKEN_FILE):
        try:
            creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
        except Exception:
            creds = None

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception:
                creds = None
        if not creds:
            if not os.path.exists(CREDS_FILE):
                raise FileNotFoundError(f"{CREDS_FILE} not found. Create OAuth client credentials and save as {CREDS_FILE}.")
            flow = InstalledAppFlow.from_client_secrets_file(CREDS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)
            # save for next run
            with open(TOKEN_FILE, "w", encoding="utf-8") as f:
                f.write(creds.to_json())
    return creds


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--query", default='from:firstbank.com.tw subject:信用卡', help="Gmail search query")
    p.add_argument("--max", type=int, default=50, help="max messages to fetch")
    args = p.parse_args()

    creds = ensure_credentials()

    # import build lazily
    from googleapiclient.discovery import build

    service = build("gmail", "v1", credentials=creds)

    processed = load_processed()

    print(f"Searching Gmail with query: {args.query}")
    resp = service.users().messages().list(userId='me', q=args.query, maxResults=args.max).execute()
    msgs = resp.get('messages', [])
    if not msgs:
        print("No messages matched the query.")
        return

    print(f"Found {len(msgs)} messages, processing up to {args.max}...\n")

    new_processed = set(processed)
    for m in msgs:
        mid = m['id']
        if mid in processed:
            print(f"skip {mid} (already processed)")
            continue
        print(f"fetching message {mid}...")
        try:
            full = service.users().messages().get(userId='me', id=mid, format='raw').execute()
            raw = full.get('raw')
            if not raw:
                print(f"  message {mid} has no raw payload, skipping")
                new_processed.add(mid)
                continue
            # raw is base64url-encoded
            b = urlsafe_b64decode(raw + '==')
            eml_name = f"gmail_msg_{mid}.eml"
            with open(eml_name, 'wb') as f:
                f.write(b)
            print(f"  saved to {eml_name}")
            # call local parser with message id (helps dedupe)
            print("  running local parser...")
            subprocess.run([sys.executable, "scripts/parse_firstbank_eml.py", eml_name, "--message-id", mid], check=False)
            # mark message as read and label it
            try:
                # ensure label exists
                label_name = 'Processed'
                labels = service.users().labels().list(userId='me').execute().get('labels', [])
                label_id = None
                for lab in labels:
                    if lab.get('name') == label_name:
                        label_id = lab.get('id')
                        break
                if not label_id:
                    lab = service.users().labels().create(userId='me', body={'name': label_name}).execute()
                    label_id = lab.get('id')
                # modify message: remove UNREAD, add label
                service.users().messages().modify(userId='me', id=mid, body={'removeLabelIds': ['UNREAD'], 'addLabelIds': [label_id]}).execute()
            except Exception as e:
                print('  warning: could not mark message as read/label:', e)

            new_processed.add(mid)
        except Exception as e:
            print(f"  error processing {mid}: {e}")

    save_processed(new_processed)
    print("done. processed ids saved to", PROCESSED_FILE)


if __name__ == '__main__':
    main()
