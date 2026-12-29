"""
Roblox freecam viewfinder on your Android phone (Windows PC, no injection).

PC    : pip install aiohttp cryptography mss pillow
Run   : python gyro_freecam_v3.py
Phone : same Wi-Fi, open the printed https:// address in Chrome
        (certificate warning: Advanced -> Proceed). Hold upright, or sideways with the top LEFT.
"""
import asyncio
import io
import ctypes
import datetime
import json
import math
import os
import random
import secrets
import socket
import ssl
import time
from concurrent.futures import ThreadPoolExecutor
from ctypes import wintypes

import mss
from PIL import Image
from aiohttp import WSMsgType, web
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

# ---------------- settings ----------------
PORT = 8443
SENS = 700               # mouse pixels per radian (also adjustable on phone)
DEADZONE = 0.015         # rad/s, raise if the camera drifts
PAD_SENS = 3             # touchpad: mouse pixels per pixel of finger drag
TILT_SPEED = 45          # degrees per second your freecam rolls while Z/C held
SHAKE_STRENGTH = 3.0     # walking shake: 2.0 = double, 0.5 = half
SHAKE_STEPS = 2        # footsteps per second
ZOOM_EVERY = 0.03        # seconds between scroll notches
VIEW_WIDTH = 960         # phone picture width, lower = less lag
VIEW_QUALITY = 55        # JPEG quality
# ------------------------------------------

PAGE = r"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,user-scalable=no">
<title>Freecam Viewfinder</title><style>
html,body{margin:0;height:100%;background:#000;color:#fff;font:600 15px sans-serif;
 overflow:hidden;touch-action:none;user-select:none;-webkit-user-select:none}
#view{position:fixed;inset:0;width:100%;height:100%;object-fit:contain;background:#000}
#pad{position:fixed;left:220px;right:184px;top:72px;bottom:24px;border:2px dashed #fff6;border-radius:20px;background:#fff1}
button,#st,#sbox{position:fixed;border:0;border-radius:40px;background:#0008;color:#fff;font:inherit}
button{width:64px;height:48px}
#gyro{left:12px;top:12px;width:110px}#center{left:130px;top:12px;width:90px}
#look{right:12px;top:110px;width:150px}
#st{left:230px;top:12px;padding:14px}#sbox{right:12px;top:12px;padding:10px 14px}
:root{--j:min(200px,48vmin)}
#stick{position:fixed;left:12px;bottom:16px;width:var(--j);height:var(--j);border-radius:50%;background:#0008;border:2px solid #fff6;box-sizing:border-box}
#knob{position:absolute;left:calc(50% - 32px);top:calc(50% - 32px);width:64px;height:64px;border-radius:50%;background:#fffc;pointer-events:none}
#up{right:104px;bottom:92px}#down{right:104px;bottom:28px}
#zoom{position:fixed;right:28px;bottom:132px;width:48px;height:min(180px,calc(100vh - 200px));border-radius:24px;background:#0008;border:2px solid #fff6}
#zknob{position:absolute;left:4px;top:calc(50% - 20px);width:40px;height:40px;border-radius:50%;background:#fffc;pointer-events:none}
#shot{right:16px;bottom:44px;width:72px;height:72px;background:#fff;border:5px solid #999}
#faster{left:12px;bottom:calc(var(--j) + 28px);width:88px}#slower{left:108px;bottom:calc(var(--j) + 28px);width:88px}
#shift{right:104px;bottom:148px}
#full{left:12px;top:64px;width:90px;height:40px}
#shake{left:110px;top:64px;width:90px;height:40px}
.on{background:#d9a400}
@media (orientation:portrait){
 #view{object-fit:cover}
 #full{top:130px}#shake{left:12px;top:182px}
 #st{left:12px;top:72px}#sbox{top:130px}#look{top:200px}
 #pad{left:12px;right:88px;top:260px;bottom:260px}
}
</style></head><body>
<img id="view" alt="">
<button id="gyro">GYRO OFF</button><button id="center">CENTER</button><div id="st">connecting</div>
<div id="sbox">speed <input id="sens" type="range" min="200" max="2000" value="700"></div>
<button id="look">RIGHT CLICK: ON</button>
<button id="faster">FASTER</button><button id="slower">SLOWER</button>
<div id="pad"></div>
<button id="full">FULL</button><button id="shake">SHAKE</button>
<button id="shift">SHIFT</button>
<div id="stick"><div id="knob"></div></div>
<button id="up">UP</button><button id="down">DOWN</button>
<div id="zoom"><div id="zknob"></div></div><button id="shot"></button>
<script>
const $=id=>document.getElementById(id);
const k={shift:false,fw:false,bk:false,lf:false,rt:false,faster:false,slower:false,up:false,down:false};
let rmb=true, on=false, center=false, url=null;
const ws=new WebSocket("wss://"+location.host+"/ws"+location.search);
ws.binaryType="blob";
function send(o){ if(ws.readyState===1) ws.send(JSON.stringify(o)); }
ws.onopen=()=>{ $("st").textContent="connected"; send({ready:1}); };
ws.onclose=()=>$("st").textContent="disconnected, reload";
ws.onmessage=e=>{
  if(typeof e.data==="string"){ $("st").textContent=e.data; return; }
  if(url) URL.revokeObjectURL(url);
  url=URL.createObjectURL(e.data); $("view").src=url;
};
$("view").onload=()=>send({ready:1});
try{
  const g=new Gyroscope({frequency:60}), a=new GravitySensor({frequency:60});
  g.onreading=()=>{
    // held upright: turn the readings into the same axes as held sideways
    const fix=v=>screen.orientation.type.startsWith("portrait")?dev(v):v;
    if(a.x==null) return;
    send({shake,zoom,px,py,pt:pid!==null,rmb,on,center,...k,sens:+$("sens").value,
          g:fix([g.x,g.y,g.z]),a:fix([a.x,a.y,a.z]),t:performance.now()/1000});
    center=false; px=py=0;
  };
  g.onerror=a.onerror=e=>$("st").textContent="sensor error: "+e.error.name;
  g.start(); a.start();
}catch(e){ $("st").textContent="use Chrome and the https address"; }
$("gyro").onclick=async()=>{
  on=!on; center=true;
  $("gyro").textContent=on?"GYRO ON":"GYRO OFF"; $("gyro").classList.toggle("on",on);
  if(on){ try{
    await document.documentElement.requestFullscreen();
    await screen.orientation.lock(screen.orientation.type);
    await navigator.wakeLock.request("screen");
  }catch(e){} }
};
$("look").onclick=()=>{ rmb=!rmb; $("look").textContent="RIGHT CLICK: "+(rmb?"ON":"OFF"); };
$("full").onclick=async()=>{
  try{
    if(document.fullscreenElement){ await document.exitFullscreen(); return; }
    await document.documentElement.requestFullscreen();
    await screen.orientation.lock(screen.orientation.type);
  }catch(e){}
};
document.onfullscreenchange=()=>$("full").classList.toggle("on",!!document.fullscreenElement);
let shake=false;
$("shake").onpointerdown=()=>{ shake=!shake; $("shake").classList.toggle("on",shake); };
$("center").onclick=()=>center=true;
const dev=v=>[v[1],-v[0],v[2]];   // upright axes -> sideways axes
// touchpad: drag to turn the camera
let px=0, py=0, pid=null, lx=0, ly=0;
const pad=$("pad");
pad.onpointerdown=e=>{ if(pid!==null) return; pid=e.pointerId; pad.setPointerCapture(pid); lx=e.clientX; ly=e.clientY; };
pad.onpointermove=e=>{ if(e.pointerId!==pid) return; px+=e.clientX-lx; py+=e.clientY-ly; lx=e.clientX; ly=e.clientY; };
pad.onpointerup=pad.onpointercancel=pad.onlostpointercapture=e=>{ if(e.pointerId===pid) pid=null; };
$("shot").onclick=()=>send({shot:1});
// SHIFT is a toggle: tap for on, tap again for off
$("shift").onpointerdown=()=>{ k.shift=!k.shift; $("shift").classList.toggle("on",k.shift); };
for(const n in k){
  if(n==="shift"||!$(n)) continue;
  const b=$(n), off=()=>{k[n]=false;b.classList.remove("on");};
  b.onpointerdown=e=>{b.setPointerCapture(e.pointerId);k[n]=true;b.classList.add("on");};
  b.onpointerup=b.onpointercancel=b.onlostpointercapture=off;
}
// joystick: push past about a third to press W A S D
const st=$("stick"); let jid=null;
function tilt(x,y){
  k.lf=x<-.35; k.rt=x>.35; k.fw=y<-.35; k.bk=y>.35;
  const reach=st.clientWidth/2-32;
  $("knob").style.transform=`translate(${x*reach}px,${y*reach}px)`;
}
function drag(e){
  const r=st.getBoundingClientRect(), h=r.width/2;
  let x=(e.clientX-r.left-h)/h, y=(e.clientY-r.top-h)/h;
  const len=Math.hypot(x,y); if(len>1){ x/=len; y/=len; }
  tilt(x,y);
}
st.onpointerdown=e=>{ if(jid!==null) return; jid=e.pointerId; st.setPointerCapture(jid); drag(e); };
st.onpointermove=e=>{ if(e.pointerId===jid) drag(e); };
st.onpointerup=st.onpointercancel=st.onlostpointercapture=e=>{ if(e.pointerId===jid){ jid=null; tilt(0,0); } };
// zoom slider: up = zoom in, down = zoom out, stays where you leave it
let zoom=0, zid=null;
const zs=$("zoom");
function slide(e){
  const r=zs.getBoundingClientRect();
  const f=Math.max(0,Math.min(1,(e.clientY-r.top-22)/(r.height-44)));
  zoom=Math.round((0.5-f)*40);       // -20 ... +20 scroll notches
  $("zknob").style.top=`calc(${f*100}% - ${f*44}px)`;
}
zs.onpointerdown=e=>{ if(zid!==null) return; zid=e.pointerId; zs.setPointerCapture(zid); slide(e); };
zs.onpointermove=e=>{ if(e.pointerId===zid) slide(e); };
zs.onpointerup=zs.onpointercancel=zs.onlostpointercapture=e=>{ if(e.pointerId===zid) zid=null; };
document.oncontextmenu=e=>e.preventDefault();
</script></body></html>"""

user32 = ctypes.windll.user32
ULONG_PTR = ctypes.c_size_t
SCANCODES = {"q": 0x10, "w": 0x11, "e": 0x12, "a": 0x1E, "s": 0x1F,
             "d": 0x20, "z": 0x2C, "c": 0x2E, "arrow_up": 0x48, "arrow_down": 0x50, "shift": 0x2A}


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ULONG_PTR)]


class _UNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _UNION)]


def send(inp):
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


def mouse(flags, dx=0, dy=0, data=0):
    send(INPUT(0, _UNION(mi=MOUSEINPUT(dx, dy, data & 0xFFFFFFFF, flags, 0, 0))))


def key(name, down):
    flags = 0x0008 | (0 if down else 0x0002)
    if name.startswith("arrow_"):
        flags |= 0x0001        # arrow keys are "extended" keys
    send(INPUT(1, _UNION(ki=KEYBDINPUT(0, SCANCODES[name], flags, 0, 0))))


def roblox_focused():
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(user32.GetForegroundWindow(), buf, 256)
    return "roblox" in buf.value.lower()


class State:
    held = set()
    right = False
    mode = "look"
    roll0 = 0.0            # phone tilt that counts as level
    game_roll = 0.0        # estimated tilt of the game camera
    rx = ry = 0.0
    last_t = None
    last_msg = 0.0
    last_zoom = 0.0
    last_log = 0.0
    zoom = None            # slider position the game has caught up to
    shake_x = shake_y = 0.0
    step = walking = noise_x = noise_y = 0.0


s = State()


def set_key(name, want):
    if want and name not in s.held:
        key(name, True)
        s.held.add(name)
    elif not want and name in s.held:
        key(name, False)
        s.held.discard(name)


def release_keys(keep=()):
    for name in list(s.held):
        if name not in keep:
            set_key(name, False)


def release_all():
    release_keys()
    if s.right:
        mouse(0x0010)
        s.right = False
    s.rx = s.ry = 0.0
    s.last_t = None
    s.shake_x = s.shake_y = s.walking = 0.0


def center_cursor():
    hwnd = user32.GetForegroundWindow()
    rect, origin = wintypes.RECT(), wintypes.POINT(0, 0)
    user32.GetClientRect(hwnd, ctypes.byref(rect))
    user32.ClientToScreen(hwnd, ctypes.byref(origin))
    user32.SetCursorPos(origin.x + rect.right // 2, origin.y + rect.bottom // 2)


def shake(m, dt):
    """How far to nudge the mouse this frame for a handheld walking look.
    Built from an offset, so the camera does not drift away over time."""
    x = y = 0.0
    if m["shake"]:
        moving = m["fw"] or m["bk"] or m["lf"] or m["rt"]
        # full bounce while walking, only a gentle hand wobble when still
        s.walking += ((1.0 if moving else 0.15) - s.walking) * min(1.0, dt * 4)
        s.step += dt * 2 * math.pi * SHAKE_STEPS
        s.noise_x = 0.85 * s.noise_x + random.uniform(-0.5, 0.5)
        s.noise_y = 0.85 * s.noise_y + random.uniform(-0.5, 0.5)
        x = 7 * s.walking * math.sin(s.step / 2) + 2 * math.sin(s.step * 0.31) + s.noise_x
        y = 10 * s.walking * math.sin(s.step) + 2 * math.sin(s.step * 0.23) + s.noise_y
    x, y = x * SHAKE_STRENGTH, y * SHAKE_STRENGTH
    dx, dy = x - s.shake_x, y - s.shake_y
    s.shake_x, s.shake_y = x, y
    return dx, dy


def handle(m):
    s.last_msg = time.monotonic()
    ax, ay, az = m["a"]
    n = math.sqrt(ax * ax + ay * ay + az * az) or 1.0
    ux, uy, uz = ax / n, ay / n, az / n          # world "up" in phone axes
    roll = math.atan2(-uy, ux)                   # + = tilted left
    if m["center"]:
        s.roll0, s.game_roll = roll, 0.0
    if not roblox_focused():
        release_all()
        return

    dt = 0.0 if s.last_t is None else min(max(m["t"] - s.last_t, 0), 0.05)
    s.last_t = m["t"]

    set_key("w", m["fw"])
    set_key("s", m["bk"])
    set_key("a", m["lf"])
    set_key("d", m["rt"])
    set_key("e", m["up"])
    set_key("q", m["down"])
    set_key("shift", m["shift"])
    set_key("arrow_up", m["faster"])
    set_key("arrow_down", m["slower"])

    if s.zoom is None:
        s.zoom = m["zoom"]
    if m["zoom"] != s.zoom and time.monotonic() - s.last_zoom > ZOOM_EVERY:
        step = 1 if m["zoom"] > s.zoom else -1
        mouse(0x0800, data=120 * step)
        s.zoom += step
        s.last_zoom = time.monotonic()

    wob_x, wob_y = shake(m, dt)
    want_right = bool(m["rmb"] and (m["on"] or m["pt"] or m["px"] or m["py"]
                                    or m["shake"] or wob_x or wob_y))
    if want_right != s.right:
        if want_right:
            center_cursor()      # the click must land inside the game
        mouse(0x0008 if want_right else 0x0010)
        s.right = want_right
    # touchpad first, so it works with the gyro off too
    scale = PAD_SENS * m["sens"] / 700
    s.rx += m["px"] * scale
    s.ry += m["py"] * scale
    s.rx += wob_x
    s.ry += wob_y

    if m["on"]:
        # aim: measured against gravity, so it stays correct when the phone tilts
        gx, gy, gz = m["g"]
        yaw = gx * ux + gy * uy + gz * uz            # + = turning left
        rn = math.hypot(ux, uy)
        pitch = (gx * uy - gy * ux) / rn if rn > 0.2 else 0.0   # + = aiming up
        if abs(yaw) > DEADZONE:
            s.rx -= yaw * dt * m["sens"]
        if abs(pitch) > DEADZONE:
            s.ry -= pitch * dt * m["sens"]
    dx, dy = int(s.rx), int(s.ry)
    s.rx -= dx
    s.ry -= dy
    if dx or dy:
        mouse(0x0001, dx, dy)
        if time.monotonic() - s.last_log > 1:
            s.last_log = time.monotonic()
            print("look: mouse moved", dx, dy)

    if not m["on"]:
        set_key("z", False)
        set_key("c", False)
        return

    # tilt: hold Z / C until the game camera matches the phone
    err = roll - s.roll0 - s.game_roll
    set_key("z", err > math.radians(1.5 if "z" in s.held else 6))
    set_key("c", err < -math.radians(1.5 if "c" in s.held else 6))
    step = math.radians(TILT_SPEED) * dt
    s.game_roll += step * (("z" in s.held) - ("c" in s.held))


def grab(sct, full=False):
    """Picture of the Roblox window only; None if it is not in front."""
    if not roblox_focused():
        return None
    hwnd = user32.GetForegroundWindow()
    rect, origin = wintypes.RECT(), wintypes.POINT(0, 0)
    user32.GetClientRect(hwnd, ctypes.byref(rect))
    user32.ClientToScreen(hwnd, ctypes.byref(origin))
    if rect.right < 10 or rect.bottom < 10:
        return None
    raw = sct.grab({"left": origin.x, "top": origin.y,
                    "width": rect.right, "height": rect.bottom})
    img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
    if full:
        folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shots")
        os.makedirs(folder, exist_ok=True)
        img.save(os.path.join(folder, f"shot_{int(time.time() * 1000)}.png"))
        return True
    if img.width > VIEW_WIDTH:
        img = img.resize((VIEW_WIDTH, img.height * VIEW_WIDTH // img.width))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=VIEW_QUALITY)
    return out.getvalue()


capture_thread = ThreadPoolExecutor(max_workers=1)


async def stream(ws, ready):
    """Send the next frame only after the phone shows the last one."""
    loop = asyncio.get_running_loop()
    sct = await loop.run_in_executor(capture_thread, mss.mss)
    while not ws.closed:
        await ready.wait()
        frame = await loop.run_in_executor(capture_thread, grab, sct)
        if frame:
            ready.clear()
            await ws.send_bytes(frame)
        await asyncio.sleep(0.01 if frame else 0.3)


async def take_shot(ws):
    loop = asyncio.get_running_loop()
    ok = await loop.run_in_executor(capture_thread, lambda: grab(mss.mss(), True))
    await ws.send_str("photo saved on PC" if ok else "click the Roblox window first")


def local_ip():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    finally:
        sock.close()


def make_cert(cert_path, key_path):
    """Phone browsers only give gyro access to https pages."""
    k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "gyro-freecam")])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(k.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(days=1))
            .not_valid_after(now + datetime.timedelta(days=365))
            .sign(k, hashes.SHA256()))
    with open(cert_path, "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))
    with open(key_path, "wb") as f:
        f.write(k.private_bytes(serialization.Encoding.PEM,
                                serialization.PrivateFormat.PKCS8,
                                serialization.NoEncryption()))


TOKEN = secrets.token_hex(3)   # so others on your Wi-Fi can't control your PC


async def page(request):
    return web.Response(text=PAGE, content_type="text/html")


async def socket_handler(request):
    if request.query.get("k") != TOKEN:
        return web.Response(status=403)
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    print("Phone connected")
    s.zoom = None
    ready = asyncio.Event()
    streamer = asyncio.create_task(stream(ws, ready))
    try:
        async for msg in ws:
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                if "ready" in m:
                    ready.set()
                elif "shot" in m:
                    await take_shot(ws)
                else:
                    handle(m)
    finally:
        streamer.cancel()
        release_all()
        print("Phone disconnected")
    return ws


async def watchdog():
    # phone locked or Wi-Fi dropped: never leave a key stuck
    while True:
        await asyncio.sleep(0.1)
        if (s.held or s.right) and time.monotonic() - s.last_msg > 0.3:
            release_all()


async def main():
    user32.SetProcessDPIAware()
    here = os.path.dirname(os.path.abspath(__file__))
    cert, pkey = (os.path.join(here, n) for n in ("gyro_cert.pem", "gyro_key.pem"))
    if not (os.path.exists(cert) and os.path.exists(pkey)):
        make_cert(cert, pkey)
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(cert, pkey)

    app = web.Application()
    app.add_routes([web.get("/", page), web.get("/ws", socket_handler)])
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", PORT, ssl_context=tls).start()
    print(f"Open on your phone:  https://{local_ip()}:{PORT}/?k={TOKEN}")
    try:
        await watchdog()
    finally:
        release_all()
        await runner.cleanup()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
