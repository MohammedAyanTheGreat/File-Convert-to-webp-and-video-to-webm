# V3 - Image -> WEBP / Video -> WEBM Converter
# Threaded conversion with safe Tkinter progress updates and shutdown cleanup.

import os
import queue
import re
import shutil
import subprocess
import sys
import threading
from tkinter import *
from tkinter import filedialog, messagebox, ttk

from PIL import Image


IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".bmp", ".gif", ".tif", ".tiff", ".webp")
VIDEO_EXTENSIONS = (".mp4", ".avi", ".mov", ".mkv", ".wmv", ".flv", ".m4v", ".mpeg", ".mpg", ".3gp", ".webm")
VIDEO_QUALITY_PRESETS = {
    "Tiny": {"crf": "46", "audio_bitrate": "64k"},
    "Smaller": {"crf": "40", "audio_bitrate": "80k"},
    "Balanced": {"crf": "34", "audio_bitrate": "96k"},
    "Higher Quality": {"crf": "28", "audio_bitrate": "128k"},
}

selected_files = []
ui_queue = queue.Queue()
cancel_event = threading.Event()
worker_thread = None
active_process = None
is_closing = False

root = Tk()
root.title("Converter V3 by Mohammed Ayan")
root.geometry("1000x780")

resize_var = IntVar(value=1)
keep_ratio_var = IntVar(value=1)


def log(msg):
    txt.insert(END, msg + "\n")
    txt.see(END)
    root.update_idletasks()


def queue_ui(action, *args):
    ui_queue.put((action, args))


def process_ui_queue():
    try:
        while True:
            action, args = ui_queue.get_nowait()

            if action == "log":
                log(*args)
            elif action == "batch_setup":
                progress["maximum"] = args[0]
                progress["value"] = 0
                video_progress["value"] = 0
                video_percent.config(text="0%")
            elif action == "batch_progress":
                progress["value"] = args[0]
            elif action == "video_progress":
                percent = args[0]
                video_progress["value"] = percent
                video_percent.config(text=f"{percent:.1f}%")
            elif action == "video_reset":
                video_progress["value"] = 0
                video_percent.config(text="0%")
            elif action == "done" and not is_closing:
                set_controls_enabled(True)
                messagebox.showinfo("Done", f"{args[0]} file(s) converted")
            elif action == "cancelled" and not is_closing:
                set_controls_enabled(True)
                log("Conversion cancelled.")
            elif action == "warning" and not is_closing:
                set_controls_enabled(True)
                messagebox.showwarning(*args)
            elif action == "enable_controls":
                set_controls_enabled(args[0])
    except queue.Empty:
        pass

    if not is_closing:
        root.after(100, process_ui_queue)


def set_controls_enabled(enabled):
    state = NORMAL if enabled else DISABLED
    select_files_button.config(state=state)
    select_folder_button.config(state=state)
    convert_button.config(state=state)


def first_image_size():
    for path in selected_files:
        if os.path.splitext(path)[1].lower() in IMAGE_EXTENSIONS:
            try:
                with Image.open(path) as img:
                    return img.size
            except Exception:
                pass
    return None


def update_from_width(event=None):
    if not keep_ratio_var.get():
        return

    size = first_image_size()
    if not size:
        return

    try:
        ow, oh = size
        nw = int(width_entry.get())
        nh = round((nw / ow) * oh)
        height_entry.delete(0, END)
        height_entry.insert(0, str(nh))
    except Exception:
        pass


def update_from_height(event=None):
    if not keep_ratio_var.get():
        return

    size = first_image_size()
    if not size:
        return

    try:
        ow, oh = size
        nh = int(height_entry.get())
        nw = round((nh / oh) * ow)
        width_entry.delete(0, END)
        width_entry.insert(0, str(nw))
    except Exception:
        pass


def select_files():
    global selected_files

    files = filedialog.askopenfilenames(title="Select Files")
    if files:
        selected_files = list(files)
        log(f"Selected {len(selected_files)} file(s)")


def select_folder():
    global selected_files

    folder = filedialog.askdirectory(title="Select Folder")
    if not folder:
        return

    selected_files = []
    for root_dir, _dirs, files in os.walk(folder):
        for file in files:
            selected_files.append(os.path.join(root_dir, file))

    log(f"Found {len(selected_files)} file(s)")


def convert_image(path, settings):
    if cancel_event.is_set():
        raise RuntimeError("Conversion cancelled")

    with Image.open(path) as img:
        if settings["resize"]:
            ow, oh = img.size
            width_text = settings["width"]
            height_text = settings["height"]

            if settings["keep_ratio"]:
                if width_text and not height_text:
                    nw = int(width_text)
                    nh = round((nw / ow) * oh)
                elif height_text and not width_text:
                    nh = int(height_text)
                    nw = round((nh / oh) * ow)
                elif width_text and height_text:
                    nw = int(width_text)
                    nh = int(height_text)
                else:
                    nw, nh = ow, oh

                img = img.resize((nw, nh), Image.LANCZOS)
            elif width_text and height_text:
                img = img.resize((int(width_text), int(height_text)), Image.LANCZOS)

        outdir = os.path.join(os.path.dirname(path), "converted")
        os.makedirs(outdir, exist_ok=True)

        outfile = os.path.join(
            outdir,
            os.path.splitext(os.path.basename(path))[0] + ".webp"
        )

        img.save(outfile, "WEBP", quality=settings["quality"], method=6)

    return outfile


def resource_path(relative_path):
    if hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), relative_path)


def ffmpeg_path():
    bundled = resource_path(os.path.join("ffmpeg", "ffmpeg.exe"))
    if os.path.exists(bundled):
        return bundled

    configured = r"C:\ffmpeg\bin\ffmpeg.exe"
    if os.path.exists(configured):
        return configured

    return shutil.which("ffmpeg") or configured


def convert_video(path, settings):
    global active_process

    outdir = os.path.join(os.path.dirname(path), "converted")
    os.makedirs(outdir, exist_ok=True)

    outfile = os.path.join(
        outdir,
        os.path.splitext(os.path.basename(path))[0] + ".webm"
    )

    video_quality = VIDEO_QUALITY_PRESETS[settings["video_quality"]]

    cmd = [
        ffmpeg_path(),
        "-y",
        "-i", path,
        "-map_metadata", "-1",
        "-sn",
        "-c:v", "libvpx-vp9",
        "-crf", video_quality["crf"],
        "-b:v", "0",
        "-pix_fmt", "yuv420p",
        "-threads", str(max(1, (os.cpu_count() or 2) - 2)),
        "-row-mt", "1",
        "-tile-columns", "3",
        "-frame-parallel", "1",
        "-cpu-used", "6",
        "-c:a", "libopus",
        "-b:a", video_quality["audio_bitrate"],
        "-ac", "2",
    ]

    resolution = settings["resolution"]
    if resolution == "480p":
        cmd += ["-vf", "scale=-1:480"]
    elif resolution == "720p":
        cmd += ["-vf", "scale=-1:720"]
    elif resolution == "1080p":
        cmd += ["-vf", "scale=-1:1080"]
    elif resolution == "1440p":
        cmd += ["-vf", "scale=-1:1440"]
    elif resolution == "4K":
        cmd += ["-vf", "scale=-1:2160"]

    cmd.append(outfile)
    queue_ui("video_reset")

    process = subprocess.Popen(
        cmd,
        stderr=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        universal_newlines=True
    )
    active_process = process

    duration = None

    try:
        for line in process.stderr:
            if cancel_event.is_set():
                process.terminate()
                break

            if duration is None:
                match = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", line)
                if match:
                    hours, minutes, seconds = map(float, match.groups())
                    duration = hours * 3600 + minutes * 60 + seconds

            match = re.search(r"time=(\d+):(\d+):(\d+\.\d+)", line)
            if match and duration:
                hours, minutes, seconds = map(float, match.groups())
                current = hours * 3600 + minutes * 60 + seconds
                percent = min(100, (current / duration) * 100)
                queue_ui("video_progress", percent)
    finally:
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        active_process = None

    if cancel_event.is_set():
        raise RuntimeError("Conversion cancelled")

    if process.returncode != 0:
        raise RuntimeError("FFmpeg failed. Check VP9 encoder support.")

    queue_ui("video_progress", 100)
    return outfile


def file_size_mb(path):
    return os.path.getsize(path) / (1024 * 1024)


def worker(files, settings):
    if not files:
        queue_ui("warning", "Warning", "Select files first.")
        return

    queue_ui("batch_setup", len(files))
    converted = 0

    for index, file in enumerate(files):
        if cancel_event.is_set():
            queue_ui("cancelled")
            return

        ext = os.path.splitext(file)[1].lower()

        try:
            if ext in IMAGE_EXTENSIONS:
                out = convert_image(file, settings)
                queue_ui("log", "Done: " + out)
                converted += 1
            elif ext in VIDEO_EXTENSIONS:
                out = convert_video(file, settings)
                before = file_size_mb(file)
                after = file_size_mb(out)
                saved = before - after
                queue_ui(
                    "log",
                    f"Done: {out} ({before:.2f} MB -> {after:.2f} MB, saved {saved:.2f} MB)"
                )
                converted += 1
            else:
                queue_ui("log", "Skipped: " + file)
        except Exception as exc:
            if cancel_event.is_set():
                queue_ui("cancelled")
                return
            queue_ui("log", "ERROR: " + str(exc))

        queue_ui("batch_progress", index + 1)

    queue_ui("done", converted)


def start():
    global worker_thread

    if worker_thread and worker_thread.is_alive():
        return

    settings = {
        "resize": bool(resize_var.get()),
        "keep_ratio": bool(keep_ratio_var.get()),
        "width": width_entry.get().strip(),
        "height": height_entry.get().strip(),
        "quality": quality_scale.get(),
        "resolution": resolution_combo.get(),
        "video_quality": video_quality_combo.get(),
    }

    cancel_event.clear()
    set_controls_enabled(False)
    worker_thread = threading.Thread(
        target=worker,
        args=(list(selected_files), settings),
        daemon=True
    )
    worker_thread.start()


def stop_running_tasks():
    cancel_event.set()
    process = active_process
    if process and process.poll() is None:
        try:
            process.terminate()
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            try:
                process.kill()
            except Exception:
                pass
        except Exception:
            pass


def on_close():
    global is_closing

    is_closing = True
    stop_running_tasks()
    root.after(200, root.destroy)


Label(root, text="Image -> WEBP | Video -> WEBM Converter V3",
      font=("Segoe UI", 18, "bold")).pack(pady=10)

top = Frame(root)
top.pack(pady=5)

select_files_button = Button(top, text="Select Files", width=20, command=select_files)
select_files_button.grid(row=0, column=0, padx=5)

select_folder_button = Button(top, text="Select Folder", width=20, command=select_folder)
select_folder_button.grid(row=0, column=1, padx=5)

convert_button = Button(top, text="Convert", width=20, command=start)
convert_button.grid(row=0, column=2, padx=5)

settings = LabelFrame(root, text="Image Settings")
settings.pack(fill="x", padx=10, pady=10)

Checkbutton(settings, text="Resize Images", variable=resize_var).grid(row=0, column=0, padx=5)

Label(settings, text="Width").grid(row=0, column=1)
width_entry = Entry(settings, width=10)
width_entry.grid(row=0, column=2)

Label(settings, text="Height").grid(row=0, column=3)
height_entry = Entry(settings, width=10)
height_entry.grid(row=0, column=4)

Checkbutton(settings, text="Keep Aspect Ratio", variable=keep_ratio_var).grid(row=0, column=5, padx=10)

width_entry.bind("<FocusOut>", update_from_width)
height_entry.bind("<FocusOut>", update_from_height)

Label(settings, text="WEBP Quality").grid(row=1, column=0, pady=10)

quality_scale = Scale(settings, from_=1, to=100, orient=HORIZONTAL, length=250)
quality_scale.set(90)
quality_scale.grid(row=1, column=1, columnspan=4, sticky="w")

video_frame = LabelFrame(root, text="Video Settings")
video_frame.pack(fill="x", padx=10, pady=5)

Label(video_frame, text="Resolution").grid(row=0, column=0, padx=5)

resolution_combo = ttk.Combobox(
    video_frame,
    values=["Original", "480p", "720p", "1080p", "1440p", "4K"],
    state="readonly"
)
resolution_combo.set("Original")
resolution_combo.grid(row=0, column=1, padx=5)

Label(video_frame, text="Video Size").grid(row=0, column=2, padx=5)

video_quality_combo = ttk.Combobox(
    video_frame,
    values=list(VIDEO_QUALITY_PRESETS.keys()),
    state="readonly"
)
video_quality_combo.set("Smaller")
video_quality_combo.grid(row=0, column=3, padx=5)

Label(root, text="Current Video Progress").pack()

video_progress = ttk.Progressbar(root, orient="horizontal", length=900, maximum=100)
video_progress.pack(pady=4)

video_percent = Label(root, text="0%")
video_percent.pack()

Label(root, text="Overall Batch Progress").pack()

progress = ttk.Progressbar(root, orient="horizontal", length=900)
progress.pack(pady=8)

txt = Text(root, height=22)
txt.pack(fill="both", expand=True, padx=10, pady=10)

root.protocol("WM_DELETE_WINDOW", on_close)
root.after(100, process_ui_queue)
root.mainloop()
