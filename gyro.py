"""
Roblox freecam viewfinder on your Android phone (Windows PC, no injection).

PC    : pip install aiohttp cryptography mss pillow
Run   : python gyro.py
Phone : same Wi-Fi, open the printed https:// address in Chrome
        (certificate warning: Advanced -> Proceed). Hold upright, or sideways with the top LEFT.
Photos: saved in a "shots" folder next to this file.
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
WINDOW_TITLE = "Roblox"  # exact title of the game window, nothing else is controlled
DEADZONE = 0.015         # rad/s, raise if the camera drifts
PAD_SENS = 3             # touchpad: mouse pixels per pixel of finger drag
TILT_SPEED = 45          # degrees per second your freecam rolls while Z/C held
SHAKE_STRENGTH = 3.0     # walking shake: 2.0 = double, 0.5 = half
SHAKE_STEPS = 2          # footsteps per second
ZOOM_EVERY = 0.03        # seconds between scroll notches
VIEW_WIDTH = 960         # phone picture width, lower = less lag
VIEW_QUALITY = 55        # JPEG quality
# ------------------------------------------

HERE = os.path.dirname(os.path.abspath(__file__))
TOKEN = secrets.token_hex(3)   # so others on your Wi-Fi can't control your PC

# ---------------- phone page ----------------
PAGE = r"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,user-scalable=no">
<title>Freecam Viewfinder</title><style>
:root{--j:min(200px,48vmin)}
html,body{margin:0;height:100%;background:#000;color:#fff;font:600 15px sans-serif;
 overflow:hidden;touch-action:none;user-select:none;-webkit-user-select:none}
button,#st,#sbox{position:fixed;border:0;border-radius:40px;background:#0008;color:#fff;font:inherit}
button{width:64px;height:48px}
#view{position:fixed;inset:0;width:100%;height:100%;object-fit:contain;background:#000}
#pad{position:fixed;left:220px;right:184px;top:72px;bottom:24px;border:2px dashed #fff6;border-radius:20px;background:#fff1}
#gyro{left:12px;top:12px;width:110px}#center{left:130px;top:12px;width:90px}
#full{left:12px;top:64px;width:90px;height:40px}#shake{left:110px;top:64px;width:90px;height:40px}
#st{left:230px;top:12px;padding:14px}#sbox{right:12px;top:12px;padding:10px 14px}
#look{right:12px;top:110px;width:150px}
#faster{left:12px;bottom:calc(var(--j) + 28px);width:88px}#slower{left:108px;bottom:calc(var(--j) + 28px);width:88px}
#stick{position:fixed;left:12px;bottom:16px;width:var(--j);height:var(--j);border-radius:50%;background:#0008;border:2px solid #fff6;box-sizing:border-box}
#knob{position:absolute;left:calc(50% - 32px);top:calc(50% - 32px);width:64px;height:64px;border-radius:50%;background:#fffc;pointer-events:none}
#shift{right:104px;bottom:148px}#up{right:104px;bottom:92px}#down{right:104px;bottom:28px}
#zoom{position:fixed;right:28px;bottom:132px;width:48px;height:min(180px,calc(100vh - 200px));border-radius:24px;background:#0008;border:2px solid #fff6}
#zknob{position:absolute;left:4px;top:calc(50% - 20px);width:40px;height:40px;border-radius:50%;background:#fffc;pointer-events:none}
#shot{right:16px;bottom:44px;width:72px;height:72px;background:#fff;border:5px solid #999}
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
const status=text=>$("st").textContent=text;

// everything the PC needs to know, sent with each sensor reading
const keys={fw:false,bk:false,lf:false,rt:false,up:false,down:false,shift:false,faster:false,slower:false};
let on=false, center=false, rmb=true, shake=false, zoom=0;
let px=0, py=0, touching=false;      // touchpad movement since the last message

// ---- connection ----
const ws=new WebSocket("wss://"+location.host+"/ws"+location.search);
const send=o=>{ if(ws.readyState===1) ws.send(JSON.stringify(o)); };
let url=null;
ws.binaryType="blob";
ws.onopen=()=>{ status("connected"); send({ready:1}); };
ws.onclose=()=>status("disconnected, reload");
ws.onmessage=e=>{
  if(typeof e.data==="string"){ status(e.data); return; }
  if(url) URL.revokeObjectURL(url);
  url=URL.createObjectURL(e.data); $("view").src=url;
};
$("view").onload=()=>send({ready:1});

// ---- motion sensors ----
// held upright: turn the readings into the same axes as held sideways
const axes=v=>screen.orientation.type.startsWith("portrait")?[v.y,-v.x,v.z]:[v.x,v.y,v.z];
try{
  const g=new Gyroscope({frequency:60}), a=new GravitySensor({frequency:60});
  g.onreading=()=>{
    if(a.x==null) return;
    send({...keys,on,center,rmb,shake,zoom,px,py,pt:touching,sens:+$("sens").value,
          g:axes(g),a:axes(a),t:performance.now()/1000});
    center=false; px=py=0;
  };
  g.onerror=a.onerror=e=>status("sensor error: "+e.error.name);
  g.start(); a.start();
}catch(e){ status("use Chrome and the https address"); }

// ---- screen ----
async function goFull(){
  try{
    await document.documentElement.requestFullscreen();
    await screen.orientation.lock(screen.orientation.type);
  }catch(e){}
}
// the phone drops the wake lock when you leave the page, so ask again on return
async function stayAwake(){
  try{ if(!document.hidden) await navigator.wakeLock.request("screen"); }catch(e){}
}
stayAwake();
document.onvisibilitychange=stayAwake;
document.onfullscreenchange=()=>$("full").classList.toggle("on",!!document.fullscreenElement);
document.oncontextmenu=e=>e.preventDefault();

// ---- buttons ----
$("gyro").onclick=()=>{
  on=!on; center=true;
  $("gyro").textContent=on?"GYRO ON":"GYRO OFF"; $("gyro").classList.toggle("on",on);
  if(on) goFull();
};
$("full").onclick=()=>document.fullscreenElement?document.exitFullscreen():goFull();
$("center").onclick=()=>center=true;
$("shot").onclick=()=>send({shot:1});
$("look").onclick=()=>{ rmb=!rmb; $("look").textContent="RIGHT CLICK: "+(rmb?"ON":"OFF"); };
// tap for on, tap again for off
$("shake").onpointerdown=()=>{ shake=!shake; $("shake").classList.toggle("on",shake); };
$("shift").onpointerdown=()=>{ keys.shift=!keys.shift; $("shift").classList.toggle("on",keys.shift); };
// on only while held
for(const n of ["up","down","faster","slower"]){
  const set=v=>{ keys[n]=v; $(n).classList.toggle("on",v); };
  finger($(n),()=>set(true),()=>{},()=>set(false));
}

// ---- drag controls ----
// follow one finger on an element, even when it slides off the edge
function finger(el,down,move,up=()=>{}){
  let id=null;
  el.onpointerdown=e=>{ if(id!==null) return; id=e.pointerId; el.setPointerCapture(id); down(e); };
  el.onpointermove=e=>{ if(e.pointerId===id) move(e); };
  el.onpointerup=el.onpointercancel=el.onlostpointercapture=e=>{ if(e.pointerId===id){ id=null; up(); } };
}

// touchpad: drag to turn the camera
let lx=0, ly=0;
finger($("pad"),
  e=>{ touching=true; lx=e.clientX; ly=e.clientY; },
  e=>{ px+=e.clientX-lx; py+=e.clientY-ly; lx=e.clientX; ly=e.clientY; },
  ()=>touching=false);

// joystick: push past about a third to press W A S D
const stick=$("stick");
function tilt(x,y){
  keys.lf=x<-.35; keys.rt=x>.35; keys.fw=y<-.35; keys.bk=y>.35;
  const reach=stick.clientWidth/2-32;
  $("knob").style.transform=`translate(${x*reach}px,${y*reach}px)`;
}
function drag(e){
  const r=stick.getBoundingClientRect(), h=r.width/2;
  const x=(e.clientX-r.left-h)/h, y=(e.clientY-r.top-h)/h, len=Math.max(1,Math.hypot(x,y));
  tilt(x/len,y/len);
}
finger(stick,drag,drag,()=>tilt(0,0));

// zoom slider: up = zoom in, down = zoom out, stays where you leave it
function slide(e){
  const r=$("zoom").getBoundingClientRect();
  const f=Math.max(0,Math.min(1,(e.clientY-r.top-22)/(r.height-44)));
  zoom=Math.round((0.5-f)*40);       // -20 ... +20 scroll notches
  $("zknob").style.top=`calc(${f*100}% - ${f*44}px)`;
}
finger($("zoom"),slide,slide);
</script></body></html>"""

# ---------------- fake mouse and keyboard ----------------
user32 = ctypes.windll.user32
ULONG_PTR = ctypes.c_size_t

MOVE, RIGHT_DOWN, RIGHT_UP, WHEEL = 0x0001, 0x0008, 0x0010, 0x0800
SCANCODES = {"q": 0x10, "w": 0x11, "e": 0x12, "a": 0x1E, "s": 0x1F, "d": 0x20, "z": 0x2C,
             "c": 0x2E, "arrow_up": 0x48, "arrow_down": 0x50, "shift": 0x2A}
# control on the phone -> key on the PC
PHONE_KEYS = {"fw": "w", "bk": "s", "lf": "a", "rt": "d", "up": "e", "down": "q",
              "shift": "shift", "faster": "arrow_up", "slower": "arrow_down"}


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


# ---------------- game window ----------------
def roblox_focused():
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(user32.GetForegroundWindow(), buf, 256)
    return buf.value.strip().lower() == WINDOW_TITLE.lower()


def window_area():
    """Left, top, width, height of the window in front, without its title bar."""
    hwnd = user32.GetForegroundWindow()
    rect, origin = wintypes.RECT(), wintypes.POINT(0, 0)
    user32.GetClientRect(hwnd, ctypes.byref(rect))
    user32.ClientToScreen(hwnd, ctypes.byref(origin))
    return origin.x, origin.y, rect.right, rect.bottom


# ---------------- camera control ----------------
class State:
    held = set()           # keys currently pressed
    right = False          # right mouse button currently pressed
    roll0 = 0.0            # phone tilt that counts as level
    game_roll = 0.0        # estimated tilt of the game camera
    rx = ry = 0.0          # mouse movement not sent yet
    last_t = None
    last_msg = 0.0
    last_zoom = 0.0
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


def release_all():
    for name in list(s.held):
        set_key(name, False)
    if s.right:
        mouse(RIGHT_UP)
        s.right = False
    s.rx = s.ry = 0.0
    s.last_t = None
    s.shake_x = s.shake_y = s.walking = 0.0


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
    """Turn one message from the phone into mouse and key presses."""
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

    for control, name in PHONE_KEYS.items():
        set_key(name, m[control])

    if s.zoom is None:
        s.zoom = m["zoom"]
    if m["zoom"] != s.zoom and time.monotonic() - s.last_zoom > ZOOM_EVERY:
        step = 1 if m["zoom"] > s.zoom else -1
        mouse(WHEEL, data=120 * step)
        s.zoom += step
        s.last_zoom = time.monotonic()

    wob_x, wob_y = shake(m, dt)
    want_right = bool(m["rmb"] and (m["on"] or m["pt"] or m["px"] or m["py"]
                                    or m["shake"] or wob_x or wob_y))
    if want_right != s.right:
        if want_right:           # the click must land inside the game
            left, top, width, height = window_area()
            user32.SetCursorPos(left + width // 2, top + height // 2)
        mouse(RIGHT_DOWN if want_right else RIGHT_UP)
        s.right = want_right

    # touchpad and shake work with the gyro off too
    scale = PAD_SENS * m["sens"] / 700           # 700 = speed slider's starting value
    s.rx += m["px"] * scale + wob_x
    s.ry += m["py"] * scale + wob_y
    if m["on"]:
        # aim: measured against gravity, so it stays correct when the phone tilts
        gx, gy, gz = m["g"]
        yaw = gx * ux + gy * uy + gz * uz        # + = turning left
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
        mouse(MOVE, dx, dy)

    # tilt: hold Z / C until the game camera matches the phone
    err = roll - s.roll0 - s.game_roll if m["on"] else 0.0
    set_key("z", err > math.radians(1.5 if "z" in s.held else 6))
    set_key("c", err < -math.radians(1.5 if "c" in s.held else 6))
    s.game_roll += math.radians(TILT_SPEED) * dt * (("z" in s.held) - ("c" in s.held))


async def watchdog():
    # phone locked or Wi-Fi dropped: never leave a key stuck
    while True:
        await asyncio.sleep(0.1)
        if (s.held or s.right) and time.monotonic() - s.last_msg > 0.3:
            release_all()


# ---------------- picture ----------------
def open_screen():
    global screen
    screen = mss.mss()


# all screen grabs share this one thread and one grabber
capture_thread = ThreadPoolExecutor(max_workers=1, initializer=open_screen)


def grab():
    """Picture of the Roblox window only; None if it is not in front."""
    if not roblox_focused():
        return None
    left, top, width, height = window_area()
    if width < 10 or height < 10:
        return None
    raw = screen.grab({"left": left, "top": top, "width": width, "height": height})
    return Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")


def grab_jpeg():
    img = grab()
    if img is None:
        return None
    if img.width > VIEW_WIDTH:
        img = img.resize((VIEW_WIDTH, img.height * VIEW_WIDTH // img.width))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=VIEW_QUALITY)
    return out.getvalue()


def save_photo(img):
    folder = os.path.join(HERE, "shots")
    os.makedirs(folder, exist_ok=True)
    img.save(os.path.join(folder, f"shot_{int(time.time() * 1000)}.png"))


async def stream(ws, ready):
    """Send the next frame only after the phone shows the last one."""
    loop = asyncio.get_running_loop()
    while not ws.closed:
        await ready.wait()
        frame = await loop.run_in_executor(capture_thread, grab_jpeg)
        if frame:
            ready.clear()
            await ws.send_bytes(frame)
        await asyncio.sleep(0.01 if frame else 0.3)


async def take_photo(ws):
    img = await asyncio.get_running_loop().run_in_executor(capture_thread, grab)
    if img:
        await asyncio.to_thread(save_photo, img)
    await ws.send_str("photo saved on PC" if img else "click the Roblox window first")


# ---------------- web server ----------------
def local_ip():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.connect(("8.8.8.8", 80))      # sends nothing, only picks the network card
        return sock.getsockname()[0]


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
    tasks = [asyncio.create_task(stream(ws, ready))]
    try:
        async for msg in ws:
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                if "ready" in m:
                    ready.set()
                elif "shot" in m:      # in the background, so the controls keep working
                    tasks.append(asyncio.create_task(take_photo(ws)))
                else:
                    handle(m)
    finally:
        for task in tasks:
            task.cancel()
        release_all()
        print("Phone disconnected")
    return ws


async def main():
    user32.SetProcessDPIAware()
    cert, pkey = (os.path.join(HERE, n) for n in ("gyro_cert.pem", "gyro_key.pem"))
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
