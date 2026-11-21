#!/usr/bin/env python3
"""
gui_check_status.py - Check FakeEsptool connection status

Reads the status bar parts to report the active chip, connected port,
and baud rate.
"""

from pywinauto import Desktop
import win32gui
import win32con
import ctypes

d = Desktop(backend='win32')
w = d.window(class_name='FakeEsptoolClass')

print('Title:', w.window_text())

hwnd = w.handle
status = win32gui.GetDlgItem(hwnd, 1003)
print('Status bar hwnd:', status)

# 获取状态栏文本
for i in range(6):
    length = win32gui.SendMessage(status, 0x040B, i, 0)  # SB_GETTEXTLENGTHW
    buf = ctypes.create_unicode_buffer(length + 1)
    win32gui.SendMessage(status, 0x040C, i, ctypes.addressof(buf))  # SB_GETTEXTW
    print(f'  Part {i}: {buf.value!r}')