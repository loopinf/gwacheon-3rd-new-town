"""저장소의 단일 HTML(라이브러리를 data: URI로 내장)을 Claude 아티팩트에 올릴 수 있는 형태로 바꾼다.

아티팩트 CSP는 data: 스크립트를 막으므로 <script src="data:..."> → 인라인 <script>, data: CSS 링크 → <style> 로 바꾼다.
원격 타일·원격 fetch도 막히므로 배경 지도는 페이지 안에 GeoJSON으로 내장해 두어야 한다(OSM 간략 배경).
폰트처럼 jsdelivr npm 경로는 허용된다.

사용: python3 tools/to_artifact.py hub/index.html /mnt/project-files/<지구>/hub.html [--search "검색 키워드"]
"""
import re, base64, sys, argparse
ap = argparse.ArgumentParser(); ap.add_argument("src"); ap.add_argument("dst"); ap.add_argument("--search")
a = ap.parse_args()
s = open(a.src, encoding="utf-8").read()
def js(m): return "<script>" + base64.b64decode(m.group(1)).decode("utf-8").replace("</script", "<\\/script") + "</script>"
def css(m): return "<style>" + base64.b64decode(m.group(1)).decode("utf-8") + "</style>"
s, n1 = re.subn(r'<script src="data:(?:application|text)/javascript;base64,([A-Za-z0-9+/=]+)"></script>', js, s)
s, n2 = re.subn(r'<link rel="stylesheet" href="data:text/css;base64,([A-Za-z0-9+/=]+)">', css, s)
s, n3 = re.subn(r'https://[^"\']*pretendard[^"\']*\.css',
                "https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css", s)
if a.search and "claude:search" not in s:
    s = s.replace("</title>", f'</title>\n<meta name="claude:search" content="{a.search}">', 1)
left = s.count('src="data:application/javascript') + s.count('src="data:text/javascript')
open(a.dst, "w", encoding="utf-8").write(s)
print(f"스크립트 {n1}, CSS {n2}, 폰트 {n3} 변환, 남은 data: 스크립트 {left}, {len(s)/1e6:.1f} MB → {a.dst}")
if left: sys.exit(1)
