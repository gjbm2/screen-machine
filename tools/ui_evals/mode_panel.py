"""mode_panel: the Room page's panel under the mode tiles (src/pages/Room/ModePanel.tsx) in a real browser, at a phone's
360 px, against a made-up room_service and renderer catalogue. Cut off from the house first (smconfig/isolate.py); it
serves the built page itself.

  python tools/ui_evals/mode_panel.py [--old] [--dist=DIR] [out dir]        (a Python with playwright)

It prints what it saw and sent, and leaves pictures 1-6.png in the out dir. --old: a room_service that keeps no scene
settings: the panel offers the scenes only, and the screen's card writes to the screen as it always did. --dist: another
build than dist/. (scene_settings_walk.py: the same panel on a real room_service.)
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from smconfig import isolate  # noqa: E402

isolate.isolate()                        # before anything else: nothing it runs can reach the house

import copy, json, tempfile, threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright

DIST = Path(next((a[7:] for a in sys.argv[1:] if a.startswith("--dist=")), REPO / "dist")).resolve()


class Built(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        p = Path(super().translate_path(path))
        return str(p if p.is_file() else DIST / "index.html")

    def log_message(self, *a):
        pass


threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", 5199), lambda *a: Built(*a, directory=str(DIST))).serve_forever,
                 daemon=True).start()
OLD = "--old" in sys.argv
OUT = Path(next((a for a in sys.argv[1:] if not a.startswith("--")), None) or tempfile.mkdtemp(prefix="mode-panel-"))
OUT.mkdir(parents=True, exist_ok=True)
R = str(REPO / "room_service/tests/golden") + "/"
st=json.load(open(R+"laptop_status.json")); modes=json.load(open(R+"laptop_modes.json")); desc=json.load(open(R+"laptop_describe.json"))
cur="fireside"
if not OLD: modes["modes"]["fireside"]["panel"]=["ambience.fire","nope.x"]
if not OLD: modes["modes"]["singalong"]["panel"]=[{"block":"karaoke"}]
def num(l,d=.5,**x): return {"type":"number","minimum":0,"maximum":1,"default":d,"x-ui":{"label":l,"step":.01,"widget":"slider",**x}}
plug={"fire_size":num("Fire size",group="Fire"),"crackle":num("Sparks",.4,group="Fire"),
 "add_log":{"type":"boolean","default":False,"x-ui":{"label":"Put a log on","widget":"button","group":"Fire"}},
 "style":{"type":"string","enum":["great_hall","brick"],"default":"brick","x-ui":{"label":"Fireplace","hidden":True}},
 "exposure":{"type":"number","minimum":.2,"maximum":3,"default":1,"x-ui":{"label":"Exposure","group":"Picture"}},
 "lift":num("Lift",group="Calibration/Flame motion"),"rim":num("Rim",group="Calibration/Colour"),"seed":{"type":"integer","default":-1,"x-ui":{"label":"Seed"}}}
sett={"fire_size":num("Fire size",ends=["Embers","Roaring"]),"crackle":num("Sparks",.4),
 "time":{"type":"string","enum":["follow","set"],"default":"follow","x-ui":{"label":"Changes by time of day","switch":{"on":"follow","off":"set"}}},
 "hour":{"type":"number","minimum":0,"maximum":24,"default":12,"x-ui":{"label":"Hour","step":1,"when":{"time":"set"}}},
 "wood":{"type":"string","enum":["oak","birch","apple_wood","ash","pine"],"default":"oak","x-ui":{"label":"Wood"}},
 "smoke":{"type":"string","enum":["low","mid","high"],"default":"low","x-ui":{"label":"Smoke"}},
 "add_log":{"type":"boolean","default":False,"x-ui":{"label":"Put a log on","widget":"button"}}}
names=[("log-fire","Log fire"),("log-fire-great-hall","Log fire, great hall"),("log-fire-victorian","Log fire, Victorian grate"),("log-fire-palace","Log fire, marble chimneypiece"),("log-fire-bonfire","Bonfire")]
tags={"auto":False,"modes":["fireside"]}
cat={"sources":[{"name":"log_fire","label":"Log fire","schema":{"type":"object","properties":plug}}],"transitions":[],"profiles":{},
 "presets":{"scenes":{n:{"label":l,"source":"log_fire","params":{},"tags":tags,"settings":(sett if n!="log-fire-bonfire" else {"fire_size":num("Bonfire size")})} for n,l in names},"transitions":{}}}
lib={"rev":"1","features":[],"sources":{"log_fire":{"label":"Log fire","basic":{}}},"scenes":[{"name":n,"label":l,"source":"log_fire","tags":tags,"in_auto":False,"thumb":None} for n,l in names],"transitions":[],"effects":[],"palettes":[]}
S={"scene":"log-fire","store":{},"log":[],"refuse":False}
def status():
    s=copy.deepcopy(st); s["mode"]["current"]=S.get("mode",cur); 
    s.pop("scene_settings", None)
    if not OLD: s["scene_settings"]=S["store"]
    v=s["screens"]["vj"]; v["desired"]={"live":{"scene":S["scene"],"auto":False}}; v["observed"].update(layer="live",phase="live",session="s1")
    return s
def handle(route):
    q=route.request; u=q.url; p=u.split("127.0.0.1:3999")[-1].split("?")[0]; m=q.method
    J=lambda o,c=200: route.fulfill(status=c,content_type="application/json",headers={"access-control-allow-origin":"*","access-control-allow-headers":"*","access-control-allow-methods":"*"},body=json.dumps(o))
    if m=="OPTIONS": return J({})
    b=q.post_data_json if m!="GET" and q.post_data else None
    if m!="GET": S["log"].append((m,p,b))
    if p=="/api/v1/status": return J(status())
    if p=="/api/v1/modes": return J(modes)
    if p=="/api/v1/mode": return J({"transition_id":"t-1"},202)
    if p=="/api/v1/catalog": return J(cat)
    if p=="/api/v1/library": return J(lib)
    if p=="/api/v1/room/describe": return J(desc)
    if p=="/healthz": return J({"ok":True})
    if p.startswith("/api/v1/scenes/"):
        if S["refuse"]: return J({"error":"bad_value","detail":"no"},400)
        sc=p.split("/")[4]; cur_=S["store"].setdefault(sc,{})
        if b.get("reset"): S["store"].pop(sc)
        else: cur_.update({k:v for k,v in b["set"].items() if k!="add_log"})
        return J({"scene":sc,"values":S["store"].get(sc,{})})
    if p.endswith("/cue"): S["scene"]=b["to"]; return J({"cue_id":"c"})
    if "/sessions/s1" in p or p.endswith("/look"): return J({"session":"s1","screen":"vj","current_scene":S["scene"],"room":{"id":"studio","role":"leader"},"auto":{"enabled":False},"fx":{"stack":[]},"direction":{}})
    return J({"error":"not_found"},404)
def scenes(pg):
    pg.get_by_test_id("scene-select").click(); n=pg.locator("[role=menuitem][data-scene]").count(); pg.keyboard.press("Escape"); return n
with sync_playwright() as pw:
    b=pw.chromium.launch(args=["--disable-gpu"]); 
    pg=b.new_page(viewport={"width":360,"height":780},device_scale_factor=2,has_touch=True)
    errs=[]; pg.on("pageerror",lambda e:errs.append(str(e))); 
    pg.route(lambda u: "5199" not in u or ("/api/" in u and "/src/" not in u), handle)
    pg.goto("http://127.0.0.1:5199/room?room=http://127.0.0.1:3999",wait_until="domcontentloaded",timeout=120000)
    P=pg.get_by_test_id("mode-panel"); P.wait_for(timeout=40000); pg.wait_for_timeout(1500)
    if OLD:
        pg.screenshot(path=OUT/"old.png",full_page=True); print("settings in the panel", P.locator("[data-param]").count(), "scenes", scenes(pg))
        pg.locator("[data-testid=fold-screens] h2 button").click(); pg.get_by_test_id("more-vj").click(); pg.get_by_test_id("settings-vj").get_by_role("button").first.click(); pg.wait_for_timeout(2000)
        c=pg.get_by_test_id("settings-vj"); S["log"].clear(); c.locator("[data-param=fire_size] [role=slider]").first.focus(); pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(900)
        print("the card sent", S["log"]); print("errors",errs, "pictures", OUT); b.close(); sys.exit(1 if errs else 0)
    P.screenshot(path=OUT/"1.png")
    print("overflow", pg.evaluate("document.documentElement.scrollWidth"), "look open", pg.locator("[data-testid=fold-look] h2 button").get_attribute("aria-expanded"))
    print("small", pg.evaluate("""[...document.querySelectorAll('[data-testid=mode-panel] button, [data-testid=mode-panel] select')].map(e=>[e.textContent.slice(0,20),Math.round(e.getBoundingClientRect().height)]).filter(x=>x[1]<44)"""))
    P.locator("[data-param=fire_size] [role=slider]").focus(); 
    for _ in range(6): pg.keyboard.press("ArrowRight")
    P.get_by_role("button",name="Hour: Changes by time of day").click(); P.get_by_role("button",name="Put a log on").click()
    pg.wait_for_timeout(700); P.locator("[data-target='ambience.fire'] button").first.click(); P.screenshot(path=OUT/"2.png")
    print("hour row", P.locator("[data-param=hour]").count(), "log btn disabled", P.get_by_role("button",name="Put a log on").is_disabled()); print(S["log"]); S["log"].clear()
    pg.wait_for_timeout(2800); print("rested", P.get_by_role("button",name="Put a log on").is_enabled())
    S["refuse"]=True; P.locator("select").first.select_option("2"); pg.wait_for_timeout(600); P.screenshot(path=OUT/"3.png"); print("reverted to", P.locator("select").first.input_value()); S["refuse"]=False
    P.get_by_role("button",name="Reset").click(); pg.wait_for_timeout(2500); print("reset", S["store"], P.get_by_role("button",name="Reset").count())
    S["store"]["log-fire"]={"fire_size":.83}
    # the screen card
    f=pg.locator("[data-testid=fold-screens] h2 button"); f.click(); pg.get_by_test_id("more-vj").click(); pg.get_by_test_id("settings-vj").get_by_role("button").first.click(); pg.wait_for_timeout(2500)
    c=pg.get_by_test_id("settings-vj"); c.screenshot(path=OUT/"4.png"); print("card params",[x.get_attribute("data-param") for x in c.locator("[data-param]").all()])
    print("card size", c.locator("[data-param=fire_size] input").input_value())
    S["log"].clear(); P.get_by_test_id("scene-select").click(); pg.locator("[role=menuitem][data-scene=log-fire-bonfire]").click(); pg.wait_for_timeout(100); P.screenshot(path=OUT/"5.png"); pg.wait_for_timeout(3500); P.screenshot(path=OUT/"6.png"); print(S["log"], P.get_by_test_id("scene-select").get_attribute("data-scene-on"))
    S["mode"]="singalong"; pg.wait_for_timeout(3500); print("karaoke", P.count(), pg.get_by_test_id("karaoke-block").count()); 
    # a hold on a tile lists the mode's scenes; its release picks nothing; a pick starts the mode on that scene; a tap is a tap
    pg.evaluate("scrollTo(0,0)"); cdp=pg.context.new_cdp_session(pg); T=pg.locator("[data-testid=mode-strip] [data-mode=fireside]"); L=pg.get_by_test_id("mode-scenes")
    sent=lambda: [x[2] for x in S["log"] if x[1]=="/api/v1/mode"]
    def finger(ms):
        r=T.bounding_box(); at=[{"x":r["x"]+r["width"]/2,"y":r["y"]+r["height"]/2}]
        cdp.send("Input.dispatchTouchEvent",{"type":"touchStart","touchPoints":at}); pg.wait_for_timeout(ms); cdp.send("Input.dispatchTouchEvent",{"type":"touchEnd","touchPoints":[]}); pg.wait_for_timeout(500)
    def mouse(ms): T.hover(); pg.mouse.down(); pg.wait_for_timeout(ms); pg.mouse.up(); pg.wait_for_timeout(500)
    bad=[]
    for how in (finger, mouse):
        S["log"].clear(); how(900)
        if L.count()!=1 or sent(): bad.append(f"{how.__name__} hold: list {L.count()}, sent {sent()}"); break
        pg.screenshot(path=OUT/f"hold-{how.__name__}.png"); n=L.locator("[data-scene]").count()
        L.locator("[data-scene=log-fire-bonfire]").click(); pg.wait_for_timeout(600)
        print(how.__name__, "hold: scenes", n, "sent", sent(), "list left", L.count())
        if L.count() or [x.get("scene") for x in sent()]!=["log-fire-bonfire"]: bad.append(f"{how.__name__} pick: {sent()}")
        S["log"].clear(); how(80); print(how.__name__, "tap: sent", sent())
        if L.count() or len(sent())!=1 or "scene" in sent()[0]: bad.append(f"{how.__name__} tap: {sent()}")
    if bad: print("HOLD FAILED", bad)
    print("errors",errs, "pictures", OUT); b.close()
    sys.exit(1 if errs or bad else 0)
