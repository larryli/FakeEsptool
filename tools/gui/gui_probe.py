#!/usr/bin/env python3
"""
gui_probe.py - Probe FakeEsptool GUI structure

Enumerates the main window's children and descendants to map the UI
control tree (class, text, control id). Read-only; no side effects.
"""

from pywinauto import Desktop

d = Desktop(backend='win32')
w = d.window(class_name='FakeEsptoolClass')
print("Window:", w.window_text())
print("Class:", w.class_name())
print("Exists:", w.exists())

# Try to get menu
try:
    menu = w.menu()
    print("Menu:", menu)
except Exception as e:
    print("Menu error:", e)

# Try children
try:
    children = w.children()
    print("Children count:", len(children))
    for c in children:
        print(f"  {c.window_text()!r} | {c.class_name()} | id={c.control_id()}")
except Exception as e:
    print("Children error:", e)

# Try descendants
try:
    desc = w.descendants()
    print("Descendants count:", len(desc))
    for c in desc:
        print(f"  {c.window_text()!r} | {c.class_name()} | id={c.control_id()}")
except Exception as e:
    print("Descendants error:", e)