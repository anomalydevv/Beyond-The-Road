import json
import os
import sqlite3
import time
from contextlib import closing
from copy import deepcopy
from pathlib import Path

from .sim import landing, occupied, remove_player

ROOT = Path(os.getenv("DUSTBOUND_HOME", Path.home() / "Dustbound"))


def db():
    ROOT.mkdir(parents=True, exist_ok=True)
    link = sqlite3.connect(ROOT / "worlds.sqlite", timeout=1)
    link.execute(
        "CREATE TABLE IF NOT EXISTS worlds (slot INTEGER PRIMARY KEY, stamp TEXT, info TEXT, data TEXT, backup TEXT)"
    )
    return link


def saves():
    with closing(db()) as con:
        return {i: (t, s) for i, t, s in con.execute("SELECT slot, stamp, info FROM worlds")}


def save(w, slot, new_only=False):
    snapshot = deepcopy(w)
    # Guest IDs are connection-local. Reclaim their seat and hand by name on rejoin.
    for i in list(snapshot["people"]):
        if i == "0":
            snapshot["people"].pop(i)
        else:
            remove_player(snapshot, i, saving=True)
    snapshot["resume"] = {"0": deepcopy(w["people"]["0"])}

    snapshot["version"] = 1
    data = json.dumps(snapshot, allow_nan=False, separators=(",", ":"))
    info = f"{w['cars']['0']['km']:.1f} km  /  " + ("Tek oyuncu" if w["limit"] == 1 else f"{w['limit']} kişi")
    with closing(db()) as con, con:
        sql = "INSERT INTO worlds VALUES (?,?,?,?,NULL)"
        if not new_only:
            sql += " ON CONFLICT(slot) DO UPDATE SET backup=worlds.data, data=excluded.data, info=excluded.info, stamp=excluded.stamp"
        con.execute(
            sql,
            (slot, time.strftime("%d.%m.%Y  %H.%M.%S"), info, data),
        )


def load(slot, backup=False):
    with closing(db()) as con:
        row = con.execute("SELECT data,backup FROM worlds WHERE slot=?", (slot,)).fetchone()
    if not row or not row[int(backup)]:
        raise ValueError("Kayıt bulunamadı")
    w = json.loads(row[int(backup)])
    if not isinstance(w, dict) or w.get("version") != 1 or "0" not in w["cars"] or not 1 <= w["limit"] <= 8:
        raise ValueError("Kayıt sürümü uyumsuz")
    from .haul import trailer, transporter
    from .layout import FACTORY

    w.setdefault("trailers", {"1": trailer(w["seed"])})
    w["trailers"].setdefault("2", transporter(w["seed"]))
    # Do not strand players, buildings or parts from the denser original road.
    w.setdefault("route", max(w.get("visited", ()), default=0) + 1)
    w.setdefault("hinges", {})
    w.setdefault("moving", {})
    w.setdefault("zombies", {})
    w.setdefault("cash_drops", {})
    w.setdefault("sticker_claimed", False)
    w.setdefault("guests", {})
    w.setdefault("roster", {})
    w.setdefault("camps", {})
    w.setdefault("people", {})
    for c in w["cars"].values():
        c.pop("wheel_spin", None)
        c.setdefault("hinges", {})
        c.setdefault("rust", {})
        c.setdefault("trailer", "")
        c.setdefault("dome", False)
        c.setdefault("cylinders", FACTORY[c["model"]])
    return w


def restore(w, pid, p):
    name = p["name"]
    old = w.get("resume", {}).pop("0", None) if pid == "0" else w.get("guests", {}).pop(name, None)
    if old:
        p.update(old)
        p.update(name=name, timer=0.0, drag="", drag_car=None, brake_grip=0)
        p.pop("pour", None)
        p.setdefault("total_km", w["cars"]["0"]["km"] if pid == "0" else 0)
        if p["car"]:
            car = w["cars"].get(p["car"])
            if car and p["seat"] in car["parts"] and p["seat"] not in occupied(w, p["car"]):
                p.update(x=car["x"], y=car["y"], z=car["z"])
            else:
                spot = landing(w, car or p) or landing(w, None)
                if spot:
                    p["x"], p["y"], p["z"] = spot
                p.update(car="", seat="", cabin="", sit=0, vy=0)
        if held := p.pop("held_item", None):
            held.update(x=p["x"], y=p["y"] + 1, z=p["z"])
            w["items"][p["hold"]] = held
    elif pid != "0" and name in w["roster"]:
        p["x"], p["y"], p["z"] = w["roster"].pop(name)
    elif pid != "0" and "0" in w["people"]:
        from .sim import blocked, ground

        host = w["people"]["0"]
        if abs(host["z"]) > 28:
            for dx in (3, -3, 5, -5):
                x, z = host["x"] + dx, host["z"]
                if not blocked(w, x, z):
                    p.update(x=x, y=ground(x, z, w["seed"]), z=z)
                    break
    if pid != "0" and not old and name in w.get("wallets", {}):
        p["cash"] = w["wallets"].pop(name)
    w["people"][pid] = p


def settings(data=None):
    ROOT.mkdir(parents=True, exist_ok=True)
    path = ROOT / "settings.json"
    if data is None:
        return json.loads(path.read_text("utf8")) if path.exists() else {}
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf8")
    tmp.replace(path)
