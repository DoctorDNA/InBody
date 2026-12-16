"""Point-and-click front end used by "InBody Report.bat".

Files dropped on the .bat arrive as arguments; anything missing is asked for with file dialogs.
The finished report opens in the default browser.
"""

import sys
import traceback
import webbrowser
from pathlib import Path

HISTORY_TYPES = {".html", ".htm"}
SCAN_TYPES = [("InBody scan", "*.pdf *.png *.jpg *.jpeg *.webp"), ("All files", "*.*")]
REPORT_TYPES = [("Previous InBody report", "*.html *.htm"), ("All files", "*.*")]


def _writable(folder):
    try:
        folder.mkdir(parents=True, exist_ok=True)
        probe = folder / ".write-test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return True
    except OSError:
        return False


def reports_folder():
    """'reports' next to the program if Windows allows writing there, else one in the user's home folder."""
    for folder in (Path.cwd() / "reports", Path.home() / "InBody Reports"):
        if _writable(folder):
            return folder
    raise OSError("No writable folder for reports")


def _split(paths):
    """Previous reports (.html) vs new scans (PDF/pictures/JSON)."""
    history = [p for p in paths if p.suffix.lower() in HISTORY_TYPES]
    scans = [p for p in paths if p.suffix.lower() not in HISTORY_TYPES]
    return history, scans


NEW, ADD = "new", "add"


def _center(root, win):
    try:
        root.eval(f"tk::PlaceWindow {win} center")
    except Exception:
        pass


def ask_mode(root):
    """Start window: two big buttons. Returns NEW, ADD, or None (closed)."""
    import tkinter as tk
    win = tk.Toplevel(root)
    win.title("InBody Report")
    win.attributes("-topmost", True)
    win.resizable(False, False)
    choice = {}

    def pick(mode):
        choice["mode"] = mode
        win.destroy()

    tk.Label(win, text="What would you like to do?", font=("Segoe UI", 13, "bold")).pack(padx=24, pady=(18, 10))
    for mode, title, hint in (
            (NEW, "New report from InBody PDFs", "Pick one or more PDFs (any number). They are put in date order."),
            (ADD, "Add to a previous report", "Pick the last report (.html), then the new PDF(s).")):
        tk.Button(win, text=title, font=("Segoe UI", 11, "bold"), width=34, height=2,
                  command=lambda m=mode: pick(m)).pack(padx=24, pady=(6, 0))
        tk.Label(win, text=hint, font=("Segoe UI", 9), fg="#555").pack(padx=24, pady=(2, 6))
    tk.Button(win, text="Close", width=10, command=win.destroy).pack(pady=(6, 16))
    win.protocol("WM_DELETE_WINDOW", win.destroy)
    _center(root, win)
    win.focus_force()
    root.wait_window(win)
    return choice.get("mode")


class Progress:
    """Small "Reading scan 2 of 6…" window, so a long batch doesn't look frozen."""

    def __init__(self, root):
        import tkinter as tk
        self.win = tk.Toplevel(root)
        self.win.title("InBody Report")
        self.win.attributes("-topmost", True)
        self.win.protocol("WM_DELETE_WINDOW", lambda: None)
        self.label = tk.Label(self.win, text="Starting…", font=("Segoe UI", 11), width=48, justify="center")
        self.label.pack(padx=20, pady=20)
        _center(root, self.win)
        self.win.update()

    def __call__(self, i, n, name):
        left = (n - i + 1) * 10
        self.label.config(text=f"Reading scan {i} of {n}:\n{name}\n\nAbout {left} seconds left…")
        self.win.update()

    def close(self):
        try:
            self.win.destroy()
        except Exception:
            pass


def _pick(filedialog, root, title, types):
    return _split([Path(p) for p in filedialog.askopenfilenames(parent=root, title=title, filetypes=types)])


def main(argv=None):
    import tkinter as tk
    from tkinter import filedialog, messagebox

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)

    reports_dir = reports_folder()

    dropped = [Path(a) for a in (argv if argv is not None else sys.argv[1:])]
    history, scans = _split(dropped)

    if not scans:  # nothing (or only a report) was dropped on the icon
        mode = ADD if history else ask_mode(root)
        if mode is None:
            return 0
        if mode == ADD and not history:
            h, s = _pick(filedialog, root, "Choose the PREVIOUS InBody report (.html)", REPORT_TYPES)
            history += h
            scans += s
            if not history and not scans:
                return 0
        if not scans:
            title = ("Choose the NEW InBody PDF(s) to add — hold Ctrl to select several" if history else
                     "Choose the InBody PDFs — hold Ctrl or press Ctrl+A to select several")
            h, s = _pick(filedialog, root, title, SCAN_TYPES)
            history += h
            scans += s
        if not scans:
            return 0

    argv = ["analyze", *map(str, scans), "--out-dir", str(reports_dir)]
    for h in history:
        argv += ["--history", str(h)]

    from . import cli
    n = sum(1 for p in scans if p.suffix.lower() not in (".json",))
    print(f"Reading {n} scan{'s' if n != 1 else ''}… about 10 seconds each.\n")

    def confirm_mismatch(problem):
        return messagebox.askyesno("Different patient ID?", f"{problem}.\n\nAdd it to this report anyway?",
                                   parent=root)

    def review(scan, problems, filename):
        from .review_form import review as show_form
        return show_form(root, scan, problems, filename)

    progress = Progress(root) if n else None
    try:
        out, warnings = cli.main(argv, confirm_mismatch=confirm_mismatch, review=review,
                                 progress=progress, keep_going=True)
    except SystemExit as e:  # cli reports problems via sys.exit
        messagebox.showerror("InBody", str(e.code), parent=root)
        return 1
    except Exception as e:
        traceback.print_exc()
        messagebox.showerror("InBody", f"Something went wrong:\n\n{e}", parent=root)
        return 1
    finally:
        if progress:
            progress.close()

    from datetime import date
    from .timeline import load_html
    from .analysis import mdy
    dates = [date.fromisoformat(s["test_date"]) for s in load_html(out)["scans"]]
    span = f"{mdy(dates[0])} to {mdy(dates[-1])}" if len(dates) > 1 else mdy(dates[0])
    webbrowser.open(Path(out).resolve().as_uri())
    text = (f"Report made with {len(dates)} scan{'s' if len(dates) != 1 else ''} ({span}).\n\n"
            f"Saved to:\n{Path(out).resolve()}\n\nIt is opening in your browser.")
    if warnings:
        text += ("\n\nPlease look at these:\n• " + "\n• ".join(warnings[:10]))
    messagebox.showinfo("InBody report ready", text, parent=root)
    return 0


if __name__ == "__main__":
    sys.exit(main())
