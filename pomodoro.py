import tkinter as tk
from tkinter import ttk, messagebox
import math
import time
import json
import os
import sys
import subprocess
import threading
import winsound

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(SCRIPT_DIR, "pomodoro_data.json")

MODES = {
    "pomodoro":    {"label": "专注",  "minutes": 25, "color": "#ff6b6b", "bg": "#2a1515"},
    "short_break": {"label": "短休息", "minutes": 5,  "color": "#51cf66", "bg": "#152a15"},
    "long_break":  {"label": "长休息", "minutes": 15, "color": "#339af0", "bg": "#151a2a"},
}

MODE_LIST = ["pomodoro", "short_break", "long_break"]


class PomodoroApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("番茄钟")
        self.root.geometry("380x520")
        self.root.resizable(False, False)
        self.root.configure(bg="#121212")

        # Try to set app icon
        try:
            self.root.iconbitmap(default="")
        except Exception:
            pass

        # State
        self.current_mode = "pomodoro"
        self.time_left = MODES["pomodoro"]["minutes"] * 60
        self.total_time = self.time_left
        self.is_running = False
        self.timer_id = None
        self.sessions_today = 0
        self.today_date = ""
        self.always_on_top = tk.BooleanVar(value=False)

        self.load_data()
        self.build_ui()
        self.update_display()
        self.update_mode_buttons()

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.mainloop()

    # ---- Data ----

    def load_data(self):
        try:
            with open(DATA_FILE, "r") as f:
                data = json.load(f)
            self.sessions_today = data.get("sessions_today", 0)
            self.today_date = data.get("today_date", "")
        except Exception:
            self.sessions_today = 0
            self.today_date = ""

        today = time.strftime("%Y-%m-%d")
        if self.today_date != today:
            self.sessions_today = 0
            self.today_date = today

    def save_data(self):
        try:
            with open(DATA_FILE, "w") as f:
                json.dump({
                    "sessions_today": self.sessions_today,
                    "today_date": self.today_date,
                }, f, indent=2)
        except Exception:
            pass

    # ---- UI ----

    def build_ui(self):
        # Top bar
        top_bar = tk.Frame(self.root, bg="#121212")
        top_bar.pack(fill=tk.X, padx=20, pady=(20, 0))

        tk.Label(top_bar, text="番茄钟", font=("Microsoft YaHei UI", 18, "bold"),
                 fg="#ffffff", bg="#121212").pack(side=tk.LEFT)

        self.top_check = ttk.Checkbutton(
            top_bar, text="置顶", variable=self.always_on_top,
            command=self.toggle_on_top)
        self.top_check.pack(side=tk.RIGHT)
        style = ttk.Style()
        style.configure("TCheckbutton", background="#121212", foreground="#888")

        # Mode buttons
        mode_frame = tk.Frame(self.root, bg="#1e1e1e")
        mode_frame.pack(pady=(16, 0))

        # Rounded button container
        self.mode_btn_frame = tk.Frame(mode_frame, bg="#1e1e1e")
        self.mode_btn_frame.pack()

        self.mode_buttons = {}
        for i, key in enumerate(MODE_LIST):
            btn = tk.Button(
                self.mode_btn_frame,
                text=MODES[key]["label"],
                font=("Microsoft YaHei UI", 10),
                command=lambda k=key: self.switch_mode(k),
                relief=tk.FLAT,
                padx=16, pady=6,
                borderwidth=0,
                cursor="hand2",
            )
            btn.pack(side=tk.LEFT, padx=2)
            self.mode_buttons[key] = btn

        # Timer canvas
        self.canvas_size = 260
        self.canvas = tk.Canvas(
            self.root,
            width=self.canvas_size,
            height=self.canvas_size,
            bg="#121212",
            highlightthickness=0,
        )
        self.canvas.pack(pady=(24, 0))

        self.draw_timer()

        # Time label (on top of canvas)
        self.time_label = tk.Label(
            self.canvas,
            text="25:00",
            font=("Consolas", 48, "bold"),
            fg="#ffffff",
            bg="#121212",
        )
        self.time_label.place(x=self.canvas_size // 2, y=self.canvas_size // 2 - 8,
                              anchor=tk.CENTER)

        self.status_label = tk.Label(
            self.canvas,
            text="准备开始",
            font=("Microsoft YaHei UI", 10),
            fg="#666666",
            bg="#121212",
        )
        self.status_label.place(x=self.canvas_size // 2, y=self.canvas_size // 2 + 34,
                                anchor=tk.CENTER)

        # Buttons
        btn_frame = tk.Frame(self.root, bg="#121212")
        btn_frame.pack(pady=(20, 0))

        self.btn_reset = tk.Button(
            btn_frame, text="重置", font=("Microsoft YaHei UI", 10),
            fg="#cccccc", bg="#1e1e1e", relief=tk.FLAT,
            width=8, height=2, cursor="hand2",
            command=self.reset,
        )
        self.btn_reset.pack(side=tk.LEFT, padx=6)

        self.btn_start = tk.Button(
            btn_frame, text="开始", font=("Microsoft YaHei UI", 11, "bold"),
            fg="#ffffff", bg="#ff6b6b", relief=tk.FLAT,
            width=10, height=2, cursor="hand2",
            command=self.toggle_timer,
        )
        self.btn_start.pack(side=tk.LEFT, padx=6)

        self.btn_skip = tk.Button(
            btn_frame, text="跳过", font=("Microsoft YaHei UI", 10),
            fg="#cccccc", bg="#1e1e1e", relief=tk.FLAT,
            width=8, height=2, cursor="hand2",
            command=self.skip,
        )
        self.btn_skip.pack(side=tk.LEFT, padx=6)

        # Info
        info_frame = tk.Frame(self.root, bg="#121212")
        info_frame.pack(pady=(20, 0))

        self.info_label = tk.Label(
            info_frame,
            text="今日完成 0 个番茄",
            font=("Microsoft YaHei UI", 10),
            fg="#555555",
            bg="#121212",
        )
        self.info_label.pack()

        # Hint
        tk.Label(
            self.root,
            text="空格键 开始/暂停    R键 重置",
            font=("Microsoft YaHei UI", 9),
            fg="#333333",
            bg="#121212",
        ).pack(pady=(8, 0))

        # Bind keys
        self.root.bind("<space>", lambda e: self.toggle_timer())
        self.root.bind("r", lambda e: self.reset())
        self.root.bind("s", lambda e: self.skip())

    def draw_timer(self):
        self.canvas.delete("ring")
        cx = cy = self.canvas_size // 2
        r = 110
        sw = 10

        # Background ring
        self.canvas.create_oval(
            cx - r, cy - r, cx + r, cy + r,
            outline="#1e1e1e", width=sw,
            tags="ring",
        )

        # Progress ring
        self.progress_arc = self.canvas.create_arc(
            cx - r, cy - r, cx + r, cy + r,
            start=90, extent=359.99,
            outline=MODES[self.current_mode]["color"],
            width=sw,
            style="arc",
            tags="ring",
        )

    def update_progress(self):
        ratio = self.time_left / self.total_time
        extent = 359.99 * ratio
        self.canvas.itemconfig(self.progress_arc, extent=extent,
                               outline=MODES[self.current_mode]["color"])

    def update_display(self):
        mins = self.time_left // 60
        secs = self.time_left % 60
        self.time_label.config(text=f"{mins:02d}:{secs:02d}")

        if self.is_running:
            col = MODES[self.current_mode]["color"]
        else:
            col = "#ffffff"
        self.time_label.config(fg=col)

        if self.is_running:
            self.status_label.config(text=MODES[self.current_mode]["label"] + "中...")
        elif self.time_left == self.total_time:
            self.status_label.config(text="准备开始")
        else:
            self.status_label.config(text="已暂停")

        self.info_label.config(text=f"今日完成 {self.sessions_today} 个番茄")
        self.update_progress()
        self.root.title(
            f"{mins:02d}:{secs:02d} - {MODES[self.current_mode]['label']}"
        )

    def update_mode_buttons(self):
        for key, btn in self.mode_buttons.items():
            if key == self.current_mode:
                btn.config(
                    bg=MODES[key]["color"],
                    fg="#ffffff",
                    activebackground=MODES[key]["color"],
                    activeforeground="#ffffff",
                )
            else:
                btn.config(
                    bg="#2a2a2a",
                    fg="#777777",
                    activebackground="#333333",
                    activeforeground="#aaaaaa",
                )

    def toggle_on_top(self):
        self.root.attributes("-topmost", self.always_on_top.get())

    # ---- Core Logic ----

    def switch_mode(self, mode):
        if mode == self.current_mode and self.is_running:
            return
        self.stop_timer()
        self.current_mode = mode
        self.time_left = MODES[mode]["minutes"] * 60
        self.total_time = self.time_left
        self.update_mode_buttons()
        self.update_display()

    def toggle_timer(self):
        if self.is_running:
            self.stop_timer()
        else:
            self.start_timer()

    def start_timer(self):
        if self.time_left <= 0:
            self.time_left = MODES[self.current_mode]["minutes"] * 60
            self.total_time = self.time_left
        self.is_running = True
        self.btn_start.config(text="暂停", bg="#444444")
        self.timer_id = self.root.after(1000, self.tick)
        self.update_display()

    def stop_timer(self):
        self.is_running = False
        self.btn_start.config(text="开始", bg="#ff6b6b")
        if self.timer_id:
            self.root.after_cancel(self.timer_id)
            self.timer_id = None
        self.update_display()

    def tick(self):
        self.time_left -= 1
        self.update_display()

        if self.time_left <= 0:
            self.finish()
        else:
            self.timer_id = self.root.after(1000, self.tick)

    def finish(self):
        self.stop_timer()
        self.time_left = 0
        self.update_display()

        if self.current_mode == "pomodoro":
            self.sessions_today += 1
            self.save_data()
            self.play_sound()
            self.flash_window()

        # Auto-switch
        if self.current_mode == "pomodoro":
            next_mode = "long_break" if self.sessions_today % 4 == 0 else "short_break"
        elif self.current_mode == "short_break":
            next_mode = "pomodoro"
        else:
            next_mode = "pomodoro"

        self.root.after(500, lambda: self.switch_mode(next_mode))

    def reset(self):
        self.stop_timer()
        self.time_left = MODES[self.current_mode]["minutes"] * 60
        self.total_time = self.time_left
        self.update_display()

    def skip(self):
        self.stop_timer()
        self.time_left = 0
        self.update_display()
        self.finish()

    def play_sound(self):
        threading.Thread(target=self._play_sound_thread, daemon=True).start()

    def _play_sound_thread(self):
        try:
            for freq in [523, 659, 784]:
                winsound.Beep(freq, 200)
        except Exception:
            pass
        try:
            for freq in [784, 1047, 784]:
                winsound.Beep(freq, 150)
        except Exception:
            pass

    def flash_window(self):
        try:
            self.root.attributes("-topmost", True)
            self.root.update()
            for _ in range(3):
                self.time_label.config(fg="#ff6b6b")
                self.root.update()
                time.sleep(0.15)
                self.time_label.config(fg="#ffffff")
                self.root.update()
                time.sleep(0.15)
            self.root.attributes("-topmost", self.always_on_top.get())
        except Exception:
            pass

    def on_close(self):
        self.stop_timer()
        self.root.destroy()


if __name__ == "__main__":
    PomodoroApp()
