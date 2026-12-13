#!/usr/bin/env python3
"""Serve the Madden 27 Spider Web UI with its bundled, explicitly partial input."""
from __future__ import annotations
import argparse
import sys
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
APP = ROOT / "Madden27_Spider_Web_Engine.html"
PARTIAL_INPUT = ROOT / "data" / "third_party" / "ea_launch_mirror_2365.csv"
AUDIT = ROOT / "data" / "third_party" / "ea_launch_mirror_2365.audit.json"

def main() -> int:
    parser = argparse.ArgumentParser(description="Launch Madden 27 Spider Web with the bundled partial ratings input.")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    missing = [str(p.relative_to(ROOT)) for p in (APP, PARTIAL_INPUT, AUDIT) if not p.is_file()]
    if missing:
        print("[INCOMPLETE] Required project files are missing:", *missing, sep="\n - ", file=sys.stderr)
        return 2
    class NoCacheHandler(SimpleHTTPRequestHandler):
        def end_headers(self):
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
            super().end_headers()
    handler = partial(NoCacheHandler, directory=str(ROOT))
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    url = f"http://127.0.0.1:{args.port}/Madden27_Spider_Web_Engine.html"
    print("[INCOMPLETE] Serving the 2,365-row third-party Launch Ratings mirror.")
    print("[BLOCKED] Team-vs-team and Team Overall remain disabled until complete verified input is imported.")
    print(f"Open the engine: {url}", flush=True)
    if not args.no_browser:
        webbrowser.open_new_tab(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nMadden Spider Web server stopped.")
    finally:
        server.server_close()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
