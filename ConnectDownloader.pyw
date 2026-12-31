import os
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Event, Thread
from time import monotonic
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from urllib.error import HTTPError, URLError
import webbrowser
import tempfile
from contextlib import nullcontext

from downloader import Cancelled, download, download_target


class App:
    def __init__(self, root):
        self.root = root
        root.title("دریافت ضبط‌های ادوبی کانکت")
        root.geometry("760x640")
        root.minsize(560, 500)
        root.configure(bg="#edf2f8")
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.events = SimpleQueue()
        self.stop = Event()
        self.worker = None
        self.closing = False
        default = Path.home() / "Downloads"
        self.folder = tk.StringVar(value=str(default if default.is_dir() else Path.home()))
        self.status = tk.StringVar(value="آماده")
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TButton", font=("Segoe UI", 11), padding=(12, 6))
        style.configure("Accent.TButton", foreground="white", background="#12675d")
        style.map("Accent.TButton", background=[("disabled", "#768b8a"), ("active", "#0c5149")])
        header = tk.Frame(root, bg="#10263e", padx=24, pady=18)
        header.pack(fill="x")
        tk.Label(header, text="دانلود ضبط‌های ادوبی کانکت", bg="#10263e", fg="white",
                 font=("Segoe UI", 20, "bold")).pack(anchor="e")
        tk.Label(header, text="دریافت گروهی فایل‌های ZIP و MP4", bg="#10263e",
                 fg="#a9c6e2", font=("Segoe UI", 11)).pack(anchor="e")
        body = tk.Frame(root, bg="#edf2f8", padx=24, pady=14)
        body.pack(fill="both", expand=True)
        tk.Label(body, text="لینک هر ضبط یا فایل مستقیم را در یک خط وارد کنید",
                 bg="#edf2f8", fg="#10263e", font=("Segoe UI", 11)).pack(anchor="e")
        self.links = tk.Text(body, height=6, wrap="char", font=("Consolas", 11),
                             padx=10, pady=8, relief="flat")
        self.links.pack(fill="both", expand=True, pady=(5, 10))
        self.links.focus_set()
        self.links.bind("<<Paste>>", self.paste_links)
        browser_row = tk.Frame(body, bg="#edf2f8")
        browser_row.pack(fill="x", pady=(0, 10))
        ttk.Button(browser_row, text="باز کردن ضبط برای ورود",
                   command=lambda: self.open_in_browser(False)).pack(side="right")
        ttk.Button(browser_row, text="دانلود با مرورگر",
                   command=lambda: self.open_in_browser(True)).pack(side="right", padx=8)
        ttk.Button(browser_row, text="چسباندن لینک", command=self.paste_links).pack(side="left")
        tk.Label(body, text="برای کلاس خصوصی، روی خط لینک کلیک کنید، وارد حساب شوید و «دانلود با مرورگر» را بزنید.",
                 bg="#edf2f8", fg="#10263e", font=("Segoe UI", 10)).pack(anchor="e", pady=(0, 8))
        row = tk.Frame(body, bg="#edf2f8")
        row.pack(fill="x", pady=(0, 10))
        ttk.Button(row, text="انتخاب پوشه", command=self.choose).pack(side="right")
        ttk.Entry(row, textvariable=self.folder, state="readonly").pack(side="right", fill="x", expand=True, padx=8)
        ttk.Button(row, text="باز کردن پوشه", command=self.reveal).pack(side="left")
        self.movie_button = ttk.Button(body, text="تبدیل ضبط ZIP به فیلم MP4", style="Accent.TButton",
                                       command=self.choose_movie)
        self.movie_button.pack(fill="x", pady=(0, 8))
        actions = tk.Frame(body, bg="#edf2f8")
        actions.pack(fill="x")
        self.start_button = ttk.Button(actions, text="دانلود بدون ورود", style="Accent.TButton", command=self.start)
        self.start_button.pack(side="right")
        self.stop_button = ttk.Button(actions, text="توقف", command=self.cancel, state="disabled")
        self.stop_button.pack(side="right", padx=8)
        tk.Label(actions, textvariable=self.status, bg="#edf2f8",
                 fg="#10263e", font=("Segoe UI", 10)).pack(side="left")
        self.bar = ttk.Progressbar(body, maximum=100)
        self.bar.pack(fill="x", pady=10)
        self.log = tk.Text(body, height=6, state="disabled", wrap="word", bg="#fff",
                           font=("Segoe UI", 10), padx=10, pady=8, relief="flat")
        self.log.pack(fill="both", expand=True)
        root.after(80, self.poll)

    def paste_links(self, event=None):
        try:
            clipboard = self.root.clipboard_get()
        except tk.TclError:
            clipboard = ""
        if not clipboard.strip():
            messagebox.showinfo("چسباندن لینک", "اول آدرس را از مرورگر کپی کنید.")
            return "break"
        selected = self.links.tag_ranges("sel")
        if selected:
            self.links.delete(*selected)
        self.links.insert("insert", clipboard.strip())
        self.links.see("insert")
        self.links.focus_set()
        return "break"

    def choose(self):
        folder = filedialog.askdirectory(initialdir=self.folder.get())
        if folder:
            self.folder.set(folder)

    def open_in_browser(self, for_download):
        raw = self.links.get("insert linestart", "insert lineend").strip()
        try:
            target, _, _ = download_target(raw)
            if not webbrowser.open(target if for_download else raw, new=2):
                messagebox.showerror("مرورگر", "مرورگر پیش‌فرض باز نشد.")
        except ValueError:
            messagebox.showinfo("لینک ضبط", "نشانگر را روی خطی بگذارید که لینک کامل ضبط را دارد.")
        except (OSError, webbrowser.Error):
            messagebox.showerror("مرورگر", "مرورگر پیش‌فرض باز نشد.")

    def reveal(self):
        try:
            os.startfile(self.folder.get())
        except OSError:
            messagebox.showerror("خطا", "پوشه باز نشد.")

    def choose_movie(self):
        folder = Path(self.folder.get())
        source = filedialog.askopenfilename(title="انتخاب فایل ضبط کلاس", initialdir=folder,
                                            filetypes=[("Adobe Connect", "*.zip")])
        if not source:
            return
        source = Path(source)
        use_pdf = messagebox.askyesnocancel("اسلایدهای کلاس", "فایل PDF اسلایدها را اضافه می‌کنید؟\nاشتراک صفحه در هر دو حالت به‌صورت خودکار اضافه می‌شود.")
        if use_pdf is None:
            return
        pdf = None
        if use_pdf:
            pdf = filedialog.askopenfilename(title="انتخاب اسلایدهای همین کلاس", initialdir=source.parent,
                                             filetypes=[("PDF", "*.pdf")])
            if not pdf:
                return
        self.stop.clear()
        self.start_button.configure(state="disabled")
        self.movie_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.worker = Thread(target=self.make_movie, args=(source, pdf, folder), daemon=True)
        self.worker.start()

    def make_movie(self, source, pdf, folder):
        self.events.put(("item", "در حال ساخت فیلم…"))
        status = "تبدیل ناموفق بود"
        try:
            from movie import convert
            if pdf:
                import pymupdf
            def progress(count, total):
                self.events.put(("progress", (count, total)))
            with tempfile.TemporaryDirectory(dir=folder) as scratch:
                temp = Path(scratch) / "movie.mp4"
                with (pymupdf.open(pdf) if pdf else nullcontext()) as slides:
                    convert(source, temp, slides, self.stop, progress)
                if not self.stop.is_set():
                    stem = source.stem + ("-slides" if pdf else "")
                    output = folder / (stem + ".mp4")
                    number = 1
                    while output.exists():
                        number += 1
                        output = folder / f"{stem} ({number}).mp4"
                    temp.rename(output)
                    self.events.put(("log", str(output)))
                    status = "فیلم آماده شد"
        except Exception as error:
            if not self.stop.is_set():
                self.events.put(("log", f"فایل ضبط، اسلایدها و پوشهٔ مقصد را بررسی کنید. {error}"))
        finally:
            self.events.put(("done", "متوقف شد" if self.stop.is_set() else status))

    def start(self):
        urls = list(dict.fromkeys(line.strip() for line in
                                 self.links.get("1.0", "end").splitlines() if line.strip()))
        folder = self.folder.get()
        if not urls or not Path(folder).is_dir():
            messagebox.showinfo("دانلود", "لینک و پوشهٔ مقصد را بررسی کنید.")
            return
        self.stop.clear()
        self.start_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.movie_button.configure(state="disabled")
        self.worker = Thread(target=self.run, args=(urls, folder), daemon=True)
        self.worker.start()

    def cancel(self):
        self.stop.set()
        self.stop_button.configure(state="disabled")
        self.status.set("در حال توقف…")

    def close(self):
        if self.worker:
            self.closing = True
            self.cancel()
        else:
            self.root.destroy()

    def run(self, urls, folder):
        saved = failed = 0
        try:
            for index, url in enumerate(urls, 1):
                if self.stop.is_set():
                    break
                self.events.put(("item", f"فایل {index} از {len(urls)}"))
                last_update = 0

                def progress(count, total):
                    nonlocal last_update
                    now = monotonic()
                    if now - last_update >= 0.1:
                        last_update = now
                        self.events.put(("progress", (count, total)))

                try:
                    path = download(url, folder, self.stop, progress)
                    saved += 1
                    report = f"ذخیره شد: {path.name}"
                except Cancelled:
                    break
                except HTTPError as error:
                    failed += 1
                    report = f"خطای سرور ({error.code})؛ لینک یا مجوز دانلود را بررسی کنید."
                    error.close()
                except (URLError, TimeoutError):
                    failed += 1
                    report = "اتصال به سرور برقرار نشد یا قطع شد."
                except ValueError as error:
                    failed += 1
                    report = str(error)
                except Exception:
                    failed += 1
                    report = "دریافت یا ذخیرهٔ فایل ناموفق بود."
                self.events.put(("log", f"{index} | {report}"))
        finally:
            prefix = "متوقف شد" if self.stop.is_set() else "پایان"
            self.events.put(("done", f"{prefix} · {saved} ذخیره · {failed} ناموفق"))

    def poll(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "item":
                    if not self.stop.is_set():
                        self.status.set(value)
                    self.bar["value"] = 0
                elif kind == "progress" and not self.stop.is_set():
                    count, total = value
                    self.bar["value"] = min(100, 100 * count / total) if total else 0
                elif kind == "log":
                    self.log.configure(state="normal")
                    self.log.insert("end", value + "\n")
                    self.log.see("end")
                    self.log.configure(state="disabled")
                elif kind == "done":
                    self.worker = None
                    if self.closing:
                        self.root.destroy()
                        return
                    self.bar["value"] = 0
                    self.status.set(value)
                    self.start_button.configure(state="normal")
                    self.movie_button.configure(state="normal")
                    self.stop_button.configure(state="disabled")
        except Empty:
            pass
        self.root.after(80, self.poll)


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
