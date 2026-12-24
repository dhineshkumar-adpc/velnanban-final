"""Launch: click பண்ணதும் "திறக்கிறது" காட்டு; ஏற்கனவே ஓடினால் அதையே முன்னால் கொண்டுவா. (stdlib மட்டும்)"""
import sys, time, urllib.request

PORT = 8756
_root = None


def start():
    global _root
    if sys.platform != "win32" or "--demo" in sys.argv:
        return
    import ctypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW(None, False, "VelNanbanSingle")          # process முடியும் வரை இருக்கும்
    if ctypes.get_last_error() == 183:                           # ஏற்கனவே ஓடுகிறது
        if "--startup" not in sys.argv:
            ctypes.windll.user32.AllowSetForegroundWindow(-1)    # பழைய window முன்னால் வர அனுமதி
            for _ in range(20):
                try:
                    urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/wake", timeout=2)
                    break
                except Exception:
                    time.sleep(1)
        sys.exit(0)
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
