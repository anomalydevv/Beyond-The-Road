"""Raylib update screen. File and network work stays off the rendering thread."""

import math
import time
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Event, Thread

import pyray as r

from . import updater
from .ui import AMBER, DANGER, GRAY, INK, MINT, PAPER, UI
from .updater import Progress
from .version import VERSION


def transfer(release, events, cancel):
    try:
        events.put(updater.install(release, events.put, cancel))
    except updater.Cancelled:
        return
    except updater.INSTALL_ERRORS as err:
        # Never include a signed CDN URL or a local path in the player-facing error.
        print("Güncelleme:", type(err).__name__)
        if isinstance(err, updater.UpdateError):
            message = str(err)
        elif isinstance(err, PermissionError):
            message = "Kurulum klasörüne yazılamadı."
        else:
            message = "Paket alınamadı. Bağlantını ve disk alanını kontrol et."
        events.put(message)


def road(ui, fraction, color):
    x, y, w = 76, 537, 1128
    mark = x + w * fraction
    ui.rect(x, y, w, 9, 0x475055)
    for i in range(47):
        ui.rect(x + i * 24, y + 3, 11, 2, 0xA6A995)
    ui.rect(x, y, w * fraction, 9, color)
    # A small pickup travels along the same stretch as the measured progress.
    ui.rect(mark - 28, y - 21, 54, 12, color)
    ui.rect(mark - 5, y - 33, 19, 13, color)
    ui.line(mark + 13, y - 31, mark + 21, y - 20, 4, color)
    ui.rect(mark - 1, y - 30, 11, 8, INK)
    ui.rect(mark + 23, y - 19, 4, 4, PAPER)
    for dx in (-17, 16):
        ui.circle(mark + dx, y - 9, 8, INK)
        ui.circle(mark + dx, y - 9, 4, color)


def draw(ui, version, status, error="", remaining=0):
    ui.start()
    r.clear_background(r.BLACK)
    ui.film.draw(ui.width, round(ui.y + 451 * ui.s), True)
    ui.logo(76, 56)
    ui.text("DUSTBOUND", 135, 55, 38, PAPER, 2, spacing=3)
    ready = status.fraction >= 1
    color = DANGER if error else MINT if ready else AMBER
    ui.text(
        "Güncelleme durdu" if error else "Oyun açılıyor" if ready else "Güncelleniyor", 71, 278, 78, PAPER, 1
    )
    if error:
        ui.text(error, 77, 378, 29, color, 1, maxw=1095)
    else:
        ui.text(f"Dustbound {VERSION}   /   Yeni sürüm {version}", 78, 378, 28, PAPER, 2)
    ui.rect(0, 450, 1280, 270, 0x0C161B)
    ui.text("Mevcut sürüm korunuyor" if error else status.stage, 76, 466, 28, PAPER, 2)
    ui.text(f"%{int(status.fraction * 100)}", 1204, 461, 35, color, 2, 1)
    road(ui, status.fraction, color)
    ui.text(
        f"Mevcut sürüm {remaining} saniye içinde açılacak." if error else status.detail, 76, 568, 25, GRAY, 2
    )
    if ready and not error:
        return ""
    mx, my = ui.mouse

    def link(x, w, label, shortcut, code):
        over = x <= mx <= x + w and 607 <= my <= 676
        ui.rect(x, 607, w, 69, 0x34444A if over else 0x233137)
        ui.text(shortcut, x + 18, 626, 25, AMBER, 2)
        ui.text(label, x + (100 if code == r.KEY_ENTER else 80), 626, 24, PAPER, 2)
        return r.is_key_pressed(code) or (over and r.is_mouse_button_pressed(0))

    if error:
        if link(76, 300, "Tekrar dene", "Enter", r.KEY_ENTER):
            return "retry"
    else:
        ui.text("Güncelleme bitince oyun otomatik açılacak.", 76, 627, 24, PAPER, 2)
    return "skip" if link(883, 321, "Mevcut sürümü aç", "Esc", r.KEY_ESCAPE) else ""


def show(release):
    r.set_trace_log_level(4)
    r.set_config_flags(r.FLAG_MSAA_4X_HINT)
    r.init_window(960, 540, "Dustbound | Güncelleme")
    r.set_exit_key(0)
    r.set_target_fps(30)
    ui = UI()
    cancel = Event()
    child = None
    try:
        while True:
            events = SimpleQueue()
            status = Progress("İndirme başlıyor", 0, "GitHub’a bağlanılıyor")
            error = ""
            worker = Thread(target=transfer, args=(release, events, cancel), daemon=True)
            worker.start()
            while True:
                if r.window_should_close():
                    return True, ""
                try:
                    while True:
                        event = events.get_nowait()
                        if isinstance(event, Progress):
                            status = event
                        elif isinstance(event, Path):
                            folder = event
                            try:
                                child = updater.start(folder, first=True)
                                status = Progress("Güncelleme tamamlandı", 1, "Ana menü hazırlanıyor")
                                deadline = time.monotonic() + 30
                            except OSError:
                                error = "Yeni sürüm başlatılamadı."
                                deadline = time.monotonic() + 8
                        else:
                            error = event
                            deadline = time.monotonic() + 8
                except Empty:
                    if not worker.is_alive() and child is None and not error and events.empty():
                        error = "Kurulum tamamlanamadı."
                        deadline = time.monotonic() + 8
                if child is not None:
                    if (folder / ".ready").is_file():
                        return True, ""
                    if child.poll() is None:
                        if time.monotonic() >= deadline:
                            return True, ""
                    else:
                        child = None
                        error = "Yeni sürüm açılamadı."
                        deadline = time.monotonic() + 8
                seconds = math.ceil(deadline - time.monotonic()) if error else 0
                r.begin_drawing()
                choice = draw(ui, release.version, status, error, seconds)
                r.end_drawing()
                if choice == "skip" or error and seconds <= 0:
                    return False, "Mevcut sürümle devam ediyorsun."
                if choice == "retry":
                    break
    finally:
        cancel.set()
        ui.close()
        r.close_window()
