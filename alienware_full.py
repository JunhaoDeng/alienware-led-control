#!/usr/bin/env python3
"""
Alienware 17 R5 / Dell G Series LED Controller (187c:0550, AW-ELC) 完整灯光控制
复刻 OpenRGB AlienwareController 协议:
  - 报告大小 33 字节 (含前导 0x00)
  - USER_ANIM(0x21) NEW -> 逐 zone SELECT_ZONES(0x23)+ADD_ACTION(0x24) -> FINISH_PLAY(0x21)
  - SET_COLOR 直接命令 0x27
设备有 14 个 zone (0..13), 由固件返回。
"""
import hid
import time
import sys

VENDOR = 0x187C
PRODUCT = 0x0550

CMD_REPORT       = 0x20
CMD_USER_ANIM    = 0x21
CMD_SELECT_ZONES = 0x23
CMD_ADD_ACTION   = 0x24
CMD_SET_COLOR    = 0x27

UA_NEW        = 0x0001
UA_FINISH_PLAY= 0x0003
UA_KEYBOARD   = 0x0000  # 设备类型 (OpenRGB 用 0)

MODE_COLOR    = 0x00
MODE_PULSE    = 0x01
MODE_MORPH    = 0x02
MODE_SPECTRUM = 0x03
MODE_RAINBOW  = 0x04
MODE_BREATHING= 0x05

TEMPO_MAX = 0xFA  # 250, OpenRGB ALIENWARE_TEMPO_MAX

# OpenRGB rainbow_colors[4][7]: 每行给一个 zone, 实现 zone 间色彩错位
RAINBOW_COLORS = [
    [0xFF0000, 0xFFA500, 0xFFFF00, 0x008000, 0x00BFFF, 0x0000FF, 0x800080],
    [0x800080, 0xFF0000, 0xFFA500, 0xFFFF00, 0x008000, 0x00BFFF, 0x0000FF],
    [0x0000FF, 0x800080, 0xFF0000, 0xFFA500, 0xFFFF00, 0x008000, 0x00BFFF],
    [0x00BFFF, 0x0000FF, 0x800080, 0xFF0000, 0xFFA500, 0xFFFF00, 0x008000],
]

REPORT_SIZE = 33  # 含前导 0x00


class Alienware:
    def __init__(self):
        # 按 VID:PID 动态查找设备, 不依赖固定的 /dev/hidrawX 节点名
        self.dev = hid.device()
        found = None
        for d in hid.enumerate(VENDOR, PRODUCT):
            # 选带功能报告的接口
            found = d
            break
        if not found:
            raise IOError("未找到 Alienware LED controller (187c:0550)")
        self.dev.open_path(found['path'])
        self.dev.set_nonblocking(0)
        self.num_zones = self._report_config()

    def _report_config(self):
        """读固件配置, 拿到 zone 数量"""
        buf = [0x00, 0x03, CMD_REPORT, 0x02] + [0] * (REPORT_SIZE - 4)
        self.dev.send_feature_report(bytes(buf))
        time.sleep(0.06)
        resp = self.dev.get_feature_report(0x03, REPORT_SIZE)
        # data[6] = zone 数 (OpenRGB: data[4]<<8|data[5]=platform_id, data[6]=zones)
        nz = resp[6] if len(resp) > 6 else 14
        return nz if nz > 0 else 14

    def _send(self, data, delay=0.06):
        pkt = list(data) + [0] * (REPORT_SIZE - len(data))
        pkt[0] = 0x00
        self.dev.send_feature_report(bytes(pkt))
        time.sleep(delay)

    def _user_anim(self, subcmd, anim=UA_KEYBOARD, dur=0):
        self._send([0x00, 0x03, CMD_USER_ANIM, subcmd >> 8, subcmd & 0xFF,
                    anim >> 8, anim & 0xFF, dur >> 8, dur & 0xFF], 1.0)

    def _select_zones(self, zones):
        n = len(zones)
        pkt = [0x00, 0x03, CMD_SELECT_ZONES, 0x01, n >> 8, n & 0xFF]
        pkt += zones
        self._send(pkt)

    def _add_action(self, mode, period, tempo, color):
        """单个动作的 ADD_ACTION 报告 (OpenRGB ModeAction, 单动作)"""
        r = (color >> 16) & 0xFF
        g = (color >> 8) & 0xFF
        b = color & 0xFF
        pkt = [0x00, 0x03, CMD_ADD_ACTION, mode, period >> 8, period & 0xFF,
               tempo >> 8, tempo & 0xFF, r, g, b]
        self._send(pkt)

    def _multi_action(self, modes, periods, tempos, colors):
        """多个动作分批下发, 每个 ADD_ACTION 报告最多 3 个动作 (OpenRGB MultiModeAction)"""
        n = len(modes)
        i = 0
        while i < n:
            chunk = min(3, n - i)
            pkt = [0x00, 0x03, CMD_ADD_ACTION]
            for j in range(chunk):
                idx = i + j
                r = (colors[idx] >> 16) & 0xFF
                g = (colors[idx] >> 8) & 0xFF
                b = colors[idx] & 0xFF
                pkt += [modes[idx], periods[idx] >> 8, periods[idx] & 0xFF,
                        tempos[idx] >> 8, tempos[idx] & 0xFF, r, g, b]
            self._send(pkt)
            i += chunk

    def _apply_morph_seq(self, zones, colors_per_zone, actions_per_zone):
        """
        逐 zone 应用 MORPH 动画序列 (复刻 OpenRGB UpdateMode)。
        colors_per_zone: dict/list, 每个 zone 一个颜色列表(长度=动作数)
        """
        for zi, z in enumerate(zones):
            self._select_zones([z])
            cols = colors_per_zone[zi] if isinstance(colors_per_zone, list) else colors_per_zone(zi)
            n = len(cols)
            modes = [MODE_MORPH] * n
            periods = [2000] * n
            tempos = [TEMPO_MAX] * n
            self._multi_action(modes, periods, tempos, cols)

    def set_static(self, color, zones=None):
        if zones is None:
            zones = list(range(self.num_zones))
        self._user_anim(UA_NEW)
        for z in zones:
            self._select_zones([z])
            self._add_action(MODE_COLOR, 2000, TEMPO_MAX, color)
        self._user_anim(UA_FINISH_PLAY)

    def set_breathing(self, color, zones=None, period=2000):
        if zones is None:
            zones = list(range(self.num_zones))
        # BREATHING: 每 zone 2 个 MORPH 动作: color -> 黑 (OpenRGB colors={zone.color,0})
        self._user_anim(UA_NEW)
        for z in zones:
            self._select_zones([z])
            self._multi_action([MODE_MORPH, MODE_MORPH],
                               [period, period], [TEMPO_MAX, TEMPO_MAX],
                               [color, 0x000000])
        self._user_anim(UA_FINISH_PLAY)

    def set_pulse(self, color, zones=None, period=2000):
        if zones is None:
            zones = list(range(self.num_zones))
        self._user_anim(UA_NEW)
        for z in zones:
            self._select_zones([z])
            self._add_action(MODE_PULSE, period, TEMPO_MAX, color)
        self._user_anim(UA_FINISH_PLAY)

    def set_rainbow(self, color=0, zones=None, period=2000):
        if zones is None:
            zones = list(range(self.num_zones))
        # RAINBOW: 每 zone 7 个 MORPH 动作, 颜色为基础7色环按 zone 序号循环右移 -> 空间连续彩虹波
        base = RAINBOW_COLORS[0]
        self._user_anim(UA_NEW)
        for zi, z in enumerate(zones):
            self._select_zones([z])
            # zone zi 的颜色序列 = base 右移 zi 位, 形成相邻 zone 连续过渡
            cols = [base[(c + zi) % 7] for c in range(7)]
            self._multi_action([MODE_MORPH] * 7, [period] * 7,
                               [TEMPO_MAX] * 7, cols)
        self._user_anim(UA_FINISH_PLAY)

    def set_spectrum(self, color=0, zones=None, period=2000):
        if zones is None:
            zones = list(range(self.num_zones))
        # SPECTRUM: 每 zone 7 个 MORPH 动作, 颜色固定用 rainbow_colors[0]
        self._user_anim(UA_NEW)
        for z in zones:
            self._select_zones([z])
            cols = [RAINBOW_COLORS[0][c] for c in range(7)]
            self._multi_action([MODE_MORPH] * 7, [period] * 7,
                               [TEMPO_MAX] * 7, cols)
        self._user_anim(UA_FINISH_PLAY)

    def set_color_direct(self, color, zones=None):
        """直接 SET_COLOR (0x27) - 即时但不一定持久"""
        if zones is None:
            zones = list(range(self.num_zones))
        n = len(zones)
        r = (color >> 16) & 0xFF
        g = (color >> 8) & 0xFF
        b = color & 0xFF
        pkt = [0x00, 0x03, CMD_SET_COLOR, r, g, b, n >> 8, n & 0xFF] + zones
        self._send(pkt)

    def close(self):
        self.dev.close()


def hex2int(h):
    h = h.lstrip('#')
    return int(h, 16)


def main():
    if len(sys.argv) < 2:
        print("用法: alienware_full.py <effect> [hexcolor] [zones逗号分隔,可选]")
        print("effect: static|breathing|pulse|rainbow|spectrum")
        print("例: alienware_full.py static FF0000")
        print("例: alienware_full.py rainbow")
        sys.exit(1)
    effect = sys.argv[1]
    color = hex2int(sys.argv[2]) if len(sys.argv) > 2 else 0xFFFFFF
    zones = None
    color_arg = sys.argv[2].upper() if len(sys.argv) > 2 else "RAINBOW"
    if len(sys.argv) > 3:
        zones = [int(x) for x in sys.argv[3].split(',')]
    aw = Alienware()
    print(f"设备 zone 数: {aw.num_zones}")
    fn = getattr(aw, f"set_{effect}", None)
    if not fn:
        print("未知效果:", effect); aw.close(); sys.exit(1)
    fn(color, zones)
    print(f"已应用 {effect} #{color_arg} 到 zone {zones or '全部'}")
    aw.close()


if __name__ == "__main__":
    main()
