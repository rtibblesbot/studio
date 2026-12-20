"""Throwaway: drive Studio's HTTP API the way the browser does."""
import hashlib
import json
import re
import sys
import time
import urllib.request
from http.cookiejar import CookieJar
from urllib.parse import urljoin, urlsplit

base = sys.argv[1].rstrip("/")
jar = CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), urllib.request.ProxyHandler({}))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


raw = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), NoRedirect, urllib.request.ProxyHandler({}))


def csrf():
    return next(c.value for c in jar if c.name == "csrftoken")


def call(method, path, body=None, opener=opener):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(urljoin(base + "/", path.lstrip("/")), data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if any(c.name == "csrftoken" for c in jar):
        req.add_header("X-CSRFToken", csrf())
    req.add_header("Referer", base + "/")
    return opener.open(req, timeout=120)


page = call("GET", "/accounts/").read().decode()
bundles = re.findall(r'<script[^>]+src="([^"]+\.js)"', page)
assert bundles, page[:2000]
for src in bundles:
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(urljoin(base, src), timeout=300) as r:
        assert r.status == 200 and len(r.read()) > 0, src
print("bundles ok:", bundles[:3])

resp = call("POST", "/accounts/login/", {"username": "a@a.com", "password": "a"})
assert urlsplit(resp.geturl()).path.startswith("/channels"), resp.geturl()
print("login ok ->", resp.geturl())

content = b"verify-6461 " + str(time.time()).encode()
checksum = hashlib.md5(content).hexdigest()
upload = json.load(call("POST", "/api/file/upload_url/", {
    "size": len(content), "checksum": checksum, "name": "verify.mp3",
    "file_format": "mp3", "preset": "audio", "duration": 1, "resumable": True,
}))
print("uploadURL:", upload["uploadURL"])
assert urlsplit(upload["uploadURL"]).hostname == urlsplit(base).hostname
put = urllib.request.Request(upload["uploadURL"], data=content, method="PUT")
with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(put, timeout=60) as r:
    assert r.status in (200, 201), r.status
try:
    raw.open(base + f"/content/storage/{checksum[0]}/{checksum[1]}/{checksum}.mp3", timeout=30)
    raise AssertionError("file_server did not redirect")
except urllib.error.HTTPError as redirect:
    location = redirect.headers["Location"]
print("file_server ->", location)
with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(location, timeout=30) as r:
    assert r.read() == content
print("preview ok")

channels = json.load(call("GET", "/api/channel/?edit=true"))
channel = next(c for c in channels if c["name"] == "Imported Channel")
before = channel["version"]
call("POST", "/api/sync/", {"changes": [{
    "key": channel["id"], "table": "channel", "type": 6, "channel_id": channel["id"],
    "version_notes": "verify", "language": None, "rev": int(time.time()),
}]})
deadline = time.time() + 900
while time.time() < deadline:
    now = json.load(call("GET", f"/api/channel/{channel['id']}/"))
    if now["version"] > before and not now.get("publishing"):
        print("publish ok: version", before, "->", now["version"])
        break
    time.sleep(5)
else:
    raise AssertionError(f"publish did not finish: {now}")
print("channels:", sorted(c["name"] for c in channels))
