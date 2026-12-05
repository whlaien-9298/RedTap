import ctypes
import json
import os
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pynput import keyboard, mouse

# ================= 配置文件路径 =================
CONFIG_FILE = "config.json"


# ================= 底层驱动级按键模拟 (DirectInput ScanCode) =================
PUL = ctypes.POINTER(ctypes.c_ulong)


class KeyBdInput(ctypes.Structure):
  _fields_ = [
      ("wVk", ctypes.c_ushort),
      ("wScan", ctypes.c_ushort),
      ("dwFlags", ctypes.c_ulong),
      ("time", ctypes.c_ulong),
      ("dwExtraInfo", PUL),
  ]


class HardwareInput(ctypes.Structure):
  _fields_ = [
      ("uMsg", ctypes.c_ulong),
      ("wParam", ctypes.c_short),
      ("lParam", ctypes.c_short),
  ]


class MouseInput(ctypes.Structure):
  _fields_ = [
      ("dx", ctypes.c_long),
      ("dy", ctypes.c_long),
      ("mouseData", ctypes.c_ulong),
      ("dwFlags", ctypes.c_ulong),
      ("time", ctypes.c_ulong),
      ("dwExtraInfo", PUL),
  ]


class Input_I(ctypes.Union):
  _fields_ = [("ki", KeyBdInput), ("mi", MouseInput), ("hi", HardwareInput)]


class Input(ctypes.Structure):
  _fields_ = [("type", ctypes.c_ulong), ("ii", Input_I)]


VK_SCANCODE_MAP = {
    "a": 0x1E,
    "b": 0x30,
    "c": 0x2E,
    "d": 0x20,
    "e": 0x12,
    "f": 0x21,
    "g": 0x22,
    "h": 0x23,
    "i": 0x17,
    "j": 0x24,
    "k": 0x25,
    "l": 0x26,
    "m": 0x32,
    "n": 0x31,
    "o": 0x18,
    "p": 0x19,
    "q": 0x10,
    "r": 0x13,
    "s": 0x1F,
    "t": 0x14,
    "u": 0x16,
    "v": 0x2F,
    "w": 0x11,
    "x": 0x2D,
    "y": 0x15,
    "z": 0x2C,
    "1": 0x02,
    "2": 0x03,
    "3": 0x04,
    "4": 0x05,
    "5": 0x06,
    "6": 0x07,
    "7": 0x08,
    "8": 0x09,
    "9": 0x0A,
    "0": 0x0B,
    "space": 0x39,
    "enter": 0x1C,
    "shift": 0x2A,
    "ctrl": 0x1D,
    "alt": 0x38,
    "tab": 0x0F,
    "esc": 0x01,
    "f1": 0x3B,
    "f2": 0x3C,
    "f3": 0x3D,
    "f4": 0x3E,
    "f5": 0x3F,
    "f6": 0x40,
    "f7": 0x41,
    "f8": 0x42,
    "f9": 0x43,
    "f10": 0x44,
    "f11": 0x57,
    "f12": 0x58,
}


def send_game_key_event(key_str, action):
  """驱动级键盘模拟"""
  try:
    key_str = str(key_str).lower().strip()
    scan_code = VK_SCANCODE_MAP.get(key_str, None)
    if not scan_code and len(key_str) > 0:
      scan_code = ctypes.windll.user32.MapVirtualKeyW(
          ord(key_str[0].upper()), 0
      )
    if not scan_code or scan_code == 0:
      return

    extra = ctypes.c_ulong(0)
    ii_ = Input_I()
    flags = 0x0008 if action == "press" else (0x0008 | 0x0002)
    ii_.ki = KeyBdInput(0, scan_code, flags, 0, ctypes.pointer(extra))

    x = Input(ctypes.c_ulong(1), ii_)
    ctypes.windll.user32.SendInput(1, ctypes.pointer(x), ctypes.sizeof(x))
  except Exception:
    pass


def send_game_mouse_event(btn_type, action):
  """驱动级鼠标模拟"""
  try:
    extra = ctypes.c_ulong(0)
    ii_ = Input_I()

    flags = 0
    if btn_type == "left":
      flags = (
          0x0002 if action == "press" else 0x0004
      )  # MOUSEEVENTF_LEFTDOWN / LEFTUP
    elif btn_type == "right":
      flags = (
          0x0008 if action == "press" else 0x0010
      )  # MOUSEEVENTF_RIGHTDOWN / RIGHTUP
    elif btn_type == "middle":
      flags = (
          0x0020 if action == "press" else 0x0040
      )  # MOUSEEVENTF_MIDDLEDOWN / MIDDLEUP

    if flags > 0:
      ii_.mi = MouseInput(0, 0, 0, flags, 0, ctypes.pointer(extra))
      x = Input(ctypes.c_ulong(0), ii_)  # INPUT_MOUSE = 0
      ctypes.windll.user32.SendInput(1, ctypes.pointer(x), ctypes.sizeof(x))
  except Exception:
    pass


# ================= GUI 主程序 =================
class AutoKeyMouseApp:

  def __init__(self, root):
    self.root = root
    self.root.title("键鼠自动化工具 v5.2 (默认F10快捷键)")
    self.root.geometry("580x560")
    self.root.resizable(False, False)

    self.is_running = False
    self.is_recording = False
    self.recorded_script = []
    self.hotkey_name = "f10"  # 默认快捷键改为 f10
    self.record_start_time = 0
    self.current_script_path = ""

    self.mouse_controller = mouse.Controller()
    self.key_controller = keyboard.Controller()

    self.setup_ui()
    self.start_hotkey_listener()

    # 启动时自动加载上一次的脚本
    self.load_last_script_on_startup()

  def setup_ui(self):
    self.notebook = ttk.Notebook(self.root)
    self.notebook.pack(fill="both", expand=True, padx=10, pady=5)

    # 1. 键鼠连点 Tab
    self.click_tab_frame = ttk.Frame(self.notebook)
    self.notebook.add(self.click_tab_frame, text=" 键鼠连点 ")
    self.setup_click_tab()

    # 2. 录制与编辑 Tab
    self.record_frame = ttk.Frame(self.notebook)
    self.notebook.add(self.record_frame, text=" 录制与编辑 ")
    self.setup_record_tab()

    # 底端控制区
    bottom_frame = ttk.LabelFrame(self.root, text="运行控制区")
    bottom_frame.pack(fill="x", padx=10, pady=5)

    self.mode_var = tk.StringVar(value="game")
    ttk.Radiobutton(
        bottom_frame, text="普通模式", variable=self.mode_var, value="normal"
    ).pack(side="left", padx=15, pady=5)
    ttk.Radiobutton(
        bottom_frame,
        text="游戏模式(推荐/含长按)",
        variable=self.mode_var,
        value="game",
    ).pack(side="left", padx=10, pady=5)

    ttk.Label(bottom_frame, text="快捷键:").pack(
        side="left", padx=(30, 5), pady=5
    )
    self.hotkey_combo = ttk.Combobox(
        bottom_frame,
        values=["F8", "F9", "F10", "F11", "F12"],
        width=5,
        state="readonly",
    )
    self.hotkey_combo.set("F10")  # 默认选中 F10
    self.hotkey_combo.pack(side="left", padx=5)
    self.hotkey_combo.bind("<<ComboboxSelected>>", self.update_hotkey)

    self.status_label = tk.Label(
        self.root,
        text="按 [F10] 开始操作",
        font=("Microsoft YaHei", 12, "bold"),
        fg="red",
        pady=8,
    )
    self.status_label.pack()

  def setup_click_tab(self):
    frame = ttk.LabelFrame(self.click_tab_frame, text="固定连点设置")
    frame.pack(fill="both", expand=True, padx=15, pady=15)

    ttk.Label(frame, text="连点类型:").grid(
        row=0, column=0, padx=10, pady=15, sticky="w"
    )
    self.target_type_combo = ttk.Combobox(
        frame,
        values=["键盘按键", "鼠标左键", "鼠标右键", "鼠标中键"],
        width=12,
        state="readonly",
    )
    self.target_type_combo.set("鼠标左键")
    self.target_type_combo.grid(row=0, column=1, padx=5, pady=15, sticky="w")
    self.target_type_combo.bind(
        "<<ComboboxSelected>>", self.on_click_type_change
    )

    self.key_entry_label = ttk.Label(frame, text="键盘按键:")
    self.target_key_entry = ttk.Entry(frame, width=12)
    self.target_key_entry.insert(0, "space")

    ttk.Label(frame, text="间隔时间:").grid(
        row=2, column=0, padx=10, pady=15, sticky="w"
    )
    self.interval_entry = ttk.Entry(frame, width=12)
    self.interval_entry.insert(0, "100")
    self.interval_entry.grid(row=2, column=1, padx=5, pady=15, sticky="w")
    ttk.Label(frame, text="毫秒 (1秒 = 1000毫秒)").grid(
        row=2, column=2, padx=5, pady=15, sticky="w"
    )

    ttk.Label(frame, text="循环次数:").grid(
        row=3, column=0, padx=10, pady=15, sticky="w"
    )
    self.click_loop_type = tk.StringVar(value="infinite")
    ttk.Radiobutton(
        frame, text="无限循环", variable=self.click_loop_type, value="infinite"
    ).grid(row=3, column=1, sticky="w")

    loop_cnt_frame = ttk.Frame(frame)
    loop_cnt_frame.grid(row=3, column=2, sticky="w")
    ttk.Radiobutton(
        loop_cnt_frame, text="指定次数:", variable=self.click_loop_type, value="count"
    ).pack(side="left")
    self.click_loop_count_entry = ttk.Entry(loop_cnt_frame, width=6)
    self.click_loop_count_entry.insert(0, "10")
    self.click_loop_count_entry.pack(side="left", padx=5)

  def on_click_type_change(self, event=None):
    if self.target_type_combo.get() == "键盘按键":
      self.key_entry_label.grid(row=1, column=0, padx=10, pady=15, sticky="w")
      self.target_key_entry.grid(row=1, column=1, padx=5, pady=15, sticky="w")
    else:
      self.key_entry_label.grid_remove()
      self.target_key_entry.grid_remove()

  def setup_record_tab(self):
    top_btn_frame = ttk.Frame(self.record_frame)
    top_btn_frame.pack(fill="x", padx=10, pady=5)

    self.rec_btn = ttk.Button(
        top_btn_frame,
        text="🔴 开始录制 (按F10停止)",
        command=self.toggle_recording,
    )
    self.rec_btn.pack(side="left", padx=5)

    ttk.Button(
        top_btn_frame, text="💾 保存脚本", command=self.save_script_to_file
    ).pack(side="left", padx=5)
    ttk.Button(
        top_btn_frame, text="📂 打开脚本", command=self.load_script_from_file
    ).pack(side="left", padx=5)

    rec_loop_frame = ttk.Frame(self.record_frame)
    rec_loop_frame.pack(fill="x", padx=10, pady=2)
    ttk.Label(rec_loop_frame, text="脚本回放循环:").pack(side="left", padx=5)
    self.rec_loop_type = tk.StringVar(value="infinite")
    ttk.Radiobutton(
        rec_loop_frame, text="无限循环", variable=self.rec_loop_type, value="infinite"
    ).pack(side="left", padx=5)
    ttk.Radiobutton(
        rec_loop_frame, text="指定次数:", variable=self.rec_loop_type, value="count"
    ).pack(side="left", padx=5)
    self.rec_loop_count_entry = ttk.Entry(rec_loop_frame, width=6)
    self.rec_loop_count_entry.insert(0, "5")
    self.rec_loop_count_entry.pack(side="left")

    list_frame = ttk.LabelFrame(self.record_frame, text="录制动作编辑列表")
    list_frame.pack(fill="both", expand=True, padx=10, pady=5)

    columns = ("step", "action", "key", "delay")
    self.tree = ttk.Treeview(
        list_frame, columns=columns, show="headings", height=7
    )
    self.tree.heading("step", text="序号")
    self.tree.heading("action", text="动作")
    self.tree.heading("key", text="按键/鼠标类型")
    self.tree.heading("delay", text="距离上一动作延时(毫秒)")

    self.tree.column("step", width=50, anchor="center")
    self.tree.column("action", width=80, anchor="center")
    self.tree.column("key", width=120, anchor="center")
    self.tree.column("delay", width=140, anchor="center")
    self.tree.pack(side="left", fill="both", expand=True)

    scrollbar = ttk.Scrollbar(
        list_frame, orient="vertical", command=self.tree.yview
    )
    self.tree.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")

    self.tree.bind("<Double-1>", self.on_tree_double_click)

    edit_btn_frame = ttk.Frame(self.record_frame)
    edit_btn_frame.pack(fill="x", padx=10, pady=5)

    ttk.Button(
        edit_btn_frame, text="➕ 插入步骤", command=self.add_tree_item
    ).pack(side="left", padx=5)
    ttk.Button(
        edit_btn_frame, text="❌ 删除选中行", command=self.delete_tree_item
    ).pack(side="left", padx=5)
    ttk.Button(
        edit_btn_frame, text="🧹 清空全部", command=self.clear_tree_items
    ).pack(side="left", padx=5)

  # ================= 脚本路径记忆与配置文件读写 =================
  def save_config_path(self, path):
    try:
      self.current_script_path = path
      with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump({"last_script_path": path}, f, ensure_ascii=False, indent=2)
    except Exception as e:
      print(f"保存配置文件失败: {e}")

  def load_last_script_on_startup(self):
    if os.path.exists(CONFIG_FILE):
      try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
          data = json.load(f)
          last_path = data.get("last_script_path", "")
          if last_path and os.path.exists(last_path):
            with open(last_path, "r", encoding="utf-8") as sf:
              self.recorded_script = json.load(sf)
              self.current_script_path = last_path
              self.update_tree_display()
              self.status_label.config(
                  text=(
                      f"已自动加载上次脚本: {os.path.basename(last_path)} (按"
                      f" [{self.hotkey_combo.get()}] 回放)"
                  ),
                  fg="blue",
              )
      except Exception as e:
        print(f"自动加载脚本失败: {e}")

  def update_tree_display(self):
    self.clear_tree_items()
    for idx, item in enumerate(self.recorded_script, start=1):
      act_text = "按下" if item["action"] == "press" else "抬起"
      self.tree.insert(
          "", "end", values=(idx, act_text, item["key"], item["delay"])
      )

  def add_tree_item(self):
    self.recorded_script.append(
        {"action": "press", "key": "mouse_left", "delay": 200}
    )
    self.update_tree_display()

  def delete_tree_item(self):
    selected = self.tree.selection()
    if not selected:
      return
    idx = int(self.tree.item(selected[0])["values"][0]) - 1
    if 0 <= idx < len(self.recorded_script):
      del self.recorded_script[idx]
      self.update_tree_display()

  def clear_tree_items(self):
    for item in self.tree.get_children():
      self.tree.delete(item)

  def on_tree_double_click(self, event):
    item_id = self.tree.selection()
    if not item_id:
      return
    item_id = item_id[0]
    idx = int(self.tree.item(item_id)["values"][0]) - 1

    curr_act = self.recorded_script[idx]["action"]
    curr_key = self.recorded_script[idx]["key"]
    curr_delay = self.recorded_script[idx]["delay"]

    edit_win = tk.Toplevel(self.root)
    edit_win.title(f"编辑第 {idx + 1} 步")
    edit_win.geometry("280x180")

    ttk.Label(edit_win, text="动作类型:").grid(row=0, column=0, padx=10, pady=10)
    act_combo = ttk.Combobox(
        edit_win, values=["press (按下)", "release (抬起)"], width=14, state="readonly"
    )
    act_combo.set(
        "press (按下)" if curr_act == "press" else "release (抬起)"
    )
    act_combo.grid(row=0, column=1)

    ttk.Label(edit_win, text="按键/鼠标:").grid(row=1, column=0, padx=10, pady=10)
    key_ent = ttk.Entry(edit_win, width=14)
    key_ent.insert(0, curr_key)
    key_ent.grid(row=1, column=1)

    ttk.Label(edit_win, text="延迟(毫秒):").grid(row=2, column=0, padx=10, pady=10)
    delay_ent = ttk.Entry(edit_win, width=14)
    delay_ent.insert(0, str(curr_delay))
    delay_ent.grid(row=2, column=1)

    def save_change():
      self.recorded_script[idx]["action"] = (
          "press" if "press" in act_combo.get() else "release"
      )
      self.recorded_script[idx]["key"] = key_ent.get().strip().lower()
      try:
        self.recorded_script[idx]["delay"] = int(delay_ent.get())
      except ValueError:
        pass
      self.update_tree_display()
      edit_win.destroy()

    ttk.Button(edit_win, text="保存修改", command=save_change).grid(
        row=3, column=0, columnspan=2, pady=10
    )

  def save_script_to_file(self):
    if not self.recorded_script:
      messagebox.showwarning("警告", "当前没有任何动作可保存！")
      return
    filepath = filedialog.asksaveasfilename(
        defaultextension=".json",
        filetypes=[("JSON 脚本文件", "*.json"), ("所有文件", "*.*")],
    )
    if filepath:
      with open(filepath, "w", encoding="utf-8") as f:
        json.dump(self.recorded_script, f, ensure_ascii=False, indent=2)
      self.save_config_path(filepath)
      messagebox.showinfo("成功", "脚本文件保存成功！")

  def load_script_from_file(self):
    filepath = filedialog.askopenfilename(
        filetypes=[("JSON 脚本文件", "*.json"), ("所有文件", "*.*")]
    )
    if filepath:
      try:
        with open(filepath, "r", encoding="utf-8") as f:
          self.recorded_script = json.load(f)
        self.update_tree_display()
        self.save_config_path(filepath)
        messagebox.showinfo(
            "成功", f"成功加载 {len(self.recorded_script)} 条脚本动作！"
        )
      except Exception as e:
        messagebox.showerror("错误", f"加载文件失败: {e}")

  def update_hotkey(self, event=None):
    self.hotkey_name = self.hotkey_combo.get().lower()
    if not self.is_running:
      self.status_label.config(
          text=f"按 [{self.hotkey_combo.get()}] 开始/暂停", fg="red"
      )

  def toggle_action(self):
    if self.is_recording:
      self.toggle_recording()
      return

    self.is_running = not self.is_running
    current_tab = self.notebook.index(self.notebook.select())

    if self.is_running:
      mode_str = (
          "【游戏模式】" if self.mode_var.get() == "game" else "【普通模式】"
      )
      if current_tab == 0:
        self.status_label.config(
            text=f"{mode_str} 连点运行中...", fg="green"
        )
        threading.Thread(target=self.key_click_loop, daemon=True).start()
      elif current_tab == 1:
        if not self.recorded_script:
          messagebox.showwarning("提示", "列表无脚本，请先录制或打开脚本！")
          self.is_running = False
          return
        self.status_label.config(
            text=f"{mode_str} 脚本回放中...", fg="green"
        )
        threading.Thread(target=self.play_script_loop, daemon=True).start()
    else:
      self.status_label.config(
          text=f"按 [{self.hotkey_combo.get()}] 开始操作", fg="red"
      )

  def stop_execution_ui(self):
    self.is_running = False
    self.status_label.config(
        text=f"任务已完成/停止 (按 [{self.hotkey_combo.get()}] 再次运行)",
        fg="blue",
    )

  def key_click_loop(self):
    try:
      interval_sec = max(
          0.001, float(self.interval_entry.get()) / 1000.0
      )
    except ValueError:
      interval_sec = 0.1

    target_type = self.target_type_combo.get()
    target_key = self.target_key_entry.get().strip().lower()

    max_loops = -1
    if self.click_loop_type.get() == "count":
      try:
        max_loops = int(self.click_loop_count_entry.get())
      except ValueError:
        max_loops = 1

    loop_count = 0

    while self.is_running:
      if max_loops > 0 and loop_count >= max_loops:
        self.stop_execution_ui()
        break

      if self.mode_var.get() == "game":
        if target_type == "键盘按键":
          send_game_key_event(target_key, "press")
          time.sleep(0.015)
          send_game_key_event(target_key, "release")
        elif target_type == "鼠标左键":
          send_game_mouse_event("left", "press")
          time.sleep(0.015)
          send_game_mouse_event("left", "release")
        elif target_type == "鼠标右键":
          send_game_mouse_event("right", "press")
          time.sleep(0.015)
          send_game_mouse_event("right", "release")
        elif target_type == "鼠标中键":
          send_game_mouse_event("middle", "press")
          time.sleep(0.015)
          send_game_mouse_event("middle", "release")
      else:
        try:
          if target_type == "键盘按键":
            self.key_controller.press(target_key)
            self.key_controller.release(target_key)
          elif target_type == "鼠标左键":
            self.mouse_controller.click(mouse.Button.left)
          elif target_type == "鼠标右键":
            self.mouse_controller.click(mouse.Button.right)
          elif target_type == "鼠标中键":
            self.mouse_controller.click(mouse.Button.middle)
        except Exception:
          pass

      loop_count += 1
      time.sleep(interval_sec)

  def toggle_recording(self):
    self.is_recording = not self.is_recording
    if self.is_recording:
      self.recorded_script = []
      self.record_start_time = time.time()
      self.rec_btn.config(text="⏹️ 停止录制 (按 F10)")
      self.status_label.config(text="正在录制键鼠动作...", fg="orange")

      self.key_listener = keyboard.Listener(
          on_press=self.on_record_press, on_release=self.on_record_release
      )
      self.mouse_listener = mouse.Listener(
          on_click=self.on_record_mouse_click
      )
      self.key_listener.start()
      self.mouse_listener.start()
    else:
      if hasattr(self, "key_listener"):
        self.key_listener.stop()
      if hasattr(self, "mouse_listener"):
        self.mouse_listener.stop()
      self.rec_btn.config(text="🔴 开始录制 (按F10停止)")
      self.update_tree_display()
      self.status_label.config(
          text=f"按 [{self.hotkey_combo.get()}] 回放录制动作", fg="blue"
      )

  def on_record_press(self, key):
    if hasattr(key, "name") and key.name == self.hotkey_name:
      return
    delay_ms = int((time.time() - self.record_start_time) * 1000)
    self.record_start_time = time.time()

    key_str = (
        key.char
        if hasattr(key, "char") and key.char
        else getattr(key, "name", "")
    )
    if key_str:
      self.recorded_script.append(
          {"action": "press", "key": key_str.lower(), "delay": delay_ms}
      )

  def on_record_release(self, key):
    if hasattr(key, "name") and key.name == self.hotkey_name:
      return
    delay_ms = int((time.time() - self.record_start_time) * 1000)
    self.record_start_time = time.time()

    key_str = (
        key.char
        if hasattr(key, "char") and key.char
        else getattr(key, "name", "")
    )
    if key_str:
      self.recorded_script.append(
          {"action": "release", "key": key_str.lower(), "delay": delay_ms}
      )

  def on_record_mouse_click(self, x, y, button, pressed):
    if not self.is_recording:
      return
    delay_ms = int((time.time() - self.record_start_time) * 1000)
    self.record_start_time = time.time()

    btn_str = f"mouse_{button.name}"
    action_str = "press" if pressed else "release"
    self.recorded_script.append(
        {"action": action_str, "key": btn_str, "delay": delay_ms}
    )

  def play_script_loop(self):
    max_loops = -1
    if self.rec_loop_type.get() == "count":
      try:
        max_loops = int(self.rec_loop_count_entry.get())
      except ValueError:
        max_loops = 1

    loop_count = 0

    while self.is_running:
      if max_loops > 0 and loop_count >= max_loops:
        self.stop_execution_ui()
        break

      for item in self.recorded_script:
        if not self.is_running:
          break

        time.sleep(item["delay"] / 1000.0)

        key_str = item["key"]
        action = item["action"]

        if self.mode_var.get() == "game":
          if key_str.startswith("mouse_"):
            btn_name = key_str.replace("mouse_", "")
            send_game_mouse_event(btn_name, action)
          else:
            send_game_key_event(key_str, action)
        else:
          try:
            if key_str.startswith("mouse_"):
              btn = mouse.Button.left
              if "right" in key_str:
                btn = mouse.Button.right
              elif "middle" in key_str:
                btn = mouse.Button.middle

              if action == "press":
                self.mouse_controller.press(btn)
              else:
                self.mouse_controller.release(btn)
            else:
              if action == "press":
                self.key_controller.press(key_str)
              else:
                self.key_controller.release(key_str)
          except Exception:
            pass

      loop_count += 1

  def on_global_press(self, key):
    try:
      if hasattr(key, "name") and key.name == self.hotkey_name:
        self.toggle_action()
    except Exception:
      pass

  def start_hotkey_listener(self):
    listener = keyboard.Listener(on_press=self.on_global_press)
    listener.daemon = True
    listener.start()


if __name__ == "__main__":
  root = tk.Tk()
  app = AutoKeyMouseApp(root)
  root.mainloop()