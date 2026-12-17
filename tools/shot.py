"""헤드리스 크롬을 CDP로 조종해 페이지를 찍고 콘솔 오류를 모은다 (렌더링 검증용).

--virtual-time-budget 방식은 지도(requestAnimationFrame)가 멈춰 빈 화면이 찍히므로 쓰지 않는다. 실제 시간으로 기다린다.
필요: google-chrome(또는 --chrome 경로), pip websocket-client

사용:
  python3 tools/shot.py hub/index.html --out docs/shots --size 1280x1000 --size 390x844 \
      --step 'real:document.getElementById("viewReal").click()' --step 'real3d:document.getElementById("real3dBtn").click()' [--dark] [--wait 4]
각 --step 은 '이름:JS'. JS 실행 후 wait초 기다리고 <이름>-<폭>.png 로 저장. 콘솔 오류가 하나라도 있으면 종료 코드 1.
"""
import json, subprocess, time, sys, base64, urllib.request, os, argparse, pathlib
import websocket

class Chrome:
    def __init__(s, w, h, dark=False, chrome="google-chrome", port=9333):
        args = [chrome, "--headless=new", "--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                "--hide-scrollbars", f"--remote-debugging-port={port}", f"--window-size={w},{h}", "about:blank"]
        if dark: args[1:1] = ["--force-dark-mode", "--blink-settings=preferredColorScheme=0"]
        s.p = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(75):
            try: t = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=1)); break
            except Exception: time.sleep(.2)
        pg = [x for x in t if x["type"] == "page"][0]
        s.ws = websocket.create_connection(pg["webSocketDebuggerUrl"], max_size=None, suppress_origin=True); s.i = 0; s.errors = []
        s.cmd("Runtime.enable"); s.cmd("Page.enable"); s.cmd("Log.enable")
        s.cmd("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=w < 600)
    def cmd(s, m, **p):
        s.i += 1; s.ws.send(json.dumps({"id": s.i, "method": m, "params": p}))
        while True:
            r = json.loads(s.ws.recv()); m2 = r.get("method")
            if m2 == "Runtime.exceptionThrown": s.errors.append(json.dumps(r["params"]["exceptionDetails"], ensure_ascii=False)[:400])
            if m2 == "Runtime.consoleAPICalled" and r["params"]["type"] == "error":
                s.errors.append(" ".join(str(x.get("value", x.get("description", ""))) for x in r["params"]["args"])[:400])
            if m2 == "Log.entryAdded" and r["params"]["entry"]["level"] == "error": s.errors.append(r["params"]["entry"]["text"][:400])
            if r.get("id") == s.i: return r.get("result", r)
    def ev(s, js):
        r = s.cmd("Runtime.evaluate", expression=js, returnByValue=True, awaitPromise=True); return r.get("result", {}).get("value", r)
    def shot(s, path, full=False):
        p = {"format": "png"}
        if full:
            h = s.ev("document.documentElement.scrollHeight"); w = s.ev("document.documentElement.clientWidth")
            p.update(clip=dict(x=0, y=0, width=w, height=h, scale=1), captureBeyondViewport=True)
        pathlib.Path(path).write_bytes(base64.b64decode(s.cmd("Page.captureScreenshot", **p)["data"]))
    def close(s): s.p.kill()

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("page"); ap.add_argument("--out", required=True)
    ap.add_argument("--size", action="append", default=[]); ap.add_argument("--step", action="append", default=[])
    ap.add_argument("--dark", action="store_true"); ap.add_argument("--wait", type=float, default=4); ap.add_argument("--chrome", default="google-chrome")
    ap.add_argument("--ignore", action="append", default=[], help="이 문자열이 든 오류는 무시(예: 차단된 웹폰트 ERR_TUNNEL)")
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    url = a.page if "://" in a.page else pathlib.Path(a.page).resolve().as_uri()
    bad = 0
    for sz in a.size or ["1280x1000"]:
        w, h = map(int, sz.split("x")); c = Chrome(w, h, a.dark, a.chrome)
        try:
            c.cmd("Page.navigate", url=url); time.sleep(a.wait)
            c.shot(f"{a.out}/load-{w}.png")
            for st in a.step:
                name, js = st.split(":", 1); r = c.ev(js); time.sleep(a.wait)
                c.shot(f"{a.out}/{name}-{w}{'-dark' if a.dark else ''}.png"); print(f"{w}px {name}: {str(r)[:80]}")
            errs = [e for e in c.errors if not any(i in e for i in a.ignore)]
            print(f"{w}px 콘솔 오류 {len(errs)}건 (무시 {len(c.errors) - len(errs)})"); [print("  ", e) for e in errs]; bad += len(errs)
        finally: c.close()
    sys.exit(1 if bad else 0)

if __name__ == "__main__": main()
