from pathlib import Path
import re
import subprocess
import tempfile
import sys
import xml.etree.ElementTree as xml
import zipfile
from PIL import Image, ImageDraw


def frames(events, duration, slides=None):
    pages = {}
    current = None
    backgrounds = {}
    message = next(events, None)
    dirty = True
    for second in range(duration):
        while message is not None and int(message.get("time")) <= second * 1000:
            action = message.findtext("String", "")
            for change in message.findall("Array/Object"):
                key = change.findtext("name", "")
                if action == "setPdfContentSo" and key == "memento" and current is None:
                    match = re.search(r"tPgNum-(\d+)", change.findtext("newValue", ""))
                    if match:
                        current = match.group(1)
                        dirty = True
                elif action == "setWBSo" and key == "currentPage":
                    current = change.findtext("newValue")
                    dirty = True
                elif action.startswith("set_WB_So_") and key.isdigit():
                    page = action.split("_")[-1]
                    strokes = pages.setdefault(page, {})
                    shape = change.find("newValue")
                    if shape is None or change.findtext("code") == "delete":
                        strokes.pop(key, None)
                    elif shape.find("pts") is not None:
                        strokes[key] = shape
                    dirty |= page == current
            message = next(events, None)
        if dirty:
            canvas = Image.new("RGB", (1280, 900), "white")
            draw = ImageDraw.Draw(canvas)
            if slides is not None and current and 2 <= int(current) < len(slides):
                if current not in backgrounds:
                    pix = slides[int(current)].get_pixmap(dpi=108)
                    backgrounds[current] = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                canvas.paste(backgrounds[current], (16, 12))
            elif slides is None and not pages.get(current):
                draw.text((510, 430), "Adobe Connect  |  Audio", fill="#405570", font_size=24)
            for shape in pages.get(current, {}).values():
                left, top, width, height = [float(shape.findtext(field)) for field in ("x", "y", "width", "height")]
                points = [(16 + 1.5*(left + width*float(point.findtext("x"))),
                           12 + 1.5*(top + height*float(point.findtext("y"))))
                          for point in shape.findall("pts/Object")]
                if points:
                    color = int(float(shape.findtext("strokeCol", "0"))) & 0xffffff
                    weight = max(1, round(1.5*float(shape.findtext("strokeWeight", "2"))))
                    draw.line(points + points[-1:], fill=f"#{color:06x}", width=weight, joint="curve")
            frame = canvas.tobytes()
            dirty = False
        yield frame


def convert(source, output, slides=None, stop=None, progress=None):
    from imageio_ffmpeg import get_ffmpeg_exe
    encoder = get_ffmpeg_exe()
    creation_flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    with zipfile.ZipFile(source) as archive, tempfile.TemporaryDirectory() as scratch:
        timeline = xml.fromstring(archive.read("mainstream.xml"))
        starts = {}
        screens = {}
        for event in timeline.findall("Message"):
            payload = " ".join(event.itertext())
            for track in re.findall(r"screenshare_\d+_\d+", payload, re.I):
                screens.setdefault(track, []).append(int(event.get("time")))
            for track in re.findall(r"cameraVoip_\d+_\d+", payload):
                starts.setdefault(track, int(event.get("time")))
        board = (xml.fromstring(archive.read("ftcontent1.xml")).findall("Message")
                 if "ftcontent1.xml" in archive.namelist() else [])
        if not starts or not (board or screens):
            raise ValueError("Unsupported recording")
        duration = max(int(board[-1].get("time")) if board else 0, int(timeline[-1].get("time"))) // 1000 + 1
        args = [encoder, "-v", "error", "-n", "-f", "rawvideo", "-pixel_format", "rgb24",
                "-video_size", "1280x900", "-framerate", "1", "-i", "pipe:0"]
        filters = []
        for track, delay in starts.items():
            local = Path(scratch) / (track + ".flv")
            local.write_bytes(archive.read(local.name))
            probe = subprocess.run(
                [encoder, "-v", "error", "-i", local, "-map", "0:a:0",
                 "-frames:a", "1", "-f", "s16le", "pipe:1"],
                capture_output=True, creationflags=creation_flags)
            if not probe.stdout:
                continue
            index = len(filters) + 1
            args.extend(["-i", local])
            filters.append(f"[{index}:a]aresample=24000:async=1:first_pts=0,adelay={delay}:all=1[a{index}]")
        audio_count = len(filters)
        if not audio_count:
            raise ValueError("No playable audio tracks")
        labels = "".join(f"[a{index+1}]" for index in range(audio_count))
        filters.append(f"{labels}amix=inputs={audio_count}:normalize=0,apad[mix]")
        video = "0:v"
        if screens:
            args.insert(1, "-copyts")
            filters.append("[0:v]fps=3,scale=1620:1080:force_original_aspect_ratio=decrease,pad=1620:1080:(ow-iw)/2:(oh-ih)/2,setsar=1[base]")
            video = "[base]"
            for index, (track, times) in enumerate(screens.items(), audio_count+1):
                local = Path(scratch) / (track + ".flv")
                local.write_bytes(archive.read(local.name))
                args.extend(["-i", local])
                start = times[0]/1000
                end = times[-1]/1000 if len(times)>1 else duration
                filters.append(f"[{index}:v]scale=1620:1080:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=1620:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,setpts=PTS+{start}/TB[s{index}]")
                filters.append(f"{video}[s{index}]overlay=enable='between(t,{start},{end})'[v{index}]")
                video = f"[v{index}]"
        args.extend(["-filter_complex", ";".join(filters), "-map", video, "-map", "[mix]",
                     "-t", str(duration), "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
                     "-pix_fmt", "yuv420p", "-g", "10", "-c:a", "aac", "-b:a", "64k", output])
        with subprocess.Popen(args, stdin=subprocess.PIPE, creationflags=creation_flags) as proc:
            for second, frame in enumerate(frames(iter(board), duration, slides)):
                if stop is not None and stop.is_set():
                    proc.terminate()
                    return
                proc.stdin.write(frame)
                if progress and second % max(1, duration // 100) == 0:
                    progress(second, duration)
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError("FFmpeg failed")


if __name__ == "__main__":
    import sys
    source = Path(sys.argv[1])
    if len(sys.argv) > 2:
        import pymupdf
        with pymupdf.open(sys.argv[2]) as slides:
            convert(source, source.stem + "-slides.mp4", slides)
    else:
        convert(source, source.with_suffix(".mp4").name)
