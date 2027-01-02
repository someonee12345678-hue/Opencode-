"""A small site for trying the app. It writes down what the app sent."""
import json, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LOG = open(sys.argv[1], "a", buffering=1)
PAGE = """<!doctype html><meta name=viewport content="width=device-width"><title>%s</title>
<style>body{margin:0;font:bold 9vw sans-serif}a{display:flex;height:33vh;align-items:center;justify-content:center;color:#fff}</style>
<a style="background:#1f6f6b" target=_blank href=/newtab>%s: new tab</a>
<a style="background:#7a3b00" href=/file>file</a>
<a style="background:#333a80" href="javascript:navigator.geolocation.getCurrentPosition(()=>fetch('/geo-yes'),()=>fetch('/geo-no'))">where</a>"""


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        LOG.write(json.dumps({"path": self.path, "cookie": self.headers.get("Cookie"), "gpc": self.headers.get("Sec-GPC"), "ua": self.headers.get("User-Agent")}) + "\n")
        self.send_response(200)
        if self.path == "/file":
            body = b"kept the sign-in" if "jar=" in (self.headers.get("Cookie") or "") else b"lost the sign-in"
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Disposition", 'attachment; filename="try.bin"')
        else:
            name = self.path.strip("/") or "home"
            body = (PAGE % (name, name)).encode()
            self.send_header("Content-Type", "text/html")
            if self.path == "/set":
                self.send_header("Set-Cookie", "jar=1; Max-Age=99999; Path=/")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


ThreadingHTTPServer(("0.0.0.0", 8000), H).serve_forever()
