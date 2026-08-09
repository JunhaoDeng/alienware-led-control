# Alienware 17 R5 / Dell G Series LED 灯光控制器

基于 Python + HID 的 Alienware 灯光控制工具，复刻 OpenRGB 对 **AW-ELC (187c:0550)** 设备的全部 14 zone 控制协议。支持命令行脚本与图形界面（GUI）。

## 设备支持

- 设备：`Alienware 17 R5`（AW-ELC 控制器，USB `187c:0550`）
- 接口：HID（`/dev/hidraw*`），通过 `python3-hid` 发送 feature report
- 全部 **14 个 zone** 均可独立控制

## 物理 zone 映射（实测）

| Zone | 物理位置 | GUI 分组 |
|------|----------|----------|
| 0    | 屏幕背面 Logo | Logo / 指示灯 |
| 1    | 屏幕正面 Logo | Logo / 指示灯 |
| 2    | 触控板灯 | Logo / 指示灯 |
| 3    | 开关键 | Logo / 指示灯 |
| 4    | 数字键盘 (Numpad) | 键盘 |
| 5    | 主区右 | 键盘 |
| 6    | 主区中 | 键盘 |
| 7    | 主区左 | 键盘 |
| 8-9  | 键盘灯带 | 灯带 |
| 10-11| 屏幕灯带 | 灯带 |
| 12-13| 最左侧功能键 | 键盘 |

> 注：固件上电默认显示红色（主机命令叠加在其上）。这是芯片默认底色，软件无法消除。

## 安装依赖

```bash
pip3 install hid
# 或 Debian/Ubuntu:
sudo apt install python3-hid
# GUI 需要 Tk:
sudo apt install python3-tk
```

## 权限（udev）

设备需要 HID 访问权限。创建 `/etc/udev/rules.d/99-alienware-hidraw.rules`：

```
SUBSYSTEM=="hidraw", ATTRS{idVendor}=="187c", ATTRS{idProduct}=="0550", MODE="0666", GROUP="plugdev", TAG+="uaccess"
```

然后：

```bash
sudo udevadm control --reload
sudo udevadm trigger
```

> 若 `hidraw` 节点消失（接口被 `usbfs` 抢占），需将 `1-4:1.0`（实际总线设备号可能不同）从 `usbfs` 解绑、绑到 `usbhid`：
> ```bash
> echo "1-4:1.0" | sudo tee /sys/bus/usb/drivers/usbfs/unbind
> echo "1-4:1.0" | sudo tee /sys/bus/usb/drivers/usbhid/bind
> ```

## 命令行使用（alienware_full.py）

```python
import alienware_full as awc

d = awc.Alienware()

# 静态色
d.set_static(0xFF0000, [4, 5, 6, 7])      # 数字键盘+主区 红色

# 呼吸
d.set_breathing(0x00FF00, list(range(14)))

# 脉冲
d.set_pulse(0x0000FF, [0, 1])

# 彩虹波（相邻 zone 连续过渡）
d.set_rainbow(0, list(range(14)))

# 光谱（全 zone 同步循环）
d.set_spectrum(0, list(range(14)))

# 关闭（全黑）
d.set_static(0x000000, list(range(14)))

d.close()
```

可用效果：`set_static` / `set_breathing` / `set_pulse` / `set_rainbow` / `set_spectrum`。

## 图形界面（alienware-gui.py）

```bash
cd alienware-led
python3 alienware-gui.py
```

界面分组（父子联动，勾选父项 = 勾选其全部子项）：

- **▸ 键盘**：主区右 / 主区中 / 主区左 / 数字键盘 / 功能键
- **▸ 灯带**：屏幕灯带 / 键盘灯带
- **▸ Logo / 指示灯**：背面 Logo / 正面 Logo / 开关键
- **▸ 触控板灯**：触控板（独立分组）

选择颜色（RGB 滑块或取色器），调节「速率」滑块（1.0 慢 ~ 10.0 快），点击效果按钮即可应用。
速率控制动画效果（呼吸 / 脉冲 / 彩虹波 / 光谱）的播放速度。

## 文件说明

- `alienware_full.py` — 底层控制库（HID 通信、OpenRGB 协议复刻、全部效果方法）
- `alienware-gui.py` — Tkinter 图形界面，import `alienware_full`

## 协议说明

复刻自 OpenRGB `Controllers/AlienwareController`。核心为 USER_ANIM 序列：
`NEW_ANIMATION → SELECT_ZONES → ADD_ACTION(MODE_COLOR/MODE_MORPH/MODE_PULSE) → FINISH_PLAY`。
彩虹/光谱/呼吸均使用 `MODE_MORPH`(0x02) + 多动作序列实现。
