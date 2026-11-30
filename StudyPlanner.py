"""StudyPlanner - a small bilingual (DE/EN) task manager built with tkinter.

Changes compared with the first version (UX fixes):
  1. Language switch shows both options "DE | EN"; the active one is highlighted.
  2. Better text contrast (TEXT_MUTED is dark enough for a 4.5:1 ratio on cream).
  3. The celebration button is called "Neue Aufgabe planen" and moves the cursor
     into the input field.
  4. The tick box is drawn in code (green box + pixel tick) instead of a tiny image.
  5. Bigger delete button (32x32 px) with a hover colour, plus an "Undo" bar.
  6. Study-specific: optional course tag and due date; tasks are sorted by due date
     and "due today" / "overdue" are highlighted.
     The date field adds the dots itself (type 12102026 -> 12.10.2026) and has
     limits: day 01-31, month 01-12, year 20xx, real calendar dates only (no 31.04.,
     29.02. only in leap years), no dates in the past (ALLOW_PAST_DATES) and at most
     MAX_YEARS_AHEAD years ahead. Change these two settings near the top of the file.
  7. root.mainloop() added so the window stays open.
"""

import json
import re
import tkinter as tk
from datetime import date
from pathlib import Path
from tkinter import font as tkfont

BASE_DIR = Path(__file__).parent
DATA_FILE = BASE_DIR / "tasks.json"
ASSETS_DIR = BASE_DIR / "assets"  # your pixel-art files live here

# --- Colour palette ---
SAGE = "#E2E8D5"
CREAM = "#F5F2E9"
BARK = "#5C4033"
MUTED = "#A89886"         # decorative only (too light for text)
TEXT_MUTED = "#6B5A4A"    # readable secondary text (about 5.9:1 on cream)
ACCENT = "#5F7F4A"        # darker green for the Add button
ACCENT_HOVER = "#4E6B3C"
LINE = "#DDD6C5"          # thin separator line between tasks
AMBER_TEXT = "#8A5A00"    # "due today" (5.3:1 on cream)
RED_TEXT = "#9B2C2C"      # "overdue" and error messages (6.7:1 on cream)

# --- Icons: name -> (file name, scale) ---
# scale  2 = twice as big (zoom), 1 = original size, -2 = half size (subsample).
# The tick box and the delete cross are now drawn in code, so only the
# decorative pixel art is loaded from files.
ICON_FILES = {
    "add": ("add.png", 1),
    "book": ("book.png", 3),
    "paw": ("paw.png", 1),
    "left_cat": ("left_cat.png", 2),
    "right_cat": ("right_cat.png", 2),
    # Celebration picture (optional): if missing, right_cat is shown instead.
    "celebrate": ("celebrate.png", 4),
}

# Optional animated celebration: put a GIF at assets/celebrate.gif
CELEBRATE_GIF = ASSETS_DIR / "celebrate.gif"
GIF_DELAY_MS = 120  # time between GIF frames

MAX_TASK_LENGTH = 80    # longest allowed task text
MAX_COURSE_LENGTH = 20  # longest allowed course tag
UNDO_MS = 5000          # how long the "Undo" bar stays visible

# --- Limits for the due date ---
ALLOW_PAST_DATES = False  # a new task cannot be due in the past
MAX_YEARS_AHEAD = 2       # latest allowed year = this year + 2

# Set to False if the plus icon looks hard to see on the green Add button.
ADD_BUTTON_USES_ICON = True

TRANSLATIONS = {
    "de": {
        "header": "Meine Aufgaben",
        "add": "Hinzufügen",
        "placeholder": "Neue Aufgabe eingeben …",
        "course_placeholder": "Fach (optional)",
        "due_placeholder": "Fällig: TTMMJJJJ",
        "empty": "Noch keine Aufgaben.\nZeit, etwas zu planen!",
        "progress": "{done}/{total} erledigt",
        "clear": "Erledigte löschen",
        "done_title": "Alles geschafft!",
        "done_sub": "Gut gemacht – du hast alle Aufgaben erledigt.",
        "done_btn": "Neue Aufgabe planen",
        "due_label": "fällig {date}",
        "due_today": "heute fällig",
        "overdue": "überfällig ({date})",
        "deleted": "Aufgabe gelöscht",
        "undo": "Rückgängig",
        "bad_date": "Dieses Datum gibt es nicht. Beispiel: 12102026.",
        "past_date": "Das Datum liegt in der Vergangenheit.",
        "far_date": "Bitte ein Datum bis {year} wählen.",
    },
    "en": {
        "header": "My Tasks",
        "add": "Add",
        "placeholder": "Enter a new task …",
        "course_placeholder": "Course (optional)",
        "due_placeholder": "Due: DDMMYYYY",
        "empty": "No tasks yet.\nTime to plan something!",
        "progress": "{done}/{total} done",
        "clear": "Clear completed",
        "done_title": "All done!",
        "done_sub": "Great job – you finished every task.",
        "done_btn": "Plan something new",
        "due_label": "due {date}",
        "due_today": "due today",
        "overdue": "overdue ({date})",
        "deleted": "Task deleted",
        "undo": "Undo",
        "bad_date": "That date does not exist. Example: 12102026.",
        "past_date": "The date is in the past.",
        "far_date": "Please choose a date up to {year}.",
    },
}

# Pixel patterns (column, row) used to draw the tick and the cross in code
TICK_PIXELS = [(0, 2), (1, 3), (2, 4), (3, 3), (4, 2), (5, 1), (6, 0)]
CROSS_PIXELS = [(i, i) for i in range(6)] + [(5 - i, i) for i in range(6)]

# Maps each input field to its placeholder text in TRANSLATIONS
FIELD_PLACEHOLDERS = {
    "task": "placeholder",
    "course": "course_placeholder",
    "due": "due_placeholder",
}


def normalize_date_digits(digits: str) -> str:
    """Apply limits while the user types (digits only, left to right).

    Day 01-31, month 01-12, year 20xx. A first digit that cannot start a
    two-digit number is padded with a zero (typing 5 gives 05). Digits that
    would make the number invalid are ignored.
    """
    day = month = year = ""
    for ch in digits:
        if len(day) < 2:
            if not day:
                day = ch if ch in "0123" else "0" + ch
            elif 1 <= int(day + ch) <= 31:
                day += ch
            continue
        if len(month) < 2:
            if not month:
                month = ch if ch in "01" else "0" + ch
            elif 1 <= int(month + ch) <= 12:
                month += ch
            continue
        if len(year) < 4:
            if not year:
                if ch == "2":
                    year = ch
            elif len(year) == 1:
                if ch == "0":
                    year += ch
            else:
                year += ch
    return day + month + year


def parse_due_date(text: str) -> tuple[str, str | None]:
    """Check a typed date and return (iso_date, error_key).

    iso_date is "YYYY-MM-DD" ("" if the field was empty). error_key is None when
    the date is fine, otherwise "bad_date", "past_date" or "far_date".
    Accepts 'TT.MM.JJJJ', 'TT.MM.JJ' and 'TT.MM.' (year left out = this year, or
    next year if the day has already passed).
    """
    text = text.strip()
    if not text:
        return "", None
    parts = [p for p in re.split(r"[./-]", text) if p != ""]
    if len(parts) not in (2, 3) or not all(p.isdigit() for p in parts):
        return "", "bad_date"
    day, month = int(parts[0]), int(parts[1])
    today = date.today()
    year_given = len(parts) == 3
    if year_given and len(parts[2]) not in (2, 4):  # a half-typed year like "2" or "202"
        return "", "bad_date"
    if year_given:
        year = int(parts[2])
        if year < 100:
            year += 2000
    else:
        year = today.year
    try:
        due = date(year, month, day)
        if not year_given and due < today:
            due = date(year + 1, month, day)  # e.g. 05.01. typed in October = next January
    except ValueError:
        return "", "bad_date"
    if due.year > today.year + MAX_YEARS_AHEAD:
        return "", "far_date"
    if due < today and not ALLOW_PAST_DATES:
        return "", "past_date"
    return due.isoformat(), None


class StudyPlanner:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.lang = "de"
        # each task: {"text": str, "done": bool, "course": str, "due": "YYYY-MM-DD" or ""}
        self.tasks: list[dict] = []
        self.icons: dict[str, tk.PhotoImage | None] = {}  # keep references alive
        self.fields: dict[str, dict] = {}  # input fields and their placeholders
        self._formatting = False  # guard so the date mask does not trigger itself

        # Celebration state
        self.celebration: tk.Frame | None = None
        self.cat_label: tk.Label | None = None
        self.gif_frames: list[tk.PhotoImage] = []
        self.gif_index = 0
        self.gif_job: str | None = None

        # Undo state (last deleted task)
        self.undo_bar: tk.Frame | None = None
        self.undo_job: str | None = None
        self.last_deleted: tuple[int, dict] | None = None

        self.font_normal = tkfont.Font(family="Courier", size=12)
        self.font_done = tkfont.Font(family="Courier", size=12, overstrike=True)

        self.load_data()
        self.load_icons()
        self.load_gif()
        self.build_ui()
        self.apply_language()
        self.render_tasks()

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------
    def load_data(self) -> None:
        try:
            data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            self.lang = data.get("lang", "de")
            # Older save files have no "course" / "due": fill in defaults
            self.tasks = [
                {
                    "text": str(t.get("text", "")),
                    "done": bool(t.get("done", False)),
                    "course": str(t.get("course", "")),
                    "due": str(t.get("due", "")),
                }
                for t in data.get("tasks", [])
            ]
        except (FileNotFoundError, json.JSONDecodeError):
            pass  # first launch or corrupted file: start fresh

    def save_data(self) -> None:
        payload = {"lang": self.lang, "tasks": self.tasks}
        DATA_FILE.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def on_close(self) -> None:
        self.save_data()
        self.root.destroy()

    # ------------------------------------------------------------------
    # Icons and GIF (optional: the app still runs if a file is missing)
    # ------------------------------------------------------------------
    def load_icons(self) -> None:
        for name, (filename, scale) in ICON_FILES.items():
            try:
                img = tk.PhotoImage(file=str(ASSETS_DIR / filename))
                if scale > 1:
                    img = img.zoom(scale)          # enlarge, keeps pixels sharp
                elif scale < -1:
                    img = img.subsample(-scale)    # shrink
                self.icons[name] = img
            except tk.TclError:
                self.icons[name] = None  # missing file: fall back to text

    def load_gif(self) -> None:
        """Load every frame of assets/celebrate.gif (if the file exists)."""
        if not CELEBRATE_GIF.exists():
            return
        index = 0
        while True:
            try:
                frame = tk.PhotoImage(file=str(CELEBRATE_GIF), format=f"gif -index {index}")
            except tk.TclError:
                break  # no more frames
            self.gif_frames.append(frame)
            index += 1

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------
    def build_ui(self) -> None:
        self.root.title("StudyPlanner")
        self.root.geometry("700x560")
        self.root.minsize(560, 480)
        self.root.configure(bg=SAGE)

        if self.icons.get("paw"):
            try:
                self.root.iconphoto(True, self.icons["paw"])  # window icon
            except tk.TclError:
                pass

        # Language switch (top-left): both options visible, active one highlighted
        self.lang_frame = tk.Frame(self.root, bg=CREAM)
        self.lang_frame.place(x=20, y=20)
        self.lang_buttons: dict[str, tk.Label] = {}
        for code in ("de", "en"):
            btn = tk.Label(
                self.lang_frame, text=code.upper(), font=("Courier", 12, "bold"),
                width=4, pady=4, cursor="hand2",
            )
            btn.bind("<Button-1>", lambda _e, c=code: self.set_language(c))
            btn.pack(side="left")
            self.lang_buttons[code] = btn

        # Main card
        self.card = tk.Frame(self.root, bg=CREAM)
        self.card.place(relx=0.5, rely=0.56, anchor="center", relwidth=0.7, relheight=0.82)

        # Header: cat - title - cat
        header_row = tk.Frame(self.card, bg=CREAM)
        header_row.pack(pady=(18, 10))
        tk.Label(
            header_row, image=self.icons.get("left_cat") or "", bg=CREAM
        ).pack(side="left", padx=(0, 10))
        self.header = tk.Label(
            header_row, font=("Courier", 18, "bold"), bg=CREAM, fg=BARK
        )
        self.header.pack(side="left")
        tk.Label(
            header_row, image=self.icons.get("right_cat") or "", bg=CREAM
        ).pack(side="left", padx=(10, 0))

        # Input row 1: task text + Add button
        input_row = tk.Frame(self.card, bg=CREAM)
        input_row.pack(fill="x", padx=18)

        self.entry = self.make_entry(input_row, "task", font_size=12)
        self.entry_var = self.fields["task"]["var"]
        self.entry.pack(side="left", fill="x", expand=True, ipady=6)

        self.add_btn = self.make_button(
            input_row, command=self.add_task, bg=ACCENT, fg="white", hover=ACCENT_HOVER
        )
        self.add_btn.configure(font=("Courier", 11, "bold"), padx=14, pady=8)
        if ADD_BUTTON_USES_ICON and self.icons.get("add"):
            self.add_btn.configure(image=self.icons["add"], compound="left")
        self.add_btn.pack(side="left", padx=(8, 0), fill="y")

        # Input row 2: optional course tag + optional due date
        meta_row = tk.Frame(self.card, bg=CREAM)
        meta_row.pack(fill="x", padx=18, pady=(8, 0))
        self.course_entry = self.make_entry(meta_row, "course", font_size=11, width=16)
        self.course_entry.pack(side="left", fill="x", expand=True, ipady=4)
        self.due_entry = self.make_entry(meta_row, "due", font_size=11, width=20)
        self.due_entry.pack(side="left", padx=(8, 0), ipady=4)
        # Type only digits: dots are inserted automatically (1210 -> 12.10, 12102026 -> 12.10.2026)
        self.fields["due"]["var"].trace_add("write", self.format_due_input)
        self.fields["due"]["var"].trace_add("write", lambda *_: self.clear_error())

        # Error message line (empty most of the time)
        self.error_label = tk.Label(
            self.card, font=("Courier", 10), bg=CREAM, fg=RED_TEXT, anchor="w"
        )
        self.error_label.pack(fill="x", padx=18, pady=(2, 0))

        # Footer (packed before the list so it keeps its space)
        footer = tk.Frame(self.card, bg=CREAM)
        footer.pack(side="bottom", fill="x", padx=18, pady=(6, 14))

        if self.icons.get("paw"):
            tk.Label(footer, image=self.icons["paw"], bg=CREAM).pack(side="left")
        self.progress_label = tk.Label(
            footer, font=("Courier", 10), bg=CREAM, fg=TEXT_MUTED
        )
        self.progress_label.pack(side="left", padx=6)

        self.clear_btn = self.make_button(
            footer, command=self.clear_completed, bg=CREAM, fg=TEXT_MUTED, hover=SAGE
        )
        self.clear_btn.configure(font=("Courier", 10), padx=6, pady=2)
        self.clear_btn.pack(side="right")

        # Scrollable task list (the celebration overlay is placed on top of this)
        self.list_wrap = tk.Frame(self.card, bg=CREAM)
        self.list_wrap.pack(fill="both", expand=True, padx=18, pady=(8, 0))

        self.canvas = tk.Canvas(self.list_wrap, bg=CREAM, highlightthickness=0)
        scrollbar = tk.Scrollbar(self.list_wrap, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        self.list_frame = tk.Frame(self.canvas, bg=CREAM)
        self.list_window = self.canvas.create_window(
            (0, 0), window=self.list_frame, anchor="nw"
        )
        self.list_frame.bind(
            "<Configure>",
            lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self.canvas.bind(
            "<Configure>",
            lambda e: self.canvas.itemconfig(self.list_window, width=e.width),
        )
        self.canvas.bind_all("<MouseWheel>", self.on_mousewheel)

    def make_entry(self, parent, key: str, font_size: int, width: int | None = None) -> tk.Entry:
        """Entry with a grey hint label on top (the entry itself only holds typed text)."""
        var = tk.StringVar()
        entry = tk.Entry(
            parent,
            textvariable=var,
            font=("Courier", font_size),
            bg="white",
            fg=BARK,
            relief="flat",
            highlightthickness=1,
            highlightbackground=SAGE,
            highlightcolor=ACCENT,
            insertbackground=BARK,
        )
        if width:
            entry.configure(width=width)
        entry.bind("<Return>", lambda _e: self.add_task())
        hint = tk.Label(
            entry, font=("Courier", font_size), bg="white", fg=TEXT_MUTED, cursor="xterm"
        )
        hint.bind("<Button-1>", lambda _e: entry.focus_set())
        var.trace_add("write", lambda *_: self.update_placeholders())
        self.fields[key] = {"entry": entry, "var": var, "hint": hint}
        return entry

    @staticmethod
    def make_button(parent, command, bg, fg, hover) -> tk.Label:
        """Label-based button: respects colours on macOS (tk.Button does not)."""
        btn = tk.Label(parent, bg=bg, fg=fg, cursor="hand2")
        btn.bind("<Button-1>", lambda _e: command())
        btn.bind("<Enter>", lambda _e: btn.configure(bg=hover))
        btn.bind("<Leave>", lambda _e: btn.configure(bg=bg))
        return btn

    def on_mousewheel(self, event: tk.Event) -> None:
        if event.delta:
            self.canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")

    # ------------------------------------------------------------------
    # Placeholders and error message
    # ------------------------------------------------------------------
    def update_placeholders(self) -> None:
        """Show each grey hint only while its entry is empty."""
        for field in self.fields.values():
            if field["var"].get():
                field["hint"].place_forget()
            else:
                field["hint"].place(x=5, rely=0.5, anchor="w")

    def format_due_input(self, *_args) -> None:
        """Date mask: the user types digits, the dots are added automatically."""
        if self._formatting:
            return
        var = self.fields["due"]["var"]
        raw = var.get()
        # Someone who types single-digit parts with separators ("1.2.2026") keeps their text
        if any(len(part) == 1 for part in re.split(r"[./-]", raw)[:-1]):
            return
        digits = normalize_date_digits(re.sub(r"\D", "", raw))
        formatted = digits[:2]
        if len(digits) > 2:
            formatted += "." + digits[2:4]
        if len(digits) > 4:
            formatted += "." + digits[4:8]
        if formatted != raw:
            self._formatting = True
            var.set(formatted)
            self.due_entry.icursor("end")
            self._formatting = False

    def show_error(self, message: str) -> None:
        self.error_label.config(text=message)
        self.due_entry.configure(highlightbackground=RED_TEXT, highlightcolor=RED_TEXT)

    def clear_error(self) -> None:
        self.error_label.config(text="")
        self.due_entry.configure(highlightbackground=SAGE, highlightcolor=ACCENT)

    # ------------------------------------------------------------------
    # Task logic
    # ------------------------------------------------------------------
    def add_task(self) -> None:
        text = " ".join(self.fields["task"]["var"].get().split())[:MAX_TASK_LENGTH]
        if not text:
            return
        course = " ".join(self.fields["course"]["var"].get().split())[:MAX_COURSE_LENGTH]
        due, error = parse_due_date(self.fields["due"]["var"].get())
        if error:  # invalid date: tell the user instead of silently ignoring it
            message = TRANSLATIONS[self.lang][error].format(
                year=date.today().year + MAX_YEARS_AHEAD
            )
            self.show_error(message)
            self.due_entry.focus_set()
            return

        self.hide_celebration()  # a new task means we're not "all done" any more
        self.clear_error()
        self.tasks.append({"text": text, "done": False, "course": course, "due": due})
        for field in self.fields.values():
            field["var"].set("")
        self.entry.focus_set()  # stay in the field so several tasks can be added quickly
        self.save_data()
        self.render_tasks()

    def toggle_task(self, index: int) -> None:
        self.tasks[index]["done"] = not self.tasks[index]["done"]
        self.save_data()
        self.render_tasks()
        if self.tasks and all(t["done"] for t in self.tasks):
            self.show_celebration()

    def delete_task(self, index: int) -> None:
        self.last_deleted = (index, self.tasks[index])
        del self.tasks[index]
        self.save_data()
        self.render_tasks()
        self.show_undo()

    def undo_delete(self) -> None:
        if self.last_deleted is None:
            return
        index, task = self.last_deleted
        self.hide_celebration()
        self.tasks.insert(min(index, len(self.tasks)), task)
        self.save_data()
        self.hide_undo()
        self.render_tasks()

    def clear_completed(self) -> None:
        self.hide_celebration()
        self.hide_undo()
        self.tasks = [t for t in self.tasks if not t["done"]]
        self.save_data()
        self.render_tasks()

    def display_order(self) -> list[int]:
        """Open tasks first, sorted by due date (no date = last); done tasks at the bottom."""
        return sorted(
            range(len(self.tasks)),
            key=lambda i: (
                self.tasks[i]["done"],
                self.tasks[i]["due"] or "9999-12-31",
                i,
            ),
        )

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------
    def render_tasks(self) -> None:
        for child in self.list_frame.winfo_children():
            child.destroy()

        t = TRANSLATIONS[self.lang]

        if not self.tasks:
            tk.Label(
                self.list_frame,
                text=t["empty"],
                font=("Courier", 11),
                bg=CREAM,
                fg=TEXT_MUTED,
                justify="center",
                image=self.icons.get("book") or "",
                compound="top",
                pady=6,
            ).pack(pady=24)
        else:
            for i in self.display_order():
                self.build_task_row(i, self.tasks[i])

        done = sum(1 for task in self.tasks if task["done"])
        self.progress_label.config(text=t["progress"].format(done=done, total=len(self.tasks)))

    def format_due(self, iso: str, done: bool) -> tuple[str, str, str]:
        """Return (text, colour, weight) for the due-date label of a task."""
        t = TRANSLATIONS[self.lang]
        due = date.fromisoformat(iso)
        today = date.today()
        short = due.strftime("%d.%m.") if due.year == today.year else due.strftime("%d.%m.%Y")
        if done:
            return t["due_label"].format(date=short), TEXT_MUTED, "normal"
        if due < today:
            return t["overdue"].format(date=short), RED_TEXT, "bold"
        if due == today:
            return t["due_today"], AMBER_TEXT, "bold"
        return t["due_label"].format(date=short), TEXT_MUTED, "normal"

    def draw_pixels(self, canvas: tk.Canvas, pixels, origin, cell: int, size: int, colour: str, tag: str) -> None:
        for col, row in pixels:
            x = origin[0] + col * cell
            y = origin[1] + row * cell
            canvas.create_rectangle(x, y, x + size, y + size, fill=colour, outline=colour, tags=tag)

    def make_checkbox(self, parent, done: bool, command) -> tk.Canvas:
        """Green box with a white pixel tick when done, empty box otherwise."""
        box = tk.Canvas(parent, width=32, height=32, bg=CREAM, highlightthickness=0, cursor="hand2")
        box.create_rectangle(
            5, 5, 27, 27, width=2, outline=ACCENT if done else BARK,
            fill=ACCENT if done else CREAM,
        )
        if done:
            self.draw_pixels(box, TICK_PIXELS, (9, 12), cell=2, size=3, colour="white", tag="tick")
        box.bind("<Button-1>", lambda _e: command())
        return box

    def make_delete_button(self, parent, command) -> tk.Canvas:
        """32x32 click target with a pixel cross that turns red on hover."""
        btn = tk.Canvas(parent, width=32, height=32, bg=CREAM, highlightthickness=0, cursor="hand2")
        self.draw_pixels(btn, CROSS_PIXELS, (9, 9), cell=3, size=3, colour=TEXT_MUTED, tag="x")
        btn.bind("<Enter>", lambda _e: btn.itemconfig("x", fill=RED_TEXT, outline=RED_TEXT))
        btn.bind("<Leave>", lambda _e: btn.itemconfig("x", fill=TEXT_MUTED, outline=TEXT_MUTED))
        btn.bind("<Button-1>", lambda _e: command())
        return btn

    def build_task_row(self, index: int, task: dict) -> None:
        row = tk.Frame(self.list_frame, bg=CREAM)
        row.pack(fill="x", pady=3)

        toggle = self.make_checkbox(row, task["done"], lambda i=index: self.toggle_task(i))
        toggle.pack(side="left", anchor="n")

        # Delete button is packed before the text, so it always stays visible on the right
        delete = self.make_delete_button(row, lambda i=index: self.delete_task(i))
        delete.pack(side="right", anchor="n")

        body = tk.Frame(row, bg=CREAM)
        body.pack(side="left", fill="x", expand=True, padx=(4, 0))

        label = tk.Label(
            body,
            text=task["text"],
            font=self.font_done if task["done"] else self.font_normal,
            fg=TEXT_MUTED if task["done"] else BARK,
            bg=CREAM,
            anchor="w",
            justify="left",
            wraplength=300,  # long texts wrap instead of stretching the row
            cursor="hand2",
        )
        label.pack(fill="x", pady=(4, 0))
        label.bind("<Button-1>", lambda _e, i=index: self.toggle_task(i))

        # Second line: course chip and due date (only if the task has them)
        if task["course"] or task["due"]:
            meta = tk.Frame(body, bg=CREAM)
            meta.pack(fill="x", pady=(2, 4), anchor="w")
            if task["course"]:
                tk.Label(
                    meta, text=task["course"], font=("Courier", 9, "bold"),
                    bg=SAGE, fg=BARK, padx=6, pady=1,
                ).pack(side="left")
            if task["due"]:
                text, colour, weight = self.format_due(task["due"], task["done"])
                tk.Label(
                    meta, text=text, font=("Courier", 10, weight), bg=CREAM, fg=colour,
                ).pack(side="left", padx=(8 if task["course"] else 0, 0))

        # Thin separator line under every task
        tk.Frame(self.list_frame, height=1, bg=LINE).pack(fill="x")

    # ------------------------------------------------------------------
    # Undo bar (shown for a few seconds after deleting a task)
    # ------------------------------------------------------------------
    def show_undo(self) -> None:
        self.hide_undo(keep_task=True)
        t = TRANSLATIONS[self.lang]
        bar = tk.Frame(self.card, bg=BARK)
        tk.Label(
            bar, text=t["deleted"], font=("Courier", 10), bg=BARK, fg=CREAM, padx=10, pady=6
        ).pack(side="left")
        undo = tk.Label(
            bar, text=t["undo"], font=("Courier", 10, "bold underline"),
            bg=BARK, fg="white", padx=10, pady=6, cursor="hand2",
        )
        undo.bind("<Button-1>", lambda _e: self.undo_delete())
        undo.pack(side="left")
        bar.place(relx=0.5, rely=1.0, y=-52, anchor="s")
        bar.lift()
        self.undo_bar = bar
        self.undo_job = self.root.after(UNDO_MS, self.hide_undo)

    def hide_undo(self, keep_task: bool = False) -> None:
        if self.undo_job is not None:
            self.root.after_cancel(self.undo_job)
            self.undo_job = None
        if self.undo_bar is not None:
            self.undo_bar.destroy()
            self.undo_bar = None
        if not keep_task:
            self.last_deleted = None

    # ------------------------------------------------------------------
    # Celebration (shown when the last open task is ticked off)
    # ------------------------------------------------------------------
    def show_celebration(self) -> None:
        if self.celebration is not None:
            return
        t = TRANSLATIONS[self.lang]

        overlay = tk.Frame(self.list_wrap, bg=CREAM)
        overlay.place(x=0, y=0, relwidth=1, relheight=1)
        inner = tk.Frame(overlay, bg=CREAM)
        inner.place(relx=0.5, rely=0.5, anchor="center")

        self.cat_label = tk.Label(inner, bg=CREAM)
        if self.gif_frames:
            self.gif_index = 0
            self.cat_label.configure(image=self.gif_frames[0])
        else:
            picture = self.icons.get("celebrate") or self.icons.get("right_cat")
            if picture:
                self.cat_label.configure(image=picture)
        self.cat_label.pack()

        tk.Label(
            inner, text=t["done_title"], font=("Courier", 16, "bold"), bg=CREAM, fg=BARK
        ).pack(pady=(10, 2))
        tk.Label(
            inner,
            text=t["done_sub"],
            font=("Courier", 10),
            bg=CREAM,
            fg=TEXT_MUTED,
            wraplength=260,
            justify="center",
        ).pack()

        ok_btn = self.make_button(
            inner, command=self.on_celebration_continue, bg=ACCENT, fg="white", hover=ACCENT_HOVER
        )
        ok_btn.configure(text=t["done_btn"], font=("Courier", 11, "bold"), padx=16, pady=6)
        ok_btn.pack(pady=(14, 0))

        self.celebration = overlay
        if len(self.gif_frames) > 1:
            self.gif_job = self.root.after(GIF_DELAY_MS, self.animate_gif)

    def on_celebration_continue(self) -> None:
        """Close the celebration and put the cursor where the next task is typed."""
        self.hide_celebration()
        self.entry.focus_set()

    def animate_gif(self) -> None:
        if self.celebration is None or self.cat_label is None:
            return
        self.gif_index = (self.gif_index + 1) % len(self.gif_frames)
        self.cat_label.configure(image=self.gif_frames[self.gif_index])
        self.gif_job = self.root.after(GIF_DELAY_MS, self.animate_gif)

    def hide_celebration(self) -> None:
        if self.gif_job is not None:
            self.root.after_cancel(self.gif_job)
            self.gif_job = None
        if self.celebration is not None:
            self.celebration.destroy()
            self.celebration = None
            self.cat_label = None

    # ------------------------------------------------------------------
    # Language
    # ------------------------------------------------------------------
    def set_language(self, code: str) -> None:
        if code == self.lang:
            return
        self.lang = code
        self.apply_language()
        self.render_tasks()
        self.hide_undo()
        self.clear_error()
        if self.celebration is not None:  # rebuild so its texts switch language too
            self.hide_celebration()
            self.show_celebration()
        self.save_data()

    def apply_language(self) -> None:
        t = TRANSLATIONS[self.lang]
        self.header.config(text=t["header"])
        self.add_btn.config(text=t["add"])
        self.clear_btn.config(text=t["clear"])
        for key, field in self.fields.items():
            field["hint"].config(text=t[FIELD_PLACEHOLDERS[key]])
        self.update_placeholders()
        # Highlight the active language
        for code, btn in self.lang_buttons.items():
            if code == self.lang:
                btn.configure(bg=ACCENT, fg="white")
            else:
                btn.configure(bg=CREAM, fg=BARK)


if __name__ == "__main__":
    root = tk.Tk()
    StudyPlanner(root)
    root.mainloop()