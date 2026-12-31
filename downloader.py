from pathlib import Path
import tempfile
from urllib.parse import unquote, urlsplit, urlunsplit
from urllib.request import urlopen
from urllib.request import build_opener, HTTPCookieProcessor
from http.cookiejar import MozillaCookieJar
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


def download(raw, folder, stop, progress, cookie_file=None):
    target, stem, kind = download_target(raw)
    folder = Path(folder)
    if stop.is_set():
        raise Cancelled
    file_path = None
    try:
        if cookie_file:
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
                        raise ValueError("ورود لازم است. «باز کردن ضبط برای ورود» و بعد «دانلود با مرورگر» را بزنید.")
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
