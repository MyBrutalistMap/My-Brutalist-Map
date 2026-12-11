#!/usr/bin/env python3
"""Serve the local site with caching disabled for reliable previews."""

from __future__ import annotations

import argparse
import errno
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer


class NoCacheRequestHandler(SimpleHTTPRequestHandler):
    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        super().end_headers()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Preview My Brutalist Map without browser caching.")
    parser.add_argument("--port", type=int, default=8000, help="Preferred port (default: 8000)")
    parser.add_argument("--no-browser", action="store_true", help="Do not open the browser automatically")
    return parser.parse_args()


def make_server(preferred_port: int) -> ThreadingHTTPServer:
    for port in range(preferred_port, preferred_port + 11):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", port), NoCacheRequestHandler)
            server.daemon_threads = True
            return server
        except OSError as exc:
            if exc.errno not in {errno.EADDRINUSE, 10048}:
                raise
    raise OSError(
        f"No free preview port was found between {preferred_port} and {preferred_port + 10}."
    )


def main() -> int:
    args = parse_args()
    server = make_server(args.port)
    url = f"http://localhost:{server.server_port}"
    print(f"My Brutalist Map preview: {url}")
    print("Caching is disabled. Keep this window open while viewing the website.")
    print("Press Ctrl+C here to stop the preview.")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nPreview stopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
