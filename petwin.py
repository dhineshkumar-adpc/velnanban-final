"""Desktop pet: native Windows window (WebView இல்லை). KEY நிற pixel கண்ணுக்குத் தெரியாது, அதனால் box இல்லை."""
import math, threading, time


def create(core, on_open, on_touch):
    """GUI thread-ல் அழைக்க வேண்டும். visible(True/False) function திருப்பித் தரும்."""
    import clr
    clr.AddReference("System.Drawing")
    clr.AddReference("System.Windows.Forms")
    from System import Action
    from System.Drawing import (Bitmap, Color, Font, FontStyle, Graphics, GraphicsUnit, Pen, Point, PointF,
                                RectangleF, Size, SolidBrush, StringFormat, StringAlignment, StringTrimming)
    from System.Drawing.Drawing2D import GraphicsPath, LinearGradientBrush, SmoothingMode
    from System.Windows.Forms import (CloseReason, Cursor, Form, FormBorderStyle, FormStartPosition,
                                      MouseButtons, PictureBox, Screen, Timer)
    rgb = lambda h: Color.FromArgb(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    key = rgb("010203")
    form, box = Form(), PictureBox()
    probe = form.CreateGraphics()
    k = probe.DpiX / 96.0
    probe.Dispose()
    w, h = int(210 * k), int(240 * k)
    form.Text = "Vel Pet"
    form.FormBorderStyle = getattr(FormBorderStyle, "None")
    form.ShowInTaskbar, form.TopMost = False, True
    form.StartPosition = FormStartPosition.Manual
    form.BackColor = form.TransparencyKey = box.BackColor = key
    form.ClientSize = box.Size = Size(w, h)
    area = Screen.PrimaryScreen.WorkingArea
    form.Location = Point(area.Right - w - int(12 * k), area.Bottom - h - int(8 * k))
    form.Controls.Add(box)
    font = Font("Nirmala UI", 12.0, FontStyle.Regular, GraphicsUnit.Pixel)
    st = dict(id=None, since=0.0, text="", mood="love", drag=None)

    def oval(g, color, x, y, rx, ry):
        g.FillEllipse(SolidBrush(rgb(color)), float(x - rx), float(y - ry), float(rx * 2), float(ry * 2))

    def render(*_):
        talk = time.time() < float(core.talk or 0)
        msg = core.snapshot()["msg"]
        now = time.time()
        if msg["id"] != st["id"]:
            st.update(id=msg["id"], since=now, text=msg["text"], mood=msg["mood"])
        age, n = now - st["since"], len(st["text"])
        bmp = Bitmap(w, h)
        g = Graphics.FromImage(bmp)
        g.Clear(key)
        g.ScaleTransform(float(k), float(k))
        if age < 6 + n * 0.09:                              # செய்தி bubble, பிறகு மறையும்
            g.FillRectangle(SolidBrush(rgb("1b1c22")), 5.0, 5.0, 200.0, 104.0)
            g.DrawRectangle(Pen(rgb("f5b81f"), 2.0), 5.0, 5.0, 200.0, 104.0)
            fmt = StringFormat()
            fmt.Alignment = fmt.LineAlignment = StringAlignment.Center
            fmt.Trimming = StringTrimming.EllipsisWord
            g.DrawString(st["text"], font, SolidBrush(rgb("f3f4f6")), RectangleF(10.0, 9.0, 190.0, 96.0), fmt)
        g.SmoothingMode = SmoothingMode.AntiAlias
        g.TranslateTransform(70.0, float(122 + (5 * math.sin(now * 9) if talk else 2 * math.sin(now * 2))))      # வேல்: 70 x 105
        g.ScaleTransform(0.7, 0.7)
        oval(g, "0f9d6a", 88, 45, 11, 26)                   # மயிலிறகு
        oval(g, "1c6dd0", 90, 36, 7, 7)
        g.FillRectangle(SolidBrush(rgb("d99a12")), 46.0, 96.0, 8.0, 50.0)
        g.FillRectangle(SolidBrush(rgb("b3261e")), 36.0, 100.0, 28.0, 7.0)
        path = GraphicsPath()
        for c in ((50, 2, 66, 26, 90, 44, 86, 68), (86, 68, 83, 92, 66, 100, 50, 100),
                  (50, 100, 34, 100, 17, 92, 14, 68), (14, 68, 10, 44, 34, 26, 50, 2)):
            path.AddBezier(*[float(v) for v in c])
        g.FillPath(LinearGradientBrush(RectangleF(10.0, 0.0, 80.0, 104.0), rgb("ffe27a"), rgb("b87400"), 60.0), path)
        g.FillEllipse(SolidBrush(Color.FromArgb(80, 255, 255, 255)), 26.0, 34.0, 13.0, 30.0)
        g.DrawPath(Pen(rgb("8a5a00"), 2.0), path)
        for y, half in ((29, 10), (34, 12), (39, 10)):
            g.DrawLine(Pen(Color.White, 1.8), float(50 - half), float(y), float(50 + half), float(y))
        oval(g, "b3261e", 50, 34, 3, 3)
        for x in (37, 63):
            oval(g, "3a1d00", x, 56, 4.5, 1 if now % 4 < 0.15 else 5)        # கண் சிமிட்டல்
        for x in (27, 73):
            oval(g, "ff8a65", x, 69, 5, 4)
        mouth = Pen(rgb("3a1d00"), 3.0)
        if talk and int(now * 7) % 2:
            oval(g, "3a1d00", 50, 76, 7, 6)
        elif st["mood"] in ("angry", "sad"):
            g.DrawArc(mouth, 39.0, 72.0, 22.0, 14.0, 200.0, 140.0)
        else:
            g.DrawArc(mouth, 37.0, 60.0, 26.0, 20.0, 30.0, 120.0)
        g.Dispose()
        old, box.Image = box.Image, bmp
        if old is not None:
            old.Dispose()

    def down(_, e):
        if e.Button == MouseButtons.Left:
            st["drag"] = (e.X, e.Y)
            threading.Thread(target=on_touch, daemon=True).start()     # தொட்டால் பேச்சு நிற்கும்

    def move(_, e):
        if st["drag"]:
            p = Cursor.Position
            form.Location = Point(p.X - st["drag"][0], p.Y - st["drag"][1])

    def closing(_, e):
        if e.CloseReason == CloseReason.UserClosing:
            e.Cancel = True

    box.MouseDown += down
    box.MouseMove += move
    box.MouseUp += lambda *_: st.update(drag=None)
    box.DoubleClick += lambda *_: threading.Thread(target=on_open, daemon=True).start()
    form.FormClosing += closing
    timer = Timer()
    timer.Interval = 100
    timer.Tick += render
    timer.Start()
    _ = form.Handle                                           # BeginInvoke-க்கு handle வேண்டும்

    def visible(on):
        def apply():
            form.Show() if on else form.Hide()
        if form.InvokeRequired:
            form.BeginInvoke(Action(apply))
        else:
            apply()

    visible.keep = (form, timer)
    render()
    return visible
