from pathlib import Path
import tempfile
from urllib.parse import unquote, urlsplit, urlunsplit, urljoin, urlencode
from urllib.request import urlopen
from urllib.request import build_opener, HTTPCookieProcessor, HTTPRedirectHandler, Request
from http.cookiejar import MozillaCookieJar, CookieJar
from html.parser import HTMLParser
import re
import zipfile


def download_target(raw):
    parts = urlsplit(raw.strip())
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username is not None:
        raise ValueError("یک لینک معتبر HTTP یا HTTPS وارد کنید.")
    path = parts.path.rstrip("/")
    if not path:
        raise ValueError("لینک خود ضبط را وارد کنید، نه آدرس اصلی سایت.")
    leaf = path.rsplit("/", 1)[-1]
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", unquote(leaf)).strip(" .")[:120]
    if leaf.lower().endswith((".mp4", ".zip")):
        kind = leaf[-3:].lower()
        return urlunsplit(parts._replace(fragment="")), name[:-4] or "recording", kind
    query = parts.query + "&download=zip" if parts.query else "download=zip"
    target = urlunsplit(parts._replace(path=f"{path}/output/{leaf}.zip", query=query, fragment=""))
    return target, name or "recording", "zip"


class Cancelled(Exception):
    pass


class AuthenticationRequired(ValueError):
    pass


class LoginForms(HTMLParser):
    def __init__(self):
        super().__init__()
        self.forms = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "form":
            self.current = {"action": attrs.get("action", ""), "method": attrs.get("method", "get").lower(), "fields": {}}
            self.forms.append(self.current)
        elif tag == "input" and self.current is not None:
            name = attrs.get("name")
            kind = attrs.get("type", "text").lower()
            if name and kind in ("hidden", "text", "password"):
                self.current["fields"][name] = (kind, attrs.get("value", ""))

    def handle_endtag(self, tag):
        if tag == "form":
            self.current = None


class SameOriginRedirect(HTTPRedirectHandler):
    def __init__(self, origin):
        super().__init__()
        self.origin = origin

    def redirect_request(self, request, response, code, message, headers, new_url):
        parts = urlsplit(new_url)
        if (parts.scheme, parts.hostname, parts.port or 443) != self.origin:
            raise ValueError("انتقال به سرور دیگری ممکن نیست؛ ورود را در مرورگر انجام دهید.")
        return super().redirect_request(request, response, code, message, headers, new_url)


def login(raw, username, password):
    parts = urlsplit(raw)
    if parts.scheme != "https" or not parts.hostname or parts.username is not None:
        raise ValueError("ورود فقط برای لینک HTTPS معتبر پشتیبانی می‌شود.")
    origin = (parts.scheme, parts.hostname, parts.port or 443)
    opener = build_opener(HTTPCookieProcessor(CookieJar()), SameOriginRedirect(origin))
    with opener.open(raw, timeout=20) as response:
        page_url = response.geturl()
        page = response.read(1024 * 1024).decode("utf-8", "replace")
    page_parts = urlsplit(page_url)
    if (page_parts.scheme, page_parts.hostname, page_parts.port or 443) != origin:
        raise ValueError("صفحهٔ ورود به سرور دیگری منتقل شد؛ ورود سازمانی را در مرورگر انجام دهید.")
    parser = LoginForms()
    parser.feed(page)
    form = next((item for item in parser.forms if item["method"] == "post"
                 and "login" in item["fields"] and "password" in item["fields"]), None)
    if not form:
        raise ValueError("فرم ورود مستقیم پیدا نشد؛ احتمالاً ورود سازمانی یا نوع دیگری از ورود لازم است.")
    target = urljoin(page_url, form["action"])
    target_parts = urlsplit(target)
    if (target_parts.scheme, target_parts.hostname, target_parts.port or 443) != origin:
        raise ValueError("فرم ورود به سرور دیگری اشاره می‌کند؛ ورود را در مرورگر انجام دهید.")
    fields = {name: value for name, (kind, value) in form["fields"].items() if kind == "hidden"}
    fields.update(login=username, password=password)
    request = Request(target, data=urlencode(fields).encode("utf-8"), method="POST")
    with opener.open(request, timeout=20) as response:
        response.read(1024 * 1024)
    return opener


def download(raw, folder, stop, progress, cookie_file=None, opener=None):
    target, stem, kind = download_target(raw)
    folder = Path(folder)
    if stop.is_set():
        raise Cancelled
    file_path = None
    try:
        if opener:
            response_context = opener.open(target, timeout=15)
        elif cookie_file:
            jar = MozillaCookieJar(str(cookie_file))
            jar.load(ignore_discard=True, ignore_expires=False)
            response_context = build_opener(HTTPCookieProcessor(jar)).open(target, timeout=15)
        else:
            response_context = urlopen(target, timeout=15)
        with response_context as response:
            header = response.headers.get("Content-Length", "")
            total = int(header) if header.isdecimal() else 0
            first = response.read(32)
            if kind == "zip":
                valid = first.startswith((b"PK\x03\x04", b"PK\x05\x06"))
            else:
                valid = first[4:8] in (b"ftyp", b"moov", b"mdat", b"free", b"wide")
            if not valid:
                if response.headers.get("Content-Type", "").lower().startswith("text/html"):
                    html = first + response.read(8192)
                    if b"adobe connect central login" in html.lower():
                        raise AuthenticationRequired("ورود لازم است. از دکمهٔ «باز کردن ضبط برای ورود» و سپس «دانلود با مرورگر» استفاده کنید.")
                    if re.search(rb"<title\b[^>]*>\s*Not\s+Found\s*</title>", html, re.I):
                        raise ValueError("سرور صفحهٔ «Not Found» داد. لینک را در مرورگر پس از ورود بررسی کنید.")
                    raise ValueError("سرور صفحهٔ وب داد. لینک را در مرورگر باز کنید و گزینهٔ دانلود ضبط را بررسی کنید.")
                raise ValueError("سرور فایل مورد انتظار را نداد. مجوز دانلود یا لینک مستقیم را بررسی کنید.")
            with tempfile.NamedTemporaryFile(dir=folder, suffix=".part", delete=False) as output:
                file_path = Path(output.name)
                chunk = first
                count = 0
                while chunk:
                    if stop.is_set():
                        raise Cancelled
                    output.write(chunk)
                    count += len(chunk)
                    progress(count, total)
                    chunk = response.read(256 * 1024)
            if total and count != total:
                raise ValueError("فایل ناقص دریافت شد.")
        if kind == "zip" and not zipfile.is_zipfile(file_path):
            raise ValueError("آرشیو ناقص یا نامعتبر است.")
        if stop.is_set():
            raise Cancelled
        candidate = folder / f"Connect - {stem}.{kind}"
        number = 1
        while True:
            try:
                file_path.rename(candidate)
                return candidate
            except FileExistsError:
                number += 1
                candidate = folder / f"Connect - {stem} ({number}).{kind}"
    finally:
        if file_path is not None:
            file_path.unlink(missing_ok=True)
