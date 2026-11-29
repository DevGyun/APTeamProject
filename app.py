"""ChordCheck - 소리로 확인하는 기타 코드 연습 프로그램 (실행 파일)."""

import queue
import random
import time
import tkinter as tk
from tkinter import messagebox, ttk

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

import records
from chord_data import (chord_tone_names, load_chords, load_groups,
                        make_template, save_groups)
from recognizer import chroma_from_audio, recognize
from ui import (ACCENT, BAD, BAD_BG, BG, BORDER, FONT, GOOD, GOOD_BG, MUTED,
                SURFACE, SURFACE2, TEXT, Chip, GroupList, LevelMeter,
                ProgressBar, RoundButton, Slider, font, frame, label,
                setup_styles, text_entry)

ROUND_SIZE = 20          # 한 판에 나오는 코드 수
POLL_MS = 20             # 마이크 결과를 확인하는 간격

matplotlib.rcParams["font.family"] = FONT
matplotlib.rcParams["axes.unicode_minus"] = False


def make_sequence(chords, count):
    """그룹의 코드가 골고루 나오도록 섞는다. 같은 코드가 연속으로 나오지 않게 한다."""
    sequence = []
    while len(sequence) < count:
        batch = list(chords)
        random.shuffle(batch)
        if sequence and len(batch) > 1 and batch[0] == sequence[-1]:
            batch[0], batch[-1] = batch[-1], batch[0]
        sequence.extend(batch)
    return sequence[:count]


def format_time(seconds):
    minutes = int(seconds // 60)
    if minutes:
        return f"{minutes}분 {seconds - minutes * 60:.1f}초"
    return f"{seconds:.1f}초"


def draw_chord_diagram(canvas, frets):
    """운지표: 세로선 6개가 줄(왼쪽이 6번 줄), 가로선이 프렛."""
    canvas.delete("all")
    width, height = int(canvas["width"]), int(canvas["height"])
    left, right, top, bottom = 52, width - 32, 58, height - 16
    string_gap = (right - left) / 5
    fret_gap = (bottom - top) / 5

    pressed = [f for f in frets if f > 0]
    base = 1
    if pressed and max(pressed) > 4:
        base = min(pressed)
        canvas.create_text(left - 28, top + fret_gap / 2, text=f"{base}fr", font=font(11, True), fill=MUTED)

    for j in range(6):
        y = top + j * fret_gap
        if j == 0 and base == 1:
            canvas.create_line(left - 2, y, right + 2, y, fill=TEXT, width=7)
        else:
            canvas.create_line(left, y, right, y, fill=BORDER, width=2)
    for i in range(6):
        x = left + i * string_gap
        canvas.create_line(x, top, x, bottom, fill="#c3c7cf", width=3 - i * 0.4)

    for i, fret in enumerate(frets):
        x = left + i * string_gap
        if fret < 0:
            canvas.create_text(x, top - 22, text="×", font=font(15, True), fill=MUTED)
        elif fret == 0:
            canvas.create_oval(x - 8, top - 30, x + 8, top - 14, outline=MUTED, width=2)
        else:
            y = top + (fret - base + 0.5) * fret_gap
            canvas.create_oval(x - 13, y - 13, x + 13, y + 13, fill=ACCENT, outline="")


def card(parent, padx=24, pady=20, **kw):
    return tk.Frame(parent, bg=SURFACE, padx=padx, pady=pady, **kw)


def dark_window(root, title, geometry):
    win = tk.Toplevel(root, bg=BG)
    win.title(title)
    win.geometry(geometry)
    return win


class GroupEditor:
    """사용자 그룹 만들기 / 수정 창. 코드 칩을 눌러 고른다."""

    def __init__(self, app, group=None):
        self.app = app
        self.group = group
        self.win = dark_window(app.root, "그룹 수정" if group else "새 그룹 만들기", "620x520")
        self.win.resizable(False, False)
        self.win.grab_set()

        body = frame(self.win, padx=24, pady=20)
        body.pack(fill="both", expand=True)
        label(body, "그룹 수정" if group else "새 그룹 만들기", size=18, bold=True).pack(anchor="w")

        label(body, "그룹 이름", size=10, color=MUTED).pack(anchor="w", pady=(16, 4))
        entry_box, self.name_entry = text_entry(body)
        entry_box.pack(fill="x")
        if group:
            self.name_entry.insert(0, group["name"])

        self.count_label = label(body, size=10, color=MUTED)
        self.count_label.pack(anchor="w", pady=(16, 6))
        grid = frame(body)
        grid.pack(anchor="w")
        selected = group["chords"] if group else []
        self.chips = {}
        for i, name in enumerate(app.chords):
            chip = Chip(grid, name, size=11, selected=name in selected,
                        on_toggle=self.update_count, min_width=78)
            chip.grid(row=i // 6, column=i % 6, padx=4, pady=4)
            self.chips[name] = chip
        self.update_count()

        buttons = frame(body)
        buttons.pack(side="bottom", anchor="e")
        RoundButton(buttons, "취소", self.win.destroy).pack(side="right")
        RoundButton(buttons, "저장", self.save, kind="primary", bold=True).pack(side="right", padx=8)

    def selected_chords(self):
        return [name for name, chip in self.chips.items() if chip.selected]

    def update_count(self):
        self.count_label.config(text=f"코드 선택  ·  {len(self.selected_chords())}개 선택됨")

    def save(self):
        name = self.name_entry.get().strip()
        chords = self.selected_chords()
        if not name:
            messagebox.showwarning("저장 실패", "그룹 이름을 입력하세요.", parent=self.win)
            return
        for g in self.app.groups:
            if g["name"] == name and g is not self.group:
                messagebox.showwarning("저장 실패", "같은 이름의 그룹이 이미 있습니다.", parent=self.win)
                return
        if not chords:
            messagebox.showwarning("저장 실패", "코드를 하나 이상 선택하세요.", parent=self.win)
            return

        if self.group:
            self.group["name"] = name
            self.group["chords"] = chords
        else:
            self.app.groups.append({"name": name, "chords": chords, "preset": False})
        save_groups(self.app.groups)
        self.win.destroy()
        self.app.show_settings(select_name=name)


class ChordCheckApp:
    def __init__(self, root):
        self.root = root
        root.title("ChordCheck - 소리로 확인하는 기타 코드 연습")
        root.geometry("1000x680")
        root.minsize(920, 640)
        setup_styles(root)

        self.chords = load_chords()
        self.templates = {name: make_template(frets) for name, frets in self.chords.items()}
        self.groups = load_groups()

        self.mic = None
        self.mic_name = ""
        self.mic_error = ""
        self.sensitivity = tk.IntVar(value=4)
        try:
            from audio_input import MicListener
            import sounddevice as sd
            self.mic = MicListener()
            self.mic.start()
            self.mic_name = sd.query_devices(kind="input")["name"]
        except Exception as e:  # 마이크가 없거나 사용할 수 없을 때
            self.mic = None
            self.mic_error = str(e)
        self.apply_sensitivity()

        self.body = None
        self.meter = None
        self.practicing = False
        self.waiting = False
        self.show_settings()
        root.protocol("WM_DELETE_WINDOW", self.quit)
        root.after(POLL_MS, self.poll)

    # ---------- 공통 ----------
    def new_body(self):
        if self.body is not None:
            self.body.destroy()
        self.meter = None
        self.body = frame(self.root, bg=BG, padx=28, pady=22)
        self.body.pack(fill="both", expand=True)
        return self.body

    def apply_sensitivity(self, *_):
        # 감도 1~10: 높을수록 작은 소리도 친 것으로 인정
        if self.mic:
            self.mic.min_level = 0.05 * (0.6 ** (self.sensitivity.get() - 1))

    def poll(self):
        if self.mic and self.meter is not None and self.meter.winfo_exists():
            self.meter.update_level(self.mic.level, self.mic.min_level)
        if self.mic and self.waiting:
            try:
                onset_time, samples = self.mic.results.get_nowait()
            except queue.Empty:
                pass
            else:
                self.judge(onset_time, samples)
        if self.practicing:
            self.timer_label.config(text=format_time(self.elapsed()))
        self.root.after(POLL_MS, self.poll)

    def quit(self):
        if self.mic:
            self.mic.stop()
        self.root.destroy()

    def add_mic_panel(self, parent, show_sensitivity):
        if not self.mic:
            label(parent, "마이크를 사용할 수 없습니다. 연결을 확인하세요.", size=10, color=BAD).pack(side="left")
            return
        info = frame(parent)
        info.pack(side="left")
        label(info, "마이크", size=10, bold=True).pack(anchor="w")
        label(info, self.mic_name, size=9, color=MUTED).pack(anchor="w")
        self.meter = LevelMeter(parent, width=200)
        self.meter.pack(side="left", padx=16)
        if show_sensitivity:
            label(parent, "감도", size=10, color=MUTED).pack(side="left")
            Slider(parent, self.sensitivity, 1, 10, command=self.apply_sensitivity,
                   length=140).pack(side="left", padx=8)

    # ---------- 연습 설정 화면 ----------
    def show_settings(self, select_name=None):
        self.practicing = False
        self.waiting = False
        if self.mic:
            self.mic.accepting = False
        body = self.new_body()

        header = frame(body)
        header.pack(fill="x")
        logo = frame(header)
        logo.pack(side="left")
        label(logo, "Chord", size=24, bold=True).pack(side="left")
        label(logo, "Check", size=24, bold=True, color=ACCENT).pack(side="left")
        label(header, "소리로 확인하는 기타 코드 연습", size=11, color=MUTED).pack(side="left", padx=14, pady=(10, 0))
        RoundButton(header, "그래프 보기", self.show_graph).pack(side="right")
        RoundButton(header, "기록 조회", self.show_records).pack(side="right", padx=8)

        main = frame(body)
        main.pack(fill="both", expand=True, pady=20)

        left = card(main, padx=0, pady=0)
        left.pack(side="left", fill="y")
        list_header = frame(left, padx=16, pady=14)
        list_header.pack(fill="x")
        label(list_header, "코드 그룹", size=12, bold=True).pack(side="left")
        RoundButton(list_header, "+ 새 그룹", lambda: GroupEditor(self), kind="ghost",
                    size=10, padx=10, pady=4).pack(side="right")
        self.group_list = GroupList(left, self.update_group_detail, width=280, height=380)
        self.group_list.pack(fill="both", expand=True)
        self.group_list.set_items([
            (g["name"], f"{'기본 그룹' if g['preset'] else '내 그룹'}  ·  코드 {len(g['chords'])}개")
            for g in self.groups])

        self.detail = card(main, padx=32, pady=28)
        self.detail.pack(side="left", fill="both", expand=True, padx=(20, 0))

        footer = card(body, padx=20, pady=12)
        footer.pack(fill="x")
        self.add_mic_panel(footer, show_sensitivity=True)
        label(footer, "주황 선을 넘는 소리만 '친 것'으로 인정해요", size=9, color=MUTED).pack(side="right")

        index = 0
        for i, g in enumerate(self.groups):
            if g["name"] == select_name:
                index = i
        self.group_list.select(index)

    def selected_group(self):
        if self.group_list.selected is None:
            return None
        return self.groups[self.group_list.selected]

    def update_group_detail(self, index):
        group = self.groups[index]
        for child in self.detail.winfo_children():
            child.destroy()

        label(self.detail, "기본 그룹" if group["preset"] else "내 그룹", size=10, color=ACCENT, bold=True).pack(anchor="w")
        label(self.detail, group["name"], size=26, bold=True).pack(anchor="w", pady=(2, 14))

        chips = frame(self.detail)
        chips.pack(anchor="w")
        for i, chord in enumerate(group["chords"]):
            Chip(chips, chord, size=12, min_width=70).grid(row=i // 6, column=i % 6, padx=(0, 8), pady=4)

        best = records.best_cpm(group["name"])
        stat = frame(self.detail)
        stat.pack(anchor="w", pady=(24, 0))
        label(stat, "최고 기록", size=10, color=MUTED).pack(anchor="w")
        if best is None:
            label(stat, "아직 기록이 없어요", size=16, bold=True, color=MUTED).pack(anchor="w")
        else:
            value = frame(stat)
            value.pack(anchor="w")
            label(value, f"{best:.1f}", size=28, bold=True, color=ACCENT).pack(side="left")
            label(value, " 코드/분", size=12, color=MUTED).pack(side="left", pady=(14, 0))

        actions = frame(self.detail)
        actions.pack(side="bottom", fill="x")
        RoundButton(actions, f"연습 시작  ·  {ROUND_SIZE}개", self.start_round, kind="primary",
                    size=14, bold=True, padx=28, pady=12, radius=14).pack(side="left")
        if not group["preset"]:
            RoundButton(actions, "삭제", self.delete_group, kind="danger").pack(side="right")
            RoundButton(actions, "수정", lambda: GroupEditor(self, group)).pack(side="right", padx=8)

    def delete_group(self):
        group = self.selected_group()
        if group and not group["preset"]:
            if messagebox.askyesno("그룹 삭제", f"'{group['name']}' 그룹을 삭제할까요?"):
                self.groups.remove(group)
                save_groups(self.groups)
                self.show_settings()

    # ---------- 연습 화면 ----------
    def start_round(self):
        group = self.selected_group()
        if group is None:
            return
        if not self.mic:
            messagebox.showerror("마이크 없음", "마이크를 사용할 수 없어 연습을 시작할 수 없습니다.\n" + self.mic_error)
            return
        self.group = group
        self.group_templates = {c: self.templates[c] for c in group["chords"]}
        self.sequence = make_sequence(group["chords"], ROUND_SIZE)
        self.results = []
        self.index = 0
        self.build_practice_screen()
        self.practicing = True
        self.show_chord()

    def build_practice_screen(self):
        body = self.new_body()

        top = frame(body)
        top.pack(fill="x")
        title = frame(top)
        title.pack(side="left")
        label(title, self.group["name"], size=10, color=MUTED).pack(anchor="w")
        self.progress_label = label(title, size=16, bold=True)
        self.progress_label.pack(anchor="w")
        RoundButton(top, "그만하기", self.stop_round, kind="ghost").pack(side="right", padx=(16, 0))
        timer = frame(top)
        timer.pack(side="right")
        label(timer, "시간", size=10, color=MUTED).pack(anchor="e")
        self.timer_label = label(timer, size=16, bold=True)
        self.timer_label.pack(anchor="e")

        self.progress = ProgressBar(body)
        self.progress.pack(fill="x", pady=(12, 18))

        center = frame(body)
        center.pack(fill="both", expand=True)

        current = card(center, padx=36, pady=20)
        current.pack(side="left", fill="both", expand=True)
        inner = frame(current)
        inner.pack(expand=True)
        name_side = frame(inner)
        name_side.pack(side="left", padx=(0, 40))
        label(name_side, "지금 칠 코드", size=10, color=MUTED).pack(anchor="w")
        self.chord_label = label(name_side, size=72, bold=True)
        self.chord_label.pack(anchor="w")
        self.tones = frame(name_side)
        self.tones.pack(anchor="w", pady=(4, 0))
        self.diagram = tk.Canvas(inner, width=250, height=290, bg=SURFACE, highlightthickness=0)
        self.diagram.pack(side="left")

        upcoming = card(center, padx=28, pady=20)
        upcoming.pack(side="left", fill="y", padx=(16, 0))
        label(upcoming, "다음", size=10, color=MUTED).pack()
        self.next_label = label(upcoming, size=30, bold=True, color=MUTED, width=5)
        self.next_label.pack(pady=(6, 0))

        self.judge_label = tk.Label(body, font=font(15, True), bg=BG, padx=18, pady=6)
        self.judge_label.pack(pady=14)

        footer = card(body, padx=20, pady=12)
        footer.pack(fill="x")
        self.add_mic_panel(footer, show_sensitivity=False)
        label(footer, "코드를 한 번 쳐 주세요. 맞든 틀리든 다음 코드로 넘어갑니다.",
              size=9, color=MUTED).pack(side="right")

    def show_chord(self):
        chord = self.sequence[self.index]
        self.chord_label.config(text=chord)
        draw_chord_diagram(self.diagram, self.chords[chord])
        for child in self.tones.winfo_children():
            child.destroy()
        label(self.tones, "구성음", size=9, color=MUTED).pack(side="left", padx=(0, 8))
        for tone in chord_tone_names(self.chords[chord]):
            Chip(self.tones, tone, size=10).pack(side="left", padx=(0, 4))
        upcoming = self.sequence[self.index + 1] if self.index + 1 < len(self.sequence) else "끝"
        self.next_label.config(text=upcoming)
        self.progress_label.config(text=f"{self.index + 1} / {len(self.sequence)}")
        self.progress.set(self.index / len(self.sequence))

        self.mic.clear()
        self.shown_time = time.perf_counter()
        self.waiting = True
        self.mic.accepting = True

    def elapsed(self):
        done = sum(r["seconds"] for r in self.results)
        if self.waiting:
            done += time.perf_counter() - self.shown_time
        return done

    def judge(self, onset_time, samples):
        self.waiting = False
        self.mic.accepting = False
        target = self.sequence[self.index]
        guess, score = recognize(chroma_from_audio(samples), self.group_templates)
        correct = guess == target
        self.results.append({
            "chord": target, "recognized": guess, "correct": correct,
            "seconds": max(0.0, onset_time - self.shown_time), "score": score,
        })

        if correct:
            self.judge_label.config(text=f"방금 친 {target}  ·  정답", fg=GOOD, bg=GOOD_BG)
        else:
            self.judge_label.config(text=f"방금 친 {target}  ·  오답 ({guess}(으)로 들렸어요)", fg=BAD, bg=BAD_BG)

        self.index += 1
        if self.index >= len(self.sequence):
            self.finish_round()
        else:
            self.show_chord()

    def stop_round(self):
        if messagebox.askyesno("그만하기", "이번 판은 기록되지 않습니다. 그만할까요?"):
            self.show_settings(select_name=self.group["name"])

    # ---------- 결과 화면 ----------
    def finish_round(self):
        self.practicing = False
        summary = records.summarize_round(self.results)
        previous_best = records.best_cpm(self.group["name"])
        records.save_round(self.group["name"], self.results, summary)

        body = self.new_body()
        header = frame(body)
        header.pack(fill="x")
        label(header, self.group["name"], size=10, color=MUTED).pack(anchor="w")
        label(header, "연습 결과", size=24, bold=True).pack(anchor="w")

        if previous_best is None:
            best_text, fg, bg = "이 그룹의 첫 기록이에요!", ACCENT, SURFACE2
        elif summary["cpm"] > previous_best:
            best_text, fg, bg = f"최고 기록 달성!   {previous_best:.1f} → {summary['cpm']:.1f} 코드/분", BG, ACCENT
        else:
            best_text, fg, bg = f"이 그룹 최고 기록은 {previous_best:.1f} 코드/분이에요", MUTED, SURFACE2
        tk.Label(body, text=best_text, font=font(12, True), fg=fg, bg=bg, padx=16, pady=6).pack(anchor="w", pady=(12, 0))

        stats = frame(body)
        stats.pack(fill="x", pady=16)
        items = [
            ("정확도", f"{summary['accuracy']:.0%}", f"{summary['total']}개 중 {summary['correct']}개 정답", TEXT),
            ("걸린 시간", format_time(summary["seconds"]), "코드가 뜬 뒤 칠 때까지의 합", TEXT),
            ("분당 코드 수", f"{summary['cpm']:.1f}", "맞게 친 코드 기준", ACCENT),
        ]
        for i, (title, value, note, color) in enumerate(items):
            box = card(stats, padx=22, pady=16)
            box.pack(side="left", fill="x", expand=True, padx=(0 if i == 0 else 12, 0))
            label(box, title, size=10, color=MUTED).pack(anchor="w")
            label(box, value, size=28, bold=True, color=color).pack(anchor="w")
            label(box, note, size=9, color=MUTED).pack(anchor="w")

        table_card = card(body, padx=0, pady=0)
        table_card.pack(fill="both", expand=True)
        table = ttk.Treeview(table_card, columns=("no", "chord", "heard", "result", "sec"),
                             show="headings", height=6)
        for col, title, width in [("no", "순서", 60), ("chord", "제시된 코드", 140), ("heard", "인식된 코드", 140),
                                  ("result", "판정", 100), ("sec", "걸린 시간", 120)]:
            table.heading(col, text=title)
            table.column(col, width=width, anchor="center")
        table.tag_configure("wrong", foreground=BAD)
        for i, r in enumerate(self.results, start=1):
            table.insert("", "end", tags=() if r["correct"] else ("wrong",),
                         values=(i, r["chord"], r["recognized"], "정답" if r["correct"] else "오답",
                                 f"{r['seconds']:.1f}초"))
        scroll = ttk.Scrollbar(table_card, orient="vertical", command=table.yview)
        table.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        table.pack(fill="both", expand=True)

        buttons = frame(body)
        buttons.pack(fill="x", pady=(16, 0))
        RoundButton(buttons, "다시 하기", self.restart_same_group, kind="primary", bold=True,
                    padx=24, pady=10).pack(side="right")
        RoundButton(buttons, "처음으로", lambda: self.show_settings(select_name=self.group["name"]),
                    padx=24, pady=10).pack(side="right", padx=8)

    def restart_same_group(self):
        self.show_settings(select_name=self.group["name"])
        self.start_round()

    # ---------- 기록 조회 / 그래프 ----------
    def show_records(self):
        stats = records.chord_stats()
        if not stats:
            messagebox.showinfo("기록 조회", "아직 연습 기록이 없습니다.")
            return
        win = dark_window(self.root, "연습 기록", "640x560")
        body = frame(win, padx=24, pady=20)
        body.pack(fill="both", expand=True)
        label(body, "연습 기록", size=20, bold=True).pack(anchor="w")
        label(body, f"전체 {records.round_count()}판의 기록을 코드별로 모았어요", size=10, color=MUTED).pack(anchor="w")

        most_wrong = max(stats, key=lambda s: s["wrong_rate"])
        slowest = max(stats, key=lambda s: s["avg_sec"])
        highlights = frame(body)
        highlights.pack(fill="x", pady=16)
        for i, (title, chord, value) in enumerate([
                ("가장 많이 틀린 코드", most_wrong["chord"], f"오답률 {most_wrong['wrong_rate']:.0%}"),
                ("가장 느린 코드", slowest["chord"], f"평균 {slowest['avg_sec']:.1f}초")]):
            box = card(highlights, padx=20, pady=14)
            box.pack(side="left", fill="x", expand=True, padx=(0 if i == 0 else 12, 0))
            label(box, title, size=10, color=MUTED).pack(anchor="w")
            row = frame(box)
            row.pack(anchor="w")
            label(row, chord, size=24, bold=True, color=BAD).pack(side="left")
            label(row, value, size=11, color=MUTED).pack(side="left", padx=12, pady=(10, 0))

        table_card = card(body, padx=0, pady=0)
        table_card.pack(fill="both", expand=True)
        table = ttk.Treeview(table_card, columns=("chord", "count", "wrong", "rate", "avg"), show="headings")
        for col, title in [("chord", "코드"), ("count", "출제 횟수"), ("wrong", "틀린 횟수"),
                           ("rate", "오답률"), ("avg", "평균 걸린 시간")]:
            table.heading(col, text=title)
            table.column(col, width=110, anchor="center")
        for s in stats:
            table.insert("", "end", values=(s["chord"], f"{s['count']}회", f"{s['wrong']}회",
                                            f"{s['wrong_rate']:.0%}", f"{s['avg_sec']:.1f}초"))
        table.pack(fill="both", expand=True)

    def show_graph(self):
        stats = records.chord_stats()
        if not stats:
            messagebox.showinfo("그래프 보기", "아직 연습 기록이 없습니다.")
            return
        win = dark_window(self.root, "연습 그래프", "960x720")

        fig = Figure(figsize=(9.6, 7.2), dpi=100, facecolor=BG)
        names = [s["chord"] for s in stats]
        blue = "#5b8def"

        ax_time = fig.add_subplot(2, 2, 1)
        times = [s["avg_sec"] for s in stats]
        ax_time.bar(names, times, color=[BAD if t == max(times) else blue for t in times])
        ax_time.set_title("코드별 평균 걸린 시간 (초)")

        ax_wrong = fig.add_subplot(2, 2, 2)
        rates = [s["wrong_rate"] * 100 for s in stats]
        ax_wrong.bar(names, rates, color=[BAD if r == max(rates) and r > 0 else blue for r in rates])
        ax_wrong.set_title("코드별 오답률 (%)")

        ax_cpm = fig.add_subplot(2, 1, 2)
        days = records.daily_cpm()
        ax_cpm.plot([d for d, _ in days], [v for _, v in days], marker="o", color=ACCENT, linewidth=2)
        ax_cpm.set_title("날짜별 분당 코드 수")

        for ax in (ax_time, ax_wrong, ax_cpm):
            ax.set_facecolor(SURFACE)
            ax.title.set_color(TEXT)
            ax.tick_params(colors=MUTED, axis="both")
            ax.tick_params(axis="x", labelrotation=45)
            ax.grid(axis="y", color=BORDER, linewidth=0.6)
            ax.set_axisbelow(True)
            for spine in ax.spines.values():
                spine.set_visible(False)
        fig.tight_layout(pad=2.0)

        canvas = FigureCanvasTkAgg(fig, master=win)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)


def main():
    root = tk.Tk()
    ChordCheckApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
