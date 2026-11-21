#!/usr/bin/env python3
"""
verify_all_chips.py - Verify all ESP chip types with FakeEsptool and esptool.py

Builds FakeEsptool for each chip type, connects the GUI to a virtual
serial port, and runs esptool flash_id to confirm the stub handshake.
"""
import subprocess
import time
import sys
import os
import re

# Chip types to test (name, fesp_chip_type enum value, esptool chip name)
CHIPS = [
    ("ESP8266", "FESP_CHIP_ESP8266", "esp8266"),
    ("ESP32", "FESP_CHIP_ESP32", "esp32"),
    ("ESP32-S2", "FESP_CHIP_ESP32S2", "esp32s2"),
    ("ESP32-S3", "FESP_CHIP_ESP32S3", "esp32s3"),
    ("ESP32-C2", "FESP_CHIP_ESP32C2", "esp32c2"),
    ("ESP32-C3", "FESP_CHIP_ESP32C3", "esp32c3"),
    ("ESP32-C6", "FESP_CHIP_ESP32C6", "esp32c6"),
]

FAKE_ESPTOOL_EXE = r"d:/larryli/FakeEsptool/build/Release/FakeEsptool.exe"
ESPTOOL_PY = r"d:/larryli/FakeEsptool/esptool/esptool.py"
PYTHON_EXE = r"C:\Program Files\Python314\python.exe"
SERIAL_PY = r"d:/larryli/FakeEsptool/tools/gui/gui_connect_serial.py"
MAIN_C = r"d:/larryli/FakeEsptool/src/main.c"
VSVARS = r"C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools\VC\Auxiliary\Build\vcvars64.bat"
CMAKE = r"C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe"

def run_cmd(cmd, cwd=None, shell=False, timeout=120):
    """Run command and return (success, output)"""
    try:
        result = subprocess.run(cmd, cwd=cwd, shell=shell, capture_output=True, text=True, timeout=timeout, encoding='utf-8', errors='replace')
        return result.returncode == 0, result.stdout + result.stderr
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT"
    except Exception as e:
        return False, str(e)

def kill_fake_esptool():
    """Kill any running FakeEsptool process"""
    run_cmd(["taskkill", "/F", "/IM", "FakeEsptool.exe"], shell=False)

def build_project():
    """Build FakeEsptool"""
    cmd = f'"{VSVARS}" && "{CMAKE}" --build build --config Release -j'
    print(f"Building...")
    success, output = run_cmd(cmd, shell=True, timeout=180)
    if not success:
        print(f"Build failed:\n{output}")
    return success

def modify_default_chip(chip_enum):
    """Modify main.c to set default chip type"""
    with open(MAIN_C, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Match any FESP_CHIP_* type in the fesp_chip_init call
    pattern = r'fesp_chip_init\(&g_chip, FESP_CHIP_[A-Z0-9]+\)'
    new_content = re.sub(pattern, f'fesp_chip_init(&g_chip, {chip_enum})', content)
    
    if new_content == content:
        print(f"ERROR: Could not find default chip line in main.c")
        return False
    
    with open(MAIN_C, 'w', encoding='utf-8') as f:
        f.write(new_content)
    
    print(f"Modified main.c: default chip = {chip_enum}")
    return True

def start_fake_esptool():
    """Start FakeEsptool GUI"""
    kill_fake_esptool()
    time.sleep(1)
    
    # Start in background
    proc = subprocess.Popen([FAKE_ESPTOOL_EXE], 
                           creationflags=subprocess.CREATE_NEW_CONSOLE)
    time.sleep(3)  # Wait for GUI to start
    return proc

def connect_serial():
    """Connect to virtual serial port"""
    success, output = run_cmd([PYTHON_EXE, SERIAL_PY], timeout=30)
    if not success:
        print(f"Serial connect failed:\n{output}")
    return success

def test_esptool_chip(chip_name):
    """Test esptool flash_id for given chip"""
    cmd = [PYTHON_EXE, ESPTOOL_PY, "--port", "COM9", "--baud", "115200", "flash_id"]
    print(f"Testing {chip_name} with esptool...")
    success, output = run_cmd(cmd, timeout=60)
    
    if success:
        # Check for expected output
        if "Connected to" in output and "Stub flasher running" in output:
            print(f"  PASS {chip_name}: stub burn successful")
            # Extract flash info
            for line in output.split('\n'):
                if 'Manufacturer' in line or 'Device' in line or 'Detected flash' in line:
                    print(f"    {line.strip()}")
            return True
        elif "Connected to" in output:
            print(f"  WARN {chip_name}: connected but stub may have failed")
            return False
        else:
            print(f"  FAIL {chip_name}: unexpected output")
            print(f"  Output: {output[:500]}")
            return False
    else:
        print(f"  FAIL {chip_name}: esptool failed")
        print(f"  Output: {output[:500]}")
        return False

def main():
    print("=" * 60)
    print("FakeEsptool Multi-Chip Stub Burn Test")
    print("=" * 60)
    
    # Check files exist
    for path in [FAKE_ESPTOOL_EXE, ESPTOOL_PY, MAIN_C]:
        if not os.path.exists(path):
            print(f"ERROR: Not found: {path}")
            return 1
    
    results = {}
    
    for chip_display, chip_enum, esptool_name in CHIPS:
        print(f"\n{'='*60}")
        print(f"Testing {chip_display} ({chip_enum})")
        print(f"{'='*60}")
        
        # 1. Modify default chip
        if not modify_default_chip(chip_enum):
            results[chip_display] = "FAIL: modify main.c"
            continue
        
        # 2. Build
        if not build_project():
            results[chip_display] = "FAIL: build"
            continue
        
        # 3. Start FakeEsptool
        proc = start_fake_esptool()
        
        # 4. Connect serial
        if not connect_serial():
            results[chip_display] = "FAIL: serial connect"
            proc.terminate()
            continue
        
        # 5. Test with esptool
        success = test_esptool_chip(chip_display)
        results[chip_display] = "PASS" if success else "FAIL: esptool"
        
        # 6. Cleanup
        proc.terminate()
        kill_fake_esptool()
        time.sleep(1)
    
    # Restore default (ESP32)
    modify_default_chip("FESP_CHIP_ESP32")
    build_project()
    
    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    for chip, result in results.items():
        status = "PASS" if result == "PASS" else "FAIL"
        print(f"  {status} {chip}: {result}")
    
    passed = sum(1 for r in results.values() if r == "PASS")
    total = len(results)
    print(f"\nTotal: {passed}/{total} passed")
    
    return 0 if passed == total else 1

if __name__ == "__main__":
    sys.exit(main())