#!/usr/bin/env python3
"""Probe an HTTP(S) URL and emit one JSON diagnostic line.

Exit codes:
  0  endpoint reachable and HTTP status is 2xx
  1  transport/DNS/timeout/connection failure
  3  HTTP error response (non-2xx)
  4  TLS certificate verification failure
"""

from __future__ import annotations

import argparse
import json
import socket
import ssl
import sys
import urllib.error
import urllib.request


def classify(url: str, timeout: float = 10.0) -> tuple[int, dict[str, object]]:
    is_tls = url.lower().startswith("https://")
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return 0, {
                "url": url,
                "outcome": "ok",
                "status": getattr(response, "status", None),
                "tls": is_tls,
                "cache_control": response.headers.get("Cache-Control", ""),
            }
    except urllib.error.HTTPError as exc:
        return 3, {
            "url": url,
            "outcome": "http_error",
            "cache_control": None,
            "status": exc.code,
            "tls": is_tls,
        }
    except urllib.error.URLError as exc:
        reason = exc.reason
        if isinstance(reason, ssl.SSLCertVerificationError):
            return 4, {
                "url": url,
                "outcome": "tls_cert_error",
            "cache_control": None,
                "detail": reason.verify_message or str(reason),
                "tls": True,
            }
        return 1, {
            "url": url,
            "outcome": "unreachable",
            "cache_control": None,
            "detail": str(reason),
            "tls": is_tls,
        }
    except ssl.SSLCertVerificationError as exc:
        return 4, {
            "url": url,
            "outcome": "tls_cert_error",
            "detail": exc.verify_message or str(exc),
            "tls": True,
        }
    except (socket.timeout, TimeoutError):
        return 1, {"url": url, "outcome": "timeout",
            "cache_control": None, "tls": is_tls}
    except OSError as exc:
        return 1, {"url": url, "outcome": "unreachable", "detail": str(exc), "tls": is_tls}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Probe a URL and emit a JSON diagnostic.")
    parser.add_argument("url")
    parser.add_argument("--timeout", type=float, default=10.0)
    args = parser.parse_args(argv)

    code, diagnostic = classify(args.url, timeout=args.timeout)
    print(json.dumps(diagnostic, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
