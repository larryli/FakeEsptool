#!/usr/bin/env python3
"""
gui_read_log.py - Read FakeEsptool log content

Reads the RichEdit log control (ID 1001) and prints its full text.
"""

from pywinauto import Desktop
import win32gui
import win32con
import ctypes

d = Desktop(backend='win32')
w = d.window(class_name='FakeEsptoolClass')

print("Main window:", w.window_text())

# 找到 RichEdit 控件 (ID 1001)
hwnd = w.handle
edit_hwnd = win32gui.GetDlgItem(hwnd, 1001)
print("Edit hwnd:", edit_hwnd)

# 获取文本长度
length = win32gui.SendMessage(edit_hwnd, win32con.WM_GETTEXTLENGTH, 0, 0)
print(f"Text length: {length}")

# 获取文本
buf = ctypes.create_unicode_buffer(length + 1)
win32gui.SendMessage(edit_hwnd, win32con.WM_GETTEXT, length + 1, ctypes.addressof(buf))
print("Log content:")
print(buf.value)