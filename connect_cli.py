import argparse
from contextlib import nullcontext
from pathlib import Path
from threading import Event
import sys
import tempfile
import webbrowser

from downloader import AuthenticationRequired, download, download_target


def parser():
    cli = argparse.ArgumentParser(description="Download and convert accessible Adobe Connect recordings.")
    commands = cli.add_subparsers(dest="command", required=True)
    fetch = commands.add_parser("download", help="Download a recording or direct MP4 link")
    fetch.add_argument("url")
    fetch.add_argument("-d", "--directory", type=Path, default=Path.cwd())
    fetch.add_argument("--cookies", type=Path, help="Netscape/Mozilla cookie file")
    convert = commands.add_parser("convert", help="Convert a recording ZIP to MP4")
    convert.add_argument("zip", type=Path)
    convert.add_argument("-o", "--output", type=Path)
    convert.add_argument("--slides", type=Path, help="PDF of slides from this recording")
    run = commands.add_parser("run", help="Download and convert a recording")
    run.add_argument("url")
    run.add_argument("-d", "--directory", type=Path, default=Path.cwd())
    run.add_argument("--cookies", type=Path, help="Netscape/Mozilla cookie file")
    run.add_argument("--slides", type=Path)
    return cli


def show_progress(done, total):
    if total:
        print(f"\r{done * 100 // total:3d}%", end="", file=sys.stderr, flush=True)


def convert_file(source, output, slides):
    from movie import convert
    if output.exists():
        raise FileExistsError(f"Output already exists: {output}")
    if slides:
        import pymupdf
    with tempfile.TemporaryDirectory(dir=output.parent) as scratch:
        temporary = Path(scratch) / "video.mp4"
        with pymupdf.open(slides) if slides else nullcontext() as document:
            convert(source, temporary, document, progress=show_progress)
        temporary.rename(output)
    print(f"\nSaved: {output}")


def download_with_browser(url):
    target, _, _ = download_target(url)
    print("مرورگر باز می‌شود. وارد حساب دانشگاه شوید.")
    if not webbrowser.open(url, new=2):
        raise RuntimeError("مرورگر پیش‌فرض باز نشد.")
    input("بعد از ورود، به ترمینال برگردید و Enter بزنید تا دانلود باز شود: ")
    if not webbrowser.open(target, new=2):
        raise RuntimeError("صفحهٔ دانلود باز نشد.")
    print("منتظر پایان دانلود در مرورگر بمانید.")
    source = Path(input("مسیر کامل فایل دانلودشده را وارد کنید: ").strip().strip("\"'"))
    if not source.is_file() or source.suffix.lower() not in (".zip", ".mp4"):
        raise ValueError("فایل ZIP یا MP4 دانلودشده پیدا نشد.")
    return source


def main():
    if sys.platform == "win32":
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")
    args = parser().parse_args()
    try:
        if args.command in ("download", "run"):
            args.directory.mkdir(parents=True, exist_ok=True)
            try:
                source = download(args.url, args.directory, Event(), show_progress, args.cookies)
            except AuthenticationRequired:
                if args.cookies or not sys.stdin.isatty():
                    raise AuthenticationRequired("ورود لازم است؛ در ترمینال تعاملی اجرا کنید یا فایل کوکی معتبر بدهید.")
                source = download_with_browser(args.url)
            print(f"\nDownloaded: {source}")
            if args.command == "download" or source.suffix.lower() == ".mp4":
                return 0
            output = args.directory / (source.stem + ".mp4")
            slides = args.slides
        else:
            source = args.zip
            output = args.output or source.with_suffix(".mp4")
            slides = args.slides
        convert_file(source, output, slides)
        return 0
    except KeyboardInterrupt:
        print("\nCancelled.", file=sys.stderr)
        return 130
    except Exception as error:
        print(f"\nError: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
