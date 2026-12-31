"""Shows the pretend Reachy in your browser. It can only look: it passes on his position and nothing else."""
import http.server
import pathlib
import urllib.request

PAGE = pathlib.Path(__file__).with_name("index.html")
STATE = "http://127.0.0.1:8000/api/state/full"


class View(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?")[0]
        try:
            if path == "/state":
                kind, body = "application/json", urllib.request.urlopen(STATE, timeout=3).read()
            elif path == "/":
                kind, body = "text/html; charset=utf-8", PAGE.read_bytes()
            else:
                return self.send_error(404)
        except OSError:
            return self.send_error(503, "Reachy is still starting")
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


http.server.ThreadingHTTPServer(("0.0.0.0", 8791), View).serve_forever()
