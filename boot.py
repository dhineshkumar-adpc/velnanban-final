"""Launch: ஒரே ஒரு app மட்டும் ஓடும். ஓடினால் அதை முன்னால் கொண்டுவா; சிக்கியிருந்தால் மூடிட்டு புதிதாக திற. (stdlib மட்டும்)"""
import json, os, sys, time, urllib.request
from pathlib import Path

PORT = 8756
DIR = Path(os.environ.get("APPDATA", Path.home())) / "VelNanban"
STATE = DIR / "instance.json"      # ஓடும் app: pid, exe, port, ready
LOG = DIR / "crash.log"
MUTEX = "VelNanbanSingle"
_root = _mutex = None
_info = {}


def _kernel():
    import ctypes
    from ctypes import wintypes as W
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateMutexW.restype = k.OpenProcess.restype = W.HANDLE
    k.CreateMutexW.argtypes = [ctypes.c_void_p, W.BOOL, W.LPCWSTR]
    k.OpenProcess.argtypes = [W.DWORD, W.BOOL, W.DWORD]
    k.CloseHandle.argtypes = [W.HANDLE]
    k.TerminateProcess.argtypes = [W.HANDLE, W.UINT]
    k.WaitForSingleObject.argtypes = [W.HANDLE, W.DWORD]
    k.QueryFullProcessImageNameW.argtypes = [W.HANDLE, W.DWORD, W.LPWSTR, ctypes.POINTER(W.DWORD)]
    return k


def _image(k, handle):
    import ctypes
    from ctypes import wintypes as W
    buf, size = ctypes.create_unicode_buffer(1024), W.DWORD(1024)
    return buf.value.lower() if k.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)) else ""


def acquire():
    """இந்த process தான் ஒரே app என்றால் True."""
    global _mutex
    import ctypes
    k = _kernel()
    handle = k.CreateMutexW(None, False, MUTEX)
    if ctypes.get_last_error() == 183:          # ஏற்கனவே ஓடுகிறது
        k.CloseHandle(handle)
        return False
    _mutex = handle
    return True


def release():
    """மூடத் தொடங்கியதும் விடு: அடுத்த click புதிய app-ஐ திறக்கும்."""
    global _mutex
    if _mutex:
        _kernel().CloseHandle(_mutex)
        _mutex = None


def publish(**changes):
    _info.update(changes)
    try:
        DIR.mkdir(parents=True, exist_ok=True)
        tmp = STATE.with_suffix(".tmp")
        tmp.write_text(json.dumps(_info), encoding="utf-8")
        os.replace(tmp, STATE)
    except OSError:
        pass


def running():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def wake(port):
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))     # proxy வழியாக போகாதே
        opener.open(f"http://127.0.0.1:{port}/api/wake", timeout=3).close()
        return True
    except Exception:
        return False


def kill(info):
    """பதில் சொல்லாத பழைய app-ஐ மூடு. அதே exe தானா என்று பார்த்த பிறகே."""
    k = _kernel()
    handle = k.OpenProcess(0x0001 | 0x1000 | 0x100000, False, int(info.get("pid", 0)))
    if not handle:
        return
    try:
        if info.get("exe") and _image(k, handle) == info["exe"]:
            k.TerminateProcess(handle, 0)
            k.WaitForSingleObject(handle, 5000)
    finally:
        k.CloseHandle(handle)


def message(text):
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text, "வேல் நண்பன்", 0x40030)


def takeover():
    """ஏற்கனவே ஓடும் app. True = அது போய்விட்டது, நாம் திறக்கலாம்."""
    import ctypes
    ctypes.windll.user32.AllowSetForegroundWindow(-1)     # பழைய window முன்னால் வர அனுமதி
    end = time.monotonic() + 20
    while time.monotonic() < end:
        if acquire():                                     # பழையது இதற்குள் மூடிவிட்டது
            return True
        if wake(running().get("port", PORT)):
            return False
        time.sleep(0.5)
    info = running()
    if not info.get("ready") and time.time() - info.get("born", 0) < 90:
        return False                                      # இன்னும் திறந்துகொண்டிருக்கிறது
    kill(info)
    for _ in range(10):
        if acquire():
            return True
        time.sleep(0.5)
    message("பழைய app சிக்கியிருக்கு. Task Manager-ல VelNanban (அல்லது pythonw) End task பண்ணிட்டு மறுபடி திற.")
    return False


def start():
    global _root
    if sys.platform != "win32" or "--demo" in sys.argv:
        return
    if not acquire():
        if "--startup" in sys.argv or not takeover():
            sys.exit(0)
    k = _kernel()
    me = k.OpenProcess(0x1000, False, os.getpid())
    publish(pid=os.getpid(), exe=_image(k, me), port=PORT, ready=False, born=time.time())
    k.CloseHandle(me)
    if "--startup" in sys.argv:
        return
    try:
        import tkinter as tk
        _root = tk.Tk()
        _root.overrideredirect(True)
        _root.attributes("-topmost", True)
        w, h = 320, 110
        _root.geometry(f"{w}x{h}+{(_root.winfo_screenwidth() - w) // 2}+{(_root.winfo_screenheight() - h) // 2}")
        _root.configure(bg="#111628", highlightbackground="#f5b81f", highlightthickness=2)
        tk.Label(_root, text="வேல் நண்பன்", font=("Nirmala UI", 18, "bold"), fg="#f5b81f", bg="#111628").pack(pady=(18, 4))
        tk.Label(_root, text="திறக்கிறது... கொஞ்சம் பொறு", font=("Nirmala UI", 11), fg="white", bg="#111628").pack()
        _root.update()
    except Exception:
        _root = None


def done():
    global _root
    if _root:
        _root.destroy()
        _root = None
