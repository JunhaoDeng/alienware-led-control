#!/usr/bin/env python3
"""Alienware 17 R5 / Dell G Series LED Controller 灯光控制 GUI
基于 alienware_full.py (复刻 OpenRGB 协议, 控制全部 14 个 zone)
"""
import os
import sys
import tkinter as tk
from tkinter import ttk, messagebox, colorchooser

# 导入底层控制 (alienware_full.py 与本文件同目录)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import alienware_full as awc

NUM_ZONES = 14  # 由固件返回, 启动时动态获取


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Alienware 灯光控制")
        self.resizable(False, False)
        self.status = tk.StringVar(value="正在初始化设备...")

        try:
            self.dev = awc.Alienware()
            self.num_zones = self.dev.num_zones
            self.status.set(f"设备就绪, zone 数: {self.num_zones}")
        except Exception as e:
            self.num_zones = NUM_ZONES
            self.dev = None
            self.status.set(f"⚠ 设备未找到: {e} (重插设备或重启程序)")

        # ---- 灯组选择 (父子分组, 父项 = 勾选其全部子项) ----
        f0 = ttk.LabelFrame(self, text="灯组", padding=6)
        f0.grid(row=0, column=0, padx=8, pady=6, sticky="ew")

        # 变量 (默认全部不选中)
        self.chk_kbd = tk.BooleanVar(value=False)       # 键盘(父)
        self.chk_numpad = tk.BooleanVar(value=False)
        self.chk_main_r = tk.BooleanVar(value=False)
        self.chk_main_m = tk.BooleanVar(value=False)
        self.chk_main_l = tk.BooleanVar(value=False)
        self.chk_fn = tk.BooleanVar(value=False)
        self.chk_ring = tk.BooleanVar(value=False)       # 灯带(父)
        self.chk_ring_screen = tk.BooleanVar(value=False)
        self.chk_ring_kbd = tk.BooleanVar(value=False)
        self.chk_logo = tk.BooleanVar(value=False)       # Logo(父)
        self.chk_logo_back = tk.BooleanVar(value=False)
        self.chk_logo_front = tk.BooleanVar(value=False)
        self.chk_power = tk.BooleanVar(value=False)
        self.chk_touchpad = tk.BooleanVar(value=False)    # 触控板(独立父)
        self.chk_zone2 = tk.BooleanVar(value=False)

        # 通用: 父项 + 缩进子项容器
        def _group(self_, row, parent_var, parent_text, children, child_texts):
            cb = ttk.Checkbutton(f0, text="▾ " + parent_text, variable=parent_var,
                                 command=lambda: self._sync_parent(parent_var, children))
            cb.grid(row=row, column=0, sticky="w", padx=(0, 0))
            sub = ttk.Frame(f0, padding=(22, 0, 0, 0))   # 左缩进 22px
            sub.grid(row=row + 1, column=0, sticky="w")
            for i, (cv, txt) in enumerate(zip(children, child_texts)):
                ttk.Checkbutton(sub, text="└ " + txt, variable=cv,
                                command=lambda p=parent_var, c=children:
                                self._sync_children_to_parent(p, c)).grid(
                    row=i, column=0, sticky="w")
            return row + 2

        # 键盘(父)
        self.kbd_children = [self.chk_numpad, self.chk_main_r, self.chk_main_m,
                             self.chk_main_l, self.chk_fn]
        r = _group(self, 0, self.chk_kbd, "键盘 (数字键盘/主区/功能键)",
                   self.kbd_children,
                   ["主区右 (zone 5)", "主区中 (zone 6)", "主区左 (zone 7)",
                    "数字键盘 (zone 4)", "最左侧功能键 (zone 12-13)"])

        # 灯带(父)
        self.ring_children = [self.chk_ring_screen, self.chk_ring_kbd]
        r = _group(self, r, self.chk_ring, "灯带 (屏幕/键盘)",
                   self.ring_children,
                   ["屏幕灯带 (zone 10-11)", "键盘灯带 (zone 8-9)"])

        # Logo(父)
        self.logo_children = [self.chk_logo_back, self.chk_logo_front,
                              self.chk_power]
        r = _group(self, r, self.chk_logo, "Logo / 指示灯",
                   self.logo_children,
                   ["背面 Logo (zone 0)", "正面 Logo (zone 1)",
                    "开关键 (zone 3)"])

        # 触控板(独立父组)
        self.tp_children = [self.chk_zone2]
        r = _group(self, r, self.chk_touchpad, "触控板灯",
                   self.tp_children, ["触控板 (zone 2)"])

        ttk.Button(f0, text="全部选中", command=self._select_all).grid(row=r, column=0, pady=4)
        r += 1
        ttk.Button(f0, text="全部取消", command=self._clear_all).grid(row=r, column=0, pady=4)

        # ---- 颜色 ----
        f1 = ttk.LabelFrame(self, text="颜色", padding=6)
        f1.grid(row=1, column=0, padx=8, pady=6, sticky="ew")
        self.r = tk.IntVar(value=255); self.g = tk.IntVar(value=20); self.b = tk.IntVar(value=147)
        for i, (lab, var) in enumerate([("R", self.r), ("G", self.g), ("B", self.b)]):
            ttk.Label(f1, text=lab).grid(row=0, column=i*2, padx=2)
            ttk.Scale(f1, from_=0, to=255, variable=var, orient="horizontal", length=55,
                      command=self.update_preview).grid(row=0, column=i*2+1, padx=2)
        self.preview = tk.Canvas(f1, width=120, height=28, bd=1, relief="sunken")
        self.preview.grid(row=1, column=0, columnspan=6, pady=4)
        ttk.Button(f1, text="取色器", command=self.pick_color).grid(row=2, column=0, columnspan=6)
        self.update_preview()

        # ---- 效果 ----
        f2 = ttk.LabelFrame(self, text="效果", padding=6)
        f2.grid(row=2, column=0, padx=8, pady=6, sticky="ew")

        # 效果按钮: 整齐 3 列 × 2 行网格
        effects = [("静态", "static"), ("呼吸", "breathing"), ("脉冲", "pulse"),
                   ("彩虹波", "rainbow"), ("光谱", "spectrum"), ("关闭", "off")]
        for i, (lab, ef) in enumerate(effects):
            rr, cc = divmod(i, 3)
            ttk.Button(f2, text=lab, width=10,
                       command=lambda e=ef: self.apply(e)).grid(
                row=rr, column=cc, padx=6, pady=4, sticky="ew")
        for c in range(3):
            f2.columnconfigure(c, weight=1)

        # 速率滑块 (1.0=慢 ~ 10.0=快, 一位小数), 单独一行
        ttk.Label(f2, text="速率").grid(row=2, column=0, padx=(0, 4), pady=(6, 0), sticky="w")
        self.speed = tk.DoubleVar(value=5.0)
        self._speed_label = tk.StringVar(value="5.0")
        self.speed.trace_add("write", lambda *_: self._speed_label.set(f"{self.speed.get():.1f}"))
        ttk.Scale(f2, from_=1.0, to=10.0, variable=self.speed, orient="horizontal",
                  length=160).grid(row=2, column=1, padx=4, pady=(6, 0), sticky="ew")
        ttk.Label(f2, textvariable=self._speed_label).grid(row=2, column=2, padx=4, pady=(6, 0))

        # 速率适用范围说明
        ttk.Label(f2, text="速率仅对以下效果生效: 呼吸、脉冲、彩虹波、光谱",
                  font=("TkDefaultFont", 8), foreground="#666666").grid(
            row=3, column=0, columnspan=3, pady=(2, 0), sticky="w")

        # ---- 预设 ----
        f3 = ttk.LabelFrame(self, text="快捷预设", padding=6)
        f3.grid(row=3, column=0, padx=8, pady=6, sticky="ew")
        presets = [("红", "FF0000"), ("绿", "00FF00"), ("蓝", "0000FF"),
                   ("紫", "8000FF"), ("青", "00FFFF"), ("白", "FFFFFF")]
        for i, (lab, hexv) in enumerate(presets):
            ttk.Button(f3, text=lab, command=lambda h=hexv: self.apply("static", h)).grid(
                row=0, column=i, padx=3, pady=2)

        # ---- 状态栏 ----
        ttk.Label(self, textvariable=self.status, relief="sunken", anchor="w").grid(
            row=4, column=0, padx=8, pady=6, sticky="ew")

    def update_preview(self, *a):
        self.preview.config(bg=f"#{self.r.get():02X}{self.g.get():02X}{self.b.get():02X}")

    def pick_color(self):
        c = colorchooser.askcolor()
        if c[0]:
            R, G, B = (int(x) for x in c[0])
            self.r.set(R); self.g.set(G); self.b.set(B)
            self.update_preview()

    # 基于实测的 Alienware 17 R5 AW-ELC zone 物理映射
    # 注: zone 2 实测不亮(无效槽); 红色为固件默认底色, 主机命令叠加显示
    ZONE_LOGO_BACK = [0]                   # 0    屏幕背面 Logo
    ZONE_LOGO_FRONT = [1]                  # 1    屏幕正面 Logo
    ZONE_POWER     = [3]                   # 3    开关键
    ZONE_TOUCHPAD  = [2]                   # 2    触控板灯
    ZONE_NUMPAD    = [4]                   # 4    数字键盘 (Numpad)
    ZONE_MAIN_R    = [5]                   # 5    主区右
    ZONE_MAIN_M    = [6]                   # 6    主区中
    ZONE_MAIN_L    = [7]                   # 7    主区左
    ZONE_FN        = [12, 13]              # 12-13 最左侧功能键
    ZONE_RING_SCREEN = [10, 11]           # 10-11 屏幕灯带
    ZONE_RING_KBD    = [8, 9]             # 8-9  键盘灯带

    def _zones_for(self):
        """按实测物理映射返回勾选灯组对应的 zone 列表"""
        z = []
        if self.chk_logo_back.get() or self.chk_logo.get():
            z += self.ZONE_LOGO_BACK
        if self.chk_logo_front.get() or self.chk_logo.get():
            z += self.ZONE_LOGO_FRONT
        if self.chk_power.get() or self.chk_logo.get():
            z += self.ZONE_POWER
        if self.chk_zone2.get() or self.chk_touchpad.get():
            z += self.ZONE_TOUCHPAD
        if self.chk_numpad.get() or self.chk_kbd.get():
            z += self.ZONE_NUMPAD
        if self.chk_main_r.get() or self.chk_kbd.get():
            z += self.ZONE_MAIN_R
        if self.chk_main_l.get() or self.chk_kbd.get():
            z += self.ZONE_MAIN_L
        if self.chk_main_m.get() or self.chk_kbd.get():
            z += self.ZONE_MAIN_M
        if self.chk_fn.get() or self.chk_kbd.get():
            z += self.ZONE_FN
        if self.chk_ring_screen.get() or self.chk_ring.get():
            z += self.ZONE_RING_SCREEN
        if self.chk_ring_kbd.get() or self.chk_ring.get():
            z += self.ZONE_RING_KBD
        if not z:
            return []   # 全不选 -> 空, 不操作任何灯组
        # 去重
        return list(dict.fromkeys(z))

    # ---- 父子勾选联动 ----
    def _sync_parent(self, parent, children):
        """父项变化 -> 所有子项跟随"""
        val = parent.get()
        for c in children:
            c.set(val)

    def _sync_children_to_parent(self, parent, children):
        """以子项状态校正父项: 全部子项勾选->父勾选, 否则父不勾"""
        parent.set(all(c.get() for c in children))

    def _select_all(self):
        for v in (self.chk_kbd, self.chk_numpad, self.chk_main_r, self.chk_main_m,
                  self.chk_main_l, self.chk_fn, self.chk_ring, self.chk_ring_screen,
                  self.chk_ring_kbd, self.chk_logo, self.chk_logo_back,
                  self.chk_logo_front, self.chk_power, self.chk_touchpad, self.chk_zone2):
            v.set(True)

    def _clear_all(self):
        for v in (self.chk_kbd, self.chk_numpad, self.chk_main_r, self.chk_main_m,
                  self.chk_main_l, self.chk_fn, self.chk_ring, self.chk_ring_screen,
                  self.chk_ring_kbd, self.chk_logo, self.chk_logo_back,
                  self.chk_logo_front, self.chk_power, self.chk_touchpad, self.chk_zone2):
            v.set(False)

    def apply(self, effect, hexcolor=None):
        if self.dev is None:
            self.status.set("⚠ 设备未连接, 请重插后重启程序")
            return
        color = awc.hex2int(hexcolor) if hexcolor else awc.hex2int(
            f"{self.r.get():02X}{self.g.get():02X}{self.b.get():02X}")
        zones = self._zones_for()
        if not zones:
            self.status.set("请先勾选至少一个灯组")
            return
        try:
            if effect == "off":
                # 关闭 = 全黑
                self.dev.set_static(0x000000, zones)
                self.status.set("已关闭选中灯组")
                return
            fn = getattr(self.dev, f"set_{effect}", None)
            if not fn:
                self.status.set(f"未知效果: {effect}")
                return
            # 速率 -> period: speed 1.0(慢)~10.0(快) 映射到 10000ms~200ms
            spd = self.speed.get()
            period = int(max(200, (11 - spd) * 1000))
            if effect in ("breathing", "pulse", "rainbow", "spectrum"):
                fn(color, zones, period=period)
            else:
                fn(color, zones)
            label = hexcolor.upper() if hexcolor else f"#{self.r.get():02X}{self.g.get():02X}{self.b.get():02X}"
            self.status.set(f"✔ 已应用 {effect} {label} 到 {len(zones)} 个 zone")
        except Exception as e:
            self.status.set(f"✘ 失败: {e}")


if __name__ == "__main__":
    App().mainloop()
