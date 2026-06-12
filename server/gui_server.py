# gui_server.py

import tkinter as tk
from tkinter import ttk, scrolledtext
import threading
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import platform as _pl
if _pl.system() == "Windows":
    try:
        import ctypes as _ct
        _ct.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            _ct.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    # повышаем точность системного таймера с 15.6ms до 1ms
    # это влияет на точность sleep() и after()
    try:
        _ct.windll.winmm.timeBeginPeriod(1)
    except Exception:
        pass

def _log_dir():
    if getattr(sys, 'frozen', False):
        base = os.path.dirname(sys.executable)
    else:
        base = os.path.normpath(os.path.join(os.path.dirname(__file__), '..'))
    d = os.path.join(base, 'pyremote_data', 'logs')
    os.makedirs(d, exist_ok=True)
    return d

LOG_FILE = os.path.join(_log_dir(), 'sessions.log')


def write_log(msg):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{ts}] {msg}\n")
    except Exception:
        pass


def _get_all_ips():
    import socket
    import subprocess

    found = []

    # Linux: ip addr show
    try:
        out = subprocess.check_output(
            ["ip", "-4", "addr", "show"],
            stderr=subprocess.DEVNULL, timeout=2
        ).decode()
        for line in out.splitlines():
            line = line.strip()
            if line.startswith("inet "):
                parts = line.split()
                if len(parts) >= 2:
                    addr = parts[1].split("/")[0]
                    if addr.count(".") == 3:
                        found.append(addr)
    except Exception:
        pass

    # Windows: через hostname
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            found.append(info[4][0])
    except Exception:
        pass

    # UDP трюк
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        found.append(s.getsockname()[0])
        s.close()
    except Exception:
        pass

    bad_starts = ("127.", "169.254.")
    good = []
    for ip in found:
        last = ip.split(".")[-1]
        if last in ("0", "255"):
            continue
        if any(ip.startswith(b) for b in bad_starts):
            continue
        if ip not in good:
            good.append(ip)

    return good if good else ["127.0.0.1"]


def _get_local_ip():
    ips = _get_all_ips()
    # приоритет: 192.168.x.x кроме 192.168.56.x (VirtualBox Host-Only)
    for ip in ips:
        if ip.startswith("192.168.") and not ip.startswith("192.168.56."):
            return ip
    for ip in ips:
        if ip.startswith("192.168."):
            return ip

    # потом всё остальное
    if good:
        return good[0]

    # последний вариант
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def open_mss():
    import mss as m
    if hasattr(m, 'MSS'):
        return m.MSS()
    return m.mss()


def grab_screen(sct, monitor):
    from PIL import Image
    shot = sct.grab(monitor)
    try:
        img = Image.frombytes("RGB", shot.size, shot.rgb)
    except Exception:
        try:
            img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
        except Exception:
            img = Image.frombytes("RGBA", shot.size, shot.bgra).convert("RGB")
    return img


def get_logical_screen_size():
    # возвращает ЛОГИЧЕСКОЕ разрешение экрана в котором работает pyautogui
    # это важно при масштабировании DPI (150%, 200% и тд)
    # mss возвращает физические пиксели, pyautogui работает в логических
    import sys
    try:
        if sys.platform == "win32":
            import ctypes
            # SM_CXSCREEN=0, SM_CYSCREEN=1 - логические размеры
            w = ctypes.windll.user32.GetSystemMetrics(0)
            h = ctypes.windll.user32.GetSystemMetrics(1)
            if w > 0 and h > 0:
                return w, h
    except Exception:
        pass
    # Linux и fallback - через tkinter
    try:
        import tkinter as _tk
        _r = _tk.Tk()
        _r.withdraw()
        w = _r.winfo_screenwidth()
        h = _r.winfo_screenheight()
        _r.destroy()
        if w > 0 and h > 0:
            return w, h
    except Exception:
        pass
    return None, None


class ServerGUI:

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("PyRemote - Сервер")
        self.root.geometry("600x500")
        self.root.resizable(False, False)
        self.root.configure(bg="#1a2b3c")
        self._running  = False
        self._srv_sock = None
        self._sessions = []
        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self):
        hdr = tk.Frame(self.root, bg="#0f2847", pady=12)
        hdr.pack(fill="x")
        tk.Label(hdr, text="PyRemote", bg="#0f2847", fg="#00b4d8",
                 font=("Arial", 20, "bold")).pack()
        tk.Label(hdr, text="Серверная часть", bg="#0f2847", fg="#aaaaaa",
                 font=("Arial", 10)).pack()

        sf = tk.Frame(self.root, bg="#1a2b3c", pady=10)
        sf.pack(fill="x", padx=20)
        tk.Label(sf, text="Статус:", bg="#1a2b3c", fg="#aaaaaa",
                 font=("Arial", 11)).pack(side="left")
        self.lbl_status = tk.Label(sf, text="Остановлен", bg="#1a2b3c",
                                   fg="#e63946", font=("Arial", 11, "bold"))
        self.lbl_status.pack(side="left", padx=8)
        self.lbl_addr = tk.Label(sf, text="", bg="#1a2b3c", fg="#aaaaaa",
                                 font=("Arial", 10))
        self.lbl_addr.pack(side="right")

        cfg = tk.Frame(self.root, bg="#1a2b3c", pady=5)
        cfg.pack(fill="x", padx=20)

        # строка 0: выбор IP
        tk.Label(cfg, text="IP:", bg="#1a2b3c", fg="#aaaaaa",
                 font=("Arial", 10)).grid(row=0, column=0, sticky="w")
        all_ips = _get_all_ips()
        self.var_ip = tk.StringVar(value=_get_local_ip())
        self.cmb_ip = ttk.Combobox(cfg, textvariable=self.var_ip,
                                   values=all_ips, width=18,
                                   font=("Arial", 10), state="readonly")
        self.cmb_ip.grid(row=0, column=1, columnspan=5, padx=(5, 0),
                         pady=(0, 4), sticky="w")

        # строка 1: порт, fps, качество
        tk.Label(cfg, text="Порт:", bg="#1a2b3c", fg="#aaaaaa",
                 font=("Arial", 10)).grid(row=1, column=0, sticky="w")
        self.var_port = tk.StringVar(value="9000")
        tk.Entry(cfg, textvariable=self.var_port, width=8,
                 font=("Arial", 10)).grid(row=1, column=1, padx=(5, 20), sticky="w")
        tk.Label(cfg, text="FPS:", bg="#1a2b3c", fg="#aaaaaa",
                 font=("Arial", 10)).grid(row=1, column=2, sticky="w")
        self.var_fps = tk.StringVar(value="30")
        tk.Entry(cfg, textvariable=self.var_fps, width=5,
                 font=("Arial", 10)).grid(row=1, column=3, padx=(5, 20), sticky="w")
        tk.Label(cfg, text="Качество:", bg="#1a2b3c", fg="#aaaaaa",
                 font=("Arial", 10)).grid(row=1, column=4, sticky="w")
        self.var_quality = tk.StringVar(value="90")
        tk.Entry(cfg, textvariable=self.var_quality, width=5,
                 font=("Arial", 10)).grid(row=1, column=5, padx=5, sticky="w")

        bf = tk.Frame(self.root, bg="#1a2b3c", pady=10)
        bf.pack(fill="x", padx=20)
        self.btn_start = tk.Button(bf, text="Запустить", command=self._start,
                                   bg="#06a77d", fg="white",
                                   font=("Arial", 11, "bold"),
                                   relief="flat", padx=16, pady=6, cursor="hand2")
        self.btn_start.pack(side="left")
        self.btn_stop = tk.Button(bf, text="Остановить", command=self._stop,
                                  bg="#e63946", fg="white",
                                  font=("Arial", 11, "bold"),
                                  relief="flat", padx=16, pady=6,
                                  cursor="hand2", state="disabled")
        self.btn_stop.pack(side="left", padx=10)

        cf = tk.LabelFrame(self.root, text="Подключения", bg="#1a2b3c",
                           fg="#aaaaaa", font=("Arial", 10), pady=5, padx=10)
        cf.pack(fill="x", padx=20, pady=5)
        cols = ("IP", "Пользователь", "Подключён")
        self.tbl = ttk.Treeview(cf, columns=cols, show="headings", height=3)
        for c in cols:
            self.tbl.heading(c, text=c)
            self.tbl.column(c, width=180)
        self.tbl.pack(fill="x")

        lf = tk.LabelFrame(self.root, text="Журнал", bg="#1a2b3c",
                           fg="#aaaaaa", font=("Arial", 10), pady=5, padx=10)
        lf.pack(fill="both", expand=True, padx=20, pady=(5, 15))
        self.log_box = scrolledtext.ScrolledText(
            lf, height=8, state="disabled",
            bg="#0f2847", fg="#e0e0e0",
            font=("Courier New", 9), relief="flat")
        self.log_box.pack(fill="both", expand=True)

    def log(self, msg):
        ts = datetime.now().strftime("%H:%M:%S")
        line = f"[{ts}] {msg}\n"
        def _do():
            self.log_box.configure(state="normal")
            self.log_box.insert("end", line)
            self.log_box.see("end")
            self.log_box.configure(state="disabled")
        self.root.after(0, _do)

    def add_conn(self, ip, user):
        def _do():
            ts = datetime.now().strftime("%H:%M:%S")
            try:
                self.tbl.insert("", "end", iid=ip, values=(ip, user, ts))
            except Exception:
                pass
        self.root.after(0, _do)

    def del_conn(self, ip):
        def _do():
            try:
                self.tbl.delete(ip)
            except Exception:
                pass
        self.root.after(0, _do)

    def _start(self):
        try:
            port    = int(self.var_port.get())
            fps     = int(self.var_fps.get())
            quality = int(self.var_quality.get())
        except ValueError:
            self.log("Ошибка: проверьте значения")
            return

        self._running = True
        self.btn_start.configure(state="disabled")
        self.btn_stop.configure(state="normal")
        self.lbl_status.configure(text="Работает", fg="#06a77d")

        local_ip = self.var_ip.get() or _get_local_ip()
        self.lbl_addr.configure(text=f"{local_ip}:{port}")
        self.log(f"Запущен на {local_ip}:{port}, fps={fps}, quality={quality}")
        write_log(f"SERVER STARTED: {local_ip}:{port}")

        # блокируем смену IP пока сервер работает
        self.cmb_ip.configure(state="disabled")

        threading.Thread(target=self._server_thread,
                         args=(port, fps, quality), daemon=True).start()

    def _server_thread(self, port, fps, quality):
        import socket as S
        import ssl
        from server.auth import ensure_default_user
        from common.crypto import get_server_ssl_context

        ensure_default_user()

        try:
            ctx = get_server_ssl_context()
        except Exception as e:
            self.log(f"Ошибка SSL: {e}")
            self.root.after(0, self._reset_ui)
            return

        srv = S.socket(S.AF_INET, S.SOCK_STREAM)
        srv.setsockopt(S.SOL_SOCKET, S.SO_REUSEADDR, 1)
        srv.bind(("0.0.0.0", port))
        srv.listen(5)
        srv.settimeout(1.0)
        self._srv_sock = srv
        self.log("Ожидание подключений...")

        while self._running:
            try:
                conn, addr = srv.accept()
            except S.timeout:
                continue
            except Exception:
                break
            try:
                tls = ctx.wrap_socket(conn, server_side=True)
            except ssl.SSLError as e:
                self.log(f"SSL ошибка: {e}")
                conn.close()
                continue
            threading.Thread(target=self._handle,
                             args=(tls, addr, fps, quality), daemon=True).start()

        srv.close()
        write_log("SERVER STOPPED")

    def _handle(self, conn, addr, fps, quality):
        import mss
        import io
        import time
        import pyautogui
        from common.protocol import (
            recv_packet, pack_json, pack, unpack_json,
            PKT_AUTH, PKT_AUTH_RESULT, PKT_DISCONNECT,
            PKT_MOUSE, PKT_KEYBOARD, PKT_CHAT,
            PKT_FILE_INFO, PKT_FILE_DATA, PKT_FRAME,
            PKT_SCREEN_INFO, PKT_CANVAS_SIZE
        )
        from server.auth import verify_user

        pyautogui.FAILSAFE = False
        ip    = addr[0]
        login = ""

        lock = threading.Lock()
        def send(data):
            with lock:
                try:
                    conn.sendall(data)
                except Exception:
                    pass

        canvas_w = [0]
        canvas_h = [0]

        # авторизация
        try:
            pkt_type, payload = recv_packet(conn)
            d        = unpack_json(payload)
            login    = d.get("login", "")
            pwd_hash = d.get("password_hash", "")

            if not verify_user(login, pwd_hash):
                send(pack_json(PKT_AUTH_RESULT, {
                    "success": False, "message": "Неверный логин или пароль"
                }))
                conn.close()
                self.log(f"Отказ в доступе: {ip}")
                write_log(f"AUTH FAILED: login={login} ip={ip}")
                return

            send(pack_json(PKT_AUTH_RESULT, {"success": True, "message": "OK"}))

            # получаем логическое разрешение для правильного масштабирования координат
            # pyautogui работает в логических координатах, а mss в физических
            lw, lh = get_logical_screen_size()
            with open_mss() as sct:
                mons = sct.monitors
                mon  = mons[1] if len(mons) > 1 else mons[0]
                sw, sh = mon["width"], mon["height"]
            # если получили логическое разрешение - используем его для координат мыши
            # физическое разрешение используем только для захвата экрана
            screen_w = lw if lw else sw
            screen_h = lh if lh else sh
            canvas_w[0] = sw
            canvas_h[0] = sh
            send(pack_json(PKT_SCREEN_INFO, {
                "screen_w": screen_w,
                "screen_h": screen_h,
                "phys_w":   sw,
                "phys_h":   sh
            }))

        except Exception as e:
            self.log(f"Ошибка авторизации от {ip}: {e}")
            conn.close()
            return

        self.log(f"Подключён: {login} @ {ip}")
        self.add_conn(ip, login)
        write_log(f"CONNECTED: user={login} ip={ip}")

        active   = threading.Event()
        active.set()
        self._sessions.append(active)
        interval = 1.0 / fps

        def stream():
            try:
                from PIL import Image as PILImage
                with open_mss() as sct:
                    mons    = sct.monitors
                    monitor = mons[1] if len(mons) > 1 else mons[0]
                    self.log(f"Трансляция: {monitor['width']}x{monitor['height']} @ {fps}fps q={quality}")

                    while active.is_set():
                        t0 = time.perf_counter()
                        try:
                            img = grab_screen(sct, monitor)

                            cw = canvas_w[0]
                            ch = canvas_h[0]
                            if cw > 0 and ch > 0 and (img.width != cw or img.height != ch):
                                img = img.resize((cw, ch), PILImage.NEAREST)

                            buf = io.BytesIO()
                            # subsampling=2 и progressive=False ускоряют сжатие
                            img.save(buf, format="JPEG", quality=quality,
                                     subsampling=2, optimize=False)
                            send(pack(PKT_FRAME, buf.getvalue()))

                        except Exception as e:
                            self.log(f"Ошибка захвата: {e}")
                            active.clear()
                            break

                        # точное соблюдение FPS - busy-wait последние 2ms
                        # на Windows sleep(x) может спать дольше чем x из-за кванта таймера
                        deadline = t0 + interval
                        left = deadline - time.perf_counter()
                        if left > 0.002:
                            time.sleep(left - 0.002)
                        # оставшиеся 2ms - активное ожидание для точности
                        while time.perf_counter() < deadline:
                            pass

            except Exception as e:
                self.log(f"Поток трансляции: {e}")
                active.clear()

        threading.Thread(target=stream, daemon=True).start()

        try:
            while active.is_set():
                pkt_type, payload = recv_packet(conn)

                if pkt_type == PKT_DISCONNECT:
                    break

                elif pkt_type == PKT_CANVAS_SIZE:
                    d = unpack_json(payload)
                    canvas_w[0] = d.get("w", canvas_w[0])
                    canvas_h[0] = d.get("h", canvas_h[0])

                elif pkt_type == PKT_MOUSE:
                    d  = unpack_json(payload)
                    ev = d.get("event")
                    x  = int(d.get("x", 0))
                    y  = int(d.get("y", 0))
                    try:
                        if ev == "move":
                            cx, cy = pyautogui.position()
                            if abs(cx - x) > 2 or abs(cy - y) > 2:
                                pyautogui.moveTo(x, y, duration=0)
                        elif ev == "click":
                            pyautogui.click(x, y)
                        elif ev == "double_click":
                            pyautogui.doubleClick(x, y)
                        elif ev == "right_click":
                            pyautogui.rightClick(x, y)
                        elif ev == "mouse_down":
                            pyautogui.mouseDown(x, y, button="left")
                        elif ev == "mouse_up":
                            pyautogui.mouseUp(x, y, button="left")
                        elif ev == "scroll":
                            pyautogui.scroll(int(d.get("dy", 0)), x=x, y=y)
                    except Exception:
                        pass

                elif pkt_type == PKT_KEYBOARD:
                    d  = unpack_json(payload)
                    ev = d.get("event")
                    try:
                        if ev == "press":
                            key = d.get("key", "")
                            if key:
                                pyautogui.press(key)
                        elif ev == "keydown":
                            key = d.get("key", "")
                            if key:
                                pyautogui.keyDown(key)
                        elif ev == "keyup":
                            key = d.get("key", "")
                            if key:
                                pyautogui.keyUp(key)
                        elif ev == "hotkey":
                            keys = d.get("keys", [])
                            if keys:
                                pyautogui.hotkey(*keys)
                        elif ev == "write":
                            text = d.get("text", "")
                            if text:
                                pyautogui.write(text, interval=0.02)
                    except Exception:
                        pass

                elif pkt_type == PKT_CHAT:
                    d = unpack_json(payload)
                    msg = d.get("text", "")
                    self.log(f"Чат от {login}: {msg}")
                    write_log(f"CHAT: {login}: {msg}")
                    send(pack_json(PKT_CHAT, d))

                elif pkt_type == PKT_FILE_INFO:
                    self._recv_file(conn, unpack_json(payload), login)

        except (ConnectionError, OSError):
            pass
        except Exception as e:
            self.log(f"Ошибка сессии {login}: {e}")
        finally:
            active.clear()
            try:
                self._sessions.remove(active)
            except ValueError:
                pass
            try:
                conn.close()
            except Exception:
                pass
            self.del_conn(ip)
            write_log(f"DISCONNECTED: user={login} ip={ip}")
            self.log(f"Отключён: {login} @ {ip}")

    def _recv_file(self, conn, info, login):
        from common.protocol import recv_packet, PKT_FILE_DATA
        filename = info.get("filename", "file")
        filesize = info.get("filesize", 0)
        save_dir = os.path.join(os.path.dirname(__file__), "received")
        os.makedirs(save_dir, exist_ok=True)
        path = os.path.join(save_dir, filename)
        self.log(f"Приём файла: {filename} ({filesize} байт)")
        write_log(f"FILE: {filename} {filesize}b from {login}")
        got = 0
        with open(path, "wb") as f:
            while got < filesize:
                ptype, data = recv_packet(conn)
                if ptype == PKT_FILE_DATA:
                    f.write(data)
                    got += len(data)
                else:
                    break
        self.log(f"Файл сохранён: {path}")

    def _reset_ui(self):
        self._running = False
        self.btn_start.configure(state="normal")
        self.btn_stop.configure(state="disabled")
        self.lbl_status.configure(text="Остановлен", fg="#e63946")
        self.lbl_addr.configure(text="")
        self.cmb_ip.configure(state="readonly")

    def _stop(self):
        self._running = False
        for active in list(self._sessions):
            try:
                active.clear()
            except Exception:
                pass
        self._sessions.clear()
        if self._srv_sock:
            try:
                self._srv_sock.close()
            except Exception:
                pass
        self.btn_start.configure(state="normal")
        self.btn_stop.configure(state="disabled")
        self.lbl_status.configure(text="Остановлен", fg="#e63946")
        self.lbl_addr.configure(text="")
        self.cmb_ip.configure(state="readonly")
        self.log("Сервер остановлен")
        for item in self.tbl.get_children():
            self.tbl.delete(item)

    def _on_close(self):
        self._stop()
        self.root.destroy()

    def run(self):
        self.log("Готов к работе. Нажмите Запустить.")
        self.root.mainloop()


if __name__ == "__main__":
    app = ServerGUI()
    app.run()
