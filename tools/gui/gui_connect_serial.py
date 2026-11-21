#!/usr/bin/env python3
"""
gui_connect_serial.py - Connect FakeEsptool to a virtual serial port

Sends the menu command to open the port selection dialog, picks COM10
(the device end of the com0com pair), and confirms.
"""

from pywinauto import Desktop
import time
import win32gui
import win32con
import ctypes

d = Desktop(backend='win32')
w = d.window(class_name='FakeEsptoolClass')

print("Main window:", w.window_text())

hwnd = w.handle
print("Window handle:", hwnd)

# 发送 WM_COMMAND 消息触发 IDM_CONNECT
win32gui.PostMessage(hwnd, win32con.WM_COMMAND, 2005, 0)
print("Sent IDM_CONNECT (2005)")

# 等待端口选择对话框出现
time.sleep(1)

# 查找端口选择对话框 (标题: 选择端口)
port_dlg_hwnd = None
def enum_windows_callback(hwnd, results):
    if win32gui.GetClassName(hwnd) == '#32770':
        title = win32gui.GetWindowText(hwnd)
        if '选择端口' in title:
            results.append(hwnd)
    return True

results = []
win32gui.EnumWindows(enum_windows_callback, results)
if results:
    port_dlg_hwnd = results[0]
    print("Found port dialog hwnd:", port_dlg_hwnd)
    
    # 找到 ComboBox (IDC_PORT_COMBO = 3002)
    combo_hwnd = win32gui.GetDlgItem(port_dlg_hwnd, 3002)
    print("Combo hwnd:", combo_hwnd)
    
    # 获取所有端口
    count = win32gui.SendMessage(combo_hwnd, win32con.CB_GETCOUNT, 0, 0)
    print(f"Port count: {count}")
    
    com10_idx = -1
    for i in range(count):
        length = win32gui.SendMessage(combo_hwnd, win32con.CB_GETLBTEXTLEN, i, 0)
        # 分配 buffer
        buf = ctypes.create_unicode_buffer(length + 1)
        win32gui.SendMessage(combo_hwnd, win32con.CB_GETLBTEXT, i, ctypes.addressof(buf))
        text = buf.value
        port_idx = win32gui.SendMessage(combo_hwnd, win32con.CB_GETITEMDATA, i, 0)
        print(f"  [{i}] {text!r} -> portIdx={port_idx}")
        
        if 'COM10' in text:
            com10_idx = i
            break
    
    if com10_idx >= 0:
        win32gui.SendMessage(combo_hwnd, win32con.CB_SETCURSEL, com10_idx, 0)
        print(f"Selected COM10 at index {com10_idx}")
        
        # 点击 OK 按钮 (IDOK = 1)
        win32gui.PostMessage(port_dlg_hwnd, win32con.WM_COMMAND, 1, 0)  # IDOK
        print("Sent IDOK")
    else:
        print("COM10 not found in list!")
else:
    print("Port dialog not found!")

print("Done")