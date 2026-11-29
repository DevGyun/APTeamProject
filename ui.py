"""화면 색상과 공통 위젯 (둥근 버튼, 칩, 소리 막대, 진행 막대, 그룹 목록)."""

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

FONT = "Malgun Gothic"

BG = "#14161b"          # 창 배경
SURFACE = "#1d2027"     # 카드 배경
SURFACE2 = "#272b34"    # 카드 안 강조 배경
BORDER = "#353a45"
TEXT = "#eceef2"
MUTED = "#9198a4"
ACCENT = "#f5a524"
ACCENT_HOVER = "#ffbb4d"
ON_ACCENT = "#1b1405"
GOOD = "#3ecf8e"
GOOD_BG = "#163a2b"
BAD = "#ff6b6b"
BAD_BG = "#3f1f22"


def font(size=11, bold=False):
    return (FONT, size, "bold" if bold else "normal")


def label(parent, text="", size=11, color=TEXT, bold=False, bg=None, **kw):
    return tk.Label(parent, text=text, font=font(size, bold), fg=color,
                    bg=bg or parent["bg"], **kw)


def frame(parent, bg=None, **kw):
    return tk.Frame(parent, bg=bg or parent["bg"], **kw)


def round_rect(canvas, x1, y1, x2, y2, r, **kw):
    """캔버스에 모서리가 둥근 사각형을 그린다."""
    r = min(r, (x2 - x1) / 2, (y2 - y1) / 2)
    points = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
              x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return canvas.create_polygon(points, smooth=True, **kw)


class RoundButton(tk.Canvas):
    KINDS = {
        "primary": (ACCENT, ACCENT_HOVER, ON_ACCENT),
        "secondary": (SURFACE2, BORDER, TEXT),
        "ghost": (SURFACE, SURFACE2, MUTED),
        "danger": (SURFACE2, BAD_BG, BAD),
    }

    def __init__(self, parent, text, command, kind="secondary", size=11, bold=False,
                 padx=16, pady=8, radius=10):
        self.btn_font = tkfont.Font(family=FONT, size=size, weight="bold" if bold else "normal")
        self.w = self.btn_font.measure(text) + padx * 2
        self.h = self.btn_font.metrics("linespace") + pady * 2
        super().__init__(parent, width=self.w, height=self.h, bg=parent["bg"],
                         highlightthickness=0, cursor="hand2")
        self.command = command
        self.enabled = True
        self.fill, self.hover, self.fg = self.KINDS[kind]
        self.shape = round_rect(self, 1, 1, self.w - 1, self.h - 1, radius, fill=self.fill, outline="")
        self.text_id = self.create_text(self.w / 2, self.h / 2, text=text, font=self.btn_font, fill=self.fg)
        self.bind("<Enter>", lambda e: self.enabled and self.itemconfig(self.shape, fill=self.hover))
        self.bind("<Leave>", lambda e: self.enabled and self.itemconfig(self.shape, fill=self.fill))
        self.bind("<ButtonRelease-1>", self._click)

    def _click(self, event):
        if self.enabled and 0 <= event.x <= self.w and 0 <= event.y <= self.h:
            self.command()

    def set_enabled(self, enabled):
        self.enabled = enabled
        self.itemconfig(self.shape, fill=self.fill if enabled else SURFACE2)
        self.itemconfig(self.text_id, fill=self.fg if enabled else BORDER)
        self.config(cursor="hand2" if enabled else "arrow")


class Chip(tk.Canvas):
    """코드 이름 등을 담는 작은 둥근 꼬리표. on_toggle이 있으면 눌러서 선택/해제한다."""

    def __init__(self, parent, text, size=11, selected=False, on_toggle=None, min_width=0):
        self.chip_font = tkfont.Font(family=FONT, size=size, weight="bold")
        self.w = max(min_width, self.chip_font.measure(text) + 24)
        self.h = self.chip_font.metrics("linespace") + 10
        super().__init__(parent, width=self.w, height=self.h, bg=parent["bg"], highlightthickness=0)
        self.selected = selected
        self.on_toggle = on_toggle
        self.shape = round_rect(self, 1, 1, self.w - 1, self.h - 1, self.h / 2, outline="")
        self.text_id = self.create_text(self.w / 2, self.h / 2, text=text, font=self.chip_font)
        self._paint()
        if on_toggle:
            self.config(cursor="hand2")
            self.bind("<ButtonRelease-1>", self._toggle)

    def _paint(self):
        if self.selected:
            self.itemconfig(self.shape, fill=ACCENT)
            self.itemconfig(self.text_id, fill=ON_ACCENT)
        else:
            self.itemconfig(self.shape, fill=SURFACE2)
            self.itemconfig(self.text_id, fill=TEXT)

    def _toggle(self, event):
        self.selected = not self.selected
        self._paint()
        self.on_toggle()


class LevelMeter(tk.Canvas):
    """마이크 소리 크기 막대. 주황 세로선은 '친 것으로 인정하는' 최소 크기."""

    def __init__(self, parent, width=220):
        super().__init__(parent, width=width, height=10, bg=parent["bg"], highlightthickness=0)
        self.meter_width = width

    @staticmethod
    def _pos(value):
        return min(1.0, (value / 0.3) ** 0.5)

    def update_level(self, level, threshold):
        self.delete("all")
        round_rect(self, 0, 0, self.meter_width, 10, 5, fill=SURFACE2, outline="")
        fill = self.meter_width * self._pos(level)
        if fill > 6:
            round_rect(self, 0, 0, fill, 10, 5, fill=GOOD, outline="")
        x = self.meter_width * self._pos(threshold)
        self.create_line(x, 0, x, 10, fill=ACCENT, width=2)


class ProgressBar(tk.Canvas):
    def __init__(self, parent, height=6):
        super().__init__(parent, height=height, bg=parent["bg"], highlightthickness=0)
        self.bar_h = height
        self.fraction = 0.0
        self.bind("<Configure>", lambda e: self._draw())

    def set(self, fraction):
        self.fraction = fraction
        self._draw()

    def _draw(self):
        self.delete("all")
        w = self.winfo_width()
        round_rect(self, 0, 0, w, self.bar_h, self.bar_h / 2, fill=SURFACE2, outline="")
        if self.fraction > 0:
            round_rect(self, 0, 0, max(self.bar_h, w * self.fraction), self.bar_h,
                       self.bar_h / 2, fill=ACCENT, outline="")


class Slider(tk.Canvas):
    """정수 값을 고르는 둥근 슬라이더 (끌거나 눌러서 조절)."""

    def __init__(self, parent, variable, from_, to, command=None, length=140):
        super().__init__(parent, width=length, height=20, bg=parent["bg"],
                         highlightthickness=0, cursor="hand2")
        self.variable = variable
        self.from_, self.to = from_, to
        self.command = command
        self.length = length
        self.bind("<Button-1>", self._move)
        self.bind("<B1-Motion>", self._move)
        self._draw()

    def _x(self, value):
        return 9 + (self.length - 18) * (value - self.from_) / (self.to - self.from_)

    def _move(self, event):
        ratio = (event.x - 9) / (self.length - 18)
        value = round(self.from_ + max(0.0, min(1.0, ratio)) * (self.to - self.from_))
        if value != self.variable.get():
            self.variable.set(value)
            self._draw()
            if self.command:
                self.command()

    def _draw(self):
        self.delete("all")
        x = self._x(self.variable.get())
        round_rect(self, 4, 8, self.length - 4, 12, 2, fill=SURFACE2, outline="")
        round_rect(self, 4, 8, x, 12, 2, fill=ACCENT, outline="")
        self.create_oval(x - 8, 2, x + 8, 18, fill=TEXT, outline="")


def text_entry(parent, size=13):
    """여백과 포커스 테두리가 있는 입력창. (바깥 틀, 입력창)을 돌려준다."""
    box = tk.Frame(parent, bg=SURFACE2, highlightthickness=1, highlightbackground=BORDER)
    entry = tk.Entry(box, font=font(size), bg=SURFACE2, fg=TEXT, insertbackground=TEXT,
                     relief="flat", bd=0)
    entry.pack(fill="x", padx=12, pady=8)
    entry.bind("<FocusIn>", lambda e: box.config(highlightbackground=ACCENT))
    entry.bind("<FocusOut>", lambda e: box.config(highlightbackground=BORDER))
    return box, entry


class GroupList(tk.Frame):
    """스크롤되는 코드 그룹 목록. 고른 줄은 왼쪽에 주황 막대가 생긴다."""

    def __init__(self, parent, on_select, width=270, height=360):
        super().__init__(parent, bg=SURFACE)
        self.on_select = on_select
        self.canvas = tk.Canvas(self, bg=SURFACE, highlightthickness=0, width=width, height=height)
        self.inner = tk.Frame(self.canvas, bg=SURFACE)
        self.canvas.create_window((0, 0), window=self.inner, anchor="nw", width=width)
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Enter>", lambda e: self.canvas.bind_all("<MouseWheel>", self._wheel))
        self.canvas.bind("<Leave>", lambda e: self.canvas.unbind_all("<MouseWheel>"))
        self.rows = []
        self.selected = None

    def _wheel(self, event):
        if self.inner.winfo_height() > self.canvas.winfo_height():
            self.canvas.yview_scroll(int(-event.delta / 120), "units")

    def set_items(self, items):
        """items: [(제목, 설명), ...]"""
        for row in self.rows:
            row["frame"].destroy()
        self.rows = []
        for i, (title, subtitle) in enumerate(items):
            row = tk.Frame(self.inner, bg=SURFACE, cursor="hand2")
            row.pack(fill="x", pady=1)
            bar = tk.Frame(row, bg=SURFACE, width=4)
            bar.pack(side="left", fill="y")
            text = frame(row, padx=14, pady=9)
            text.pack(side="left", fill="x", expand=True)
            title_label = label(text, title, size=12, bold=True)
            title_label.pack(anchor="w")
            sub_label = label(text, subtitle, size=9, color=MUTED)
            sub_label.pack(anchor="w")
            parts = [row, text, title_label, sub_label]
            for widget in parts:
                widget.bind("<Button-1>", lambda e, idx=i: self.select(idx))
            self.rows.append({"frame": row, "bar": bar, "parts": parts})

    def select(self, index):
        self.selected = index
        for i, row in enumerate(self.rows):
            on = i == index
            for widget in row["parts"]:
                widget.config(bg=SURFACE2 if on else SURFACE)
            row["bar"].config(bg=ACCENT if on else SURFACE)
        self.on_select(index)


def setup_styles(root):
    root.configure(bg=BG)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    style.configure("Treeview", background=SURFACE, fieldbackground=SURFACE, foreground=TEXT,
                    rowheight=30, borderwidth=0, font=font(10))
    style.configure("Treeview.Heading", background=SURFACE2, foreground=MUTED,
                    relief="flat", borderwidth=0, font=font(10, True))
    style.map("Treeview", background=[("selected", BORDER)], foreground=[("selected", TEXT)])
    style.map("Treeview.Heading", background=[("active", BORDER)])
    style.configure("Vertical.TScrollbar", gripcount=0, background=SURFACE2, troughcolor=SURFACE,
                    bordercolor=SURFACE, lightcolor=SURFACE2, darkcolor=SURFACE2,
                    arrowcolor=MUTED, relief="flat")
    style.map("Vertical.TScrollbar", background=[("active", BORDER)])
