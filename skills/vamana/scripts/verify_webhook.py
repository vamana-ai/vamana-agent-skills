#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Verify a Vamana webhook delivery (Standard Webhooks signing).

Usage:
  verify_webhook.py --secret-env NAME --id ID --timestamp TS --signature SIG --body-file FILE
  verify_webhook.py --secret-env NAME --id ID --timestamp TS --signature SIG < body.json

  --secret-env NAME   Environment variable holding the endpoint secret (whsec_...).
                      The secret is never accepted as an argument.
  --id                The webhook-id header.
  --timestamp         The webhook-timestamp header (Unix seconds).
  --signature         The webhook-signature header ("v1,<base64>", possibly several, space-separated).
  --body-file FILE    The raw request body; '-' or omitted reads stdin.
  --tolerance SEC     Maximum age/skew of the timestamp in seconds (default 300; 0 disables).

Exit codes: 0 valid, 1 invalid signature or timestamp out of range, 2 usage error.
Prints one JSON line: {"valid": true|false, "reason": "..."}.

In an app, import `verify(secret, msg_id, timestamp, body, signature_header)`.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import os
import sys
import time

SECRET_PREFIX = "whsec_"


def sign(secret: str, msg_id: str, timestamp: str, body: bytes) -> str:
    """The base64 HMAC-SHA256 of "{id}.{timestamp}.{body}" keyed with the decoded secret."""
    if not secret.startswith(SECRET_PREFIX):
        raise ValueError("the secret must start with whsec_")
    key = base64.b64decode(secret[len(SECRET_PREFIX) :])
    signed = f"{msg_id}.{timestamp}.".encode() + body
    return base64.b64encode(hmac.new(key, signed, hashlib.sha256).digest()).decode()


def verify(
    secret: str,
    msg_id: str,
    timestamp: str,
    body: bytes,
    signature_header: str,
    *,
    tolerance: int = 300,
    now: float | None = None,
) -> tuple[bool, str]:
    """(valid, reason). `body` must be the raw request bytes, not re-serialized JSON."""
    try:
        ts = int(timestamp)
    except ValueError:
        return False, "webhook-timestamp is not an integer"
    if tolerance and abs((now if now is not None else time.time()) - ts) > tolerance:
        return False, f"timestamp is more than {tolerance}s from now"
    expected = sign(secret, msg_id, timestamp, body)
    for part in signature_header.split():
        version, _, value = part.partition(",")
        if version == "v1" and hmac.compare_digest(value, expected):
            return True, "ok"
    return False, "no v1 signature matches"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Verify a Vamana webhook delivery (Standard Webhooks).",
        epilog="Exit codes: 0 valid, 1 invalid, 2 usage error.",
    )
    parser.add_argument("--secret-env", required=True, metavar="NAME")
    parser.add_argument("--id", required=True)
    parser.add_argument("--timestamp", required=True)
    parser.add_argument("--signature", required=True)
    parser.add_argument("--body-file", default="-")
    parser.add_argument("--tolerance", type=int, default=300)
    args = parser.parse_args(argv)

    secret = os.environ.get(args.secret_env)
    if not secret:
        print(f"Error: environment variable {args.secret_env} is empty or unset.", file=sys.stderr)
        return 2
    if not secret.startswith(SECRET_PREFIX):
        print(f"Error: {args.secret_env} must hold a whsec_ secret.", file=sys.stderr)
        return 2
    if args.body_file == "-":
        body = sys.stdin.buffer.read()
    else:
        try:
            with open(args.body_file, "rb") as fh:
                body = fh.read()
        except OSError as exc:
            print(f"Error: can't read --body-file: {exc}", file=sys.stderr)
            return 2

    try:
        valid, reason = verify(secret, args.id, args.timestamp, body, args.signature, tolerance=args.tolerance)
    except ValueError as exc:  # a malformed secret
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"valid": valid, "reason": reason}))
    return 0 if valid else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
