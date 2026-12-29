"""Serve the local site with a GitHub Pages-style error page."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import webbrowser

ROOT = Path(__file__).resolve().parent.parent


class SiteHandler(SimpleHTTPRequestHandler):
    def send_error(self, code, message=None, explain=None):
        fallback = Path(self.directory) / "404.html"
        if code != 404 or not fallback.is_file():
            return super().send_error(code, message, explain)
        page = fallback.read_bytes()
        self.send_response(404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(page)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(page)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-open", action="store_true")
    parser.add_argument("--travel", action="store_true", help="open the travel index")
    parser.add_argument("--dist", action="store_true", help="serve only the public package")
    args = parser.parse_args()
    directory = ROOT / "dist" if args.dist else ROOT
    if not (directory / "index.html").exists():
        parser.error("Run python tools/build.py --dist first.")
    handler = partial(SiteHandler, directory=str(directory))
    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    except OSError:
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    url = f"http://127.0.0.1:{server.server_port}/" + ("travel/" if args.travel else "")
    print("Local preview:", url, flush=True)
    if not args.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
