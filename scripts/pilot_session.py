"""Private desktop supervisor for the fixed three-seed free-tier pilot."""

import json
import multiprocessing as mp
import os
import queue
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from scripts import three_way as pilot

SEEDS = (42, 43, 44)
VAULT = "NeuroSanESP/Gemini/three-way-v2/42-43-44"
RECOVERABLE = {"provider_error", "agent_exception", "interrupted"}
TRANSIENT = {"time_limit", "rate_limit", "quota"}


def save_keys(store, keys):
    record = dict(
        TargetName=VAULT,
        UserName="ESP Gemini seeds 42-44",
        Type=store.CRED_TYPE_GENERIC,
        Persist=store.CRED_PERSIST_LOCAL_MACHINE,
        CredentialBlob=json.dumps(dict(zip(SEEDS, keys, strict=True))),
    )
    store.CredWrite(record, 0)
    if load_keys(store) != keys:
        raise ValueError("Credential verification failed")


def load_keys(store):
    data = json.loads(store.CredRead(VAULT, store.CRED_TYPE_GENERIC, 0)["CredentialBlob"])
    if not isinstance(data, dict) or set(data) != set(map(str, SEEDS)):
        raise ValueError("Invalid seed mapping")
    return [data[str(seed)] for seed in SEEDS]


def valid(keys):
    return len(keys) == len(set(keys)) == 3 and all(
        key
        and not pilot.key_problem(key, "GOOGLE_API_KEY")
        and not pilot.byok.mismatched_key("gemini", key)
        for key in keys
    )


def delay(reason, count, now=None):
    if reason in RECOVERABLE:
        return 90 if count == 1 else None
    if count >= 5:
        return None
    if reason == "time_limit":
        return 65 * min(count, 3)
    if reason == "rate_limit" and count == 1:
        return 90
    if reason in {"quota", "rate_limit"}:
        pacific = ZoneInfo("America/Los_Angeles")
        local = (now or datetime.now(UTC)).astimezone(pacific)
        reset = datetime.combine(local.date() + timedelta(days=1), time(0, 2), pacific)
        return int(reset.timestamp() - local.timestamp()) + 1
    return None


def remaining_wait(folder, now=None):
    paths = sorted(folder.glob("attempt-*.json"))
    if not paths:
        return 0
    last = paths[-1]
    reason = json.loads(last.read_text(encoding="utf8"))["data"].get("failure")
    if reason not in {"quota", "rate_limit"} | RECOVERABLE:
        return 0
    start = datetime.fromtimestamp(last.stat().st_mtime, UTC)
    seconds = delay(reason, 1 if reason in RECOVERABLE else 2, start)
    return max(0, int(seconds - ((now or datetime.now(UTC)) - start).total_seconds()))


def run_seed(seed, key, notify, wait):
    folder = pilot.RUNS / "gemini" / str(seed)
    if pilot.byok.PROVIDERS["gemini"][1] != pilot.MODEL:
        raise SystemExit("Model changed")

    def request(genome, task):
        digest = genome.genome_hash()
        previous = []
        for path in folder.glob("attempt-*.json"):
            row = json.loads(path.read_text(encoding="utf8"))["data"]
            if (row["genome_hash"], row["task_id"]) == (digest, task.task_id) and row.get(
                "failure"
            ) in TRANSIENT:
                previous.append(row)
        if len(previous) >= 5:
            raise SystemExit("Retry ceiling")
        notify(f"Running {task.task_id} | {len(previous)} prior transient failures")
        result = pilot.byok.ask("gemini", key, digest, task.question, candidate=genome.canonical())
        if key in json.dumps(result):
            raise SystemExit("Unsafe worker response")
        return result

    with pilot.FileLock(folder / "run.lock"):
        paths = sorted(folder.glob("attempt-*.json"))
        if paths:
            rows = [json.loads(p.read_text(encoding="utf8"))["data"] for p in paths]
            last = rows[-1]
            if last.get("failure") in RECOVERABLE and sum(
                r["genome_hash"] == last["genome_hash"]
                and r["task_id"] == last["task_id"]
                and r.get("failure") in RECOVERABLE for r in rows
            ) >= 2:
                raise SystemExit("Repeated failure. Review journal before retrying.")
        seconds = remaining_wait(folder)
        if seconds:
            resume = datetime.now().astimezone() + timedelta(seconds=seconds)
            notify(f"Saved retry wait until {resume:%d %b %H:%M:%S}")
            if wait(seconds):
                raise SystemExit("Stopped locally")
        while True:
            try:
                return pilot.run(folder, seed, request, True)
            except SystemExit as exc:
                if not str(exc).startswith("Stopped:"):
                    raise
                paths = sorted(folder.glob("attempt-*.json"))
                rows = [json.loads(p.read_text(encoding="utf8"))["data"] for p in paths]
                last = rows[-1]
                reason = last["failure"]
                group = RECOVERABLE if reason in RECOVERABLE else TRANSIENT
                count = sum(
                    r["genome_hash"] == last["genome_hash"]
                    and r["task_id"] == last["task_id"]
                    and r.get("failure") in group
                    for r in rows
                )
                seconds = delay(reason, count)
                if seconds is None or len(rows) >= pilot.DEFAULT_LIMITS["attempts"]:
                    raise
                resume = datetime.now().astimezone() + timedelta(seconds=seconds)
                notify(f"{last['task_id']} | {reason} | retry at {resume:%d %b %H:%M:%S}")
                if wait(seconds):
                    raise SystemExit("Stopped locally") from None


def worker(seed, key, updates):
    import time as clock

    def notify(message):
        updates.put((seed, message))

    try:
        run_seed(seed, key, notify, clock.sleep)
        notify("Complete")
    except (SystemExit, Exception) as exc:
        reason = str(exc) if isinstance(exc, SystemExit) else type(exc).__name__
        if key in reason or len(reason) > 100:
            reason = "Check journal"
        notify("Stopped | " + reason)


def main():
    import tkinter as tk
    from tkinter import messagebox, ttk

    for name in ("GOOGLE_API_KEY", "GEMINI_API_KEY", "GOOGLE_APPLICATION_CREDENTIALS"):
        os.environ.pop(name, None)
    os.environ["ESP_NO_DOTENV"] = "1"
    os.environ["PYTHON_DOTENV_DISABLED"] = "1"
    ctx = mp.get_context("spawn")
    updates = ctx.Queue()
    jobs = []
    win = tk.Tk()
    win.title("ESP | Resume Gemini pilot")
    box = ttk.Frame(win, padding=22)
    box.pack(fill="both", expand=True)
    ttk.Label(box, text="Resume saved Gemini runs", font=("Segoe UI", 15, "bold")).pack(anchor="w")
    ttk.Label(
        box, text="Use the original projects in the same order. Keep this window open."
    ).pack()
    entries, labels = [], {}
    for i, seed in enumerate(SEEDS, 1):
        ttk.Label(box, text=f"Seed {seed}  /  Project {i}").pack(anchor="w", pady=(12, 2))
        field = ttk.Entry(box, width=62, show="*")
        field.pack(fill="x")
        entries.append(field)
        labels[seed] = ttk.Label(box, text="Waiting for local key")
        labels[seed].pack(anchor="w")
    ok = tk.BooleanVar()
    confirm = ttk.Checkbutton(box, variable=ok, text="All three projects have billing disabled.")
    confirm.pack(anchor="w", pady=12)
    remember = tk.BooleanVar(value=os.name == "nt")
    ttk.Checkbutton(box, variable=remember, text="Save in Windows Credential Manager").pack()
    note = ttk.Label(box, text="Leave all fields blank to reuse saved keys.")
    note.pack(anchor="w")

    def start():
        keys = [field.get().strip() for field in entries]
        if not ok.get():
            note.config(text="Confirm billing is disabled first.")
            return
        reuse = not any(keys)
        if reuse:
            try:
                import win32cred

                keys = load_keys(win32cred)
            except Exception:
                note.config(text="No usable saved keys. Enter all three once.")
                return
        if not valid(keys):
            note.config(text="Confirm free tier and enter three distinct valid keys.")
            return
        if remember.get() and not reuse:
            try:
                import win32cred

                save_keys(win32cred, keys)
            except Exception:
                note.config(text="Windows vault write failed. No runs started.")
                return
        button.state(["disabled"])
        confirm.state(["disabled"])
        for seed, field, key in zip(SEEDS, entries, keys, strict=True):
            field.delete(0, "end")
            field.state(["disabled"])
            labels[seed].config(text="Starting or waiting for existing seed lock")
            proc = ctx.Process(target=worker, args=(seed, key, updates), daemon=True)
            proc.start()
            jobs.append(proc)
        note.config(text="Keep this window open. Timeouts and quota waits resume automatically.")

    def refresh():
        while True:
            try:
                seed, message = updates.get_nowait()
            except queue.Empty:
                break
            labels[seed].config(text=message)
        win.after(1000, refresh)

    def close():
        if any(p.is_alive() for p in jobs) and not messagebox.askyesno(
            "Stop pilot?", "Stop active sessions? Saved answers will be preserved."
        ):
            return
        win.destroy()

    button = ttk.Button(box, text="Resume all three", command=start)
    button.pack(pady=(12, 0))
    win.protocol("WM_DELETE_WINDOW", close)
    entries[0].focus()
    refresh()
    win.mainloop()


if __name__ == "__main__":
    main()
