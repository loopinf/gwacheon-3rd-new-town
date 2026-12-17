from PIL import Image, ImageDraw, ImageFont, ImageFilter
import os, textwrap

BASE = os.path.expanduser("~/workspace/shorts-gwacheon")
BG = os.path.join(BASE, "media-generation-bg-0-1b162782-5e98-47f3-8379-5c0381ce77fd.webp")
W, H = 1080, 1920
BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"

slides = [
    ("과천 3기 신도시", "지금 어디까지 왔을까요?"),
    ("뉴스엔 잘 안 나오지만", "현장에서는 조금씩\n움직이고 있습니다"),
    ("현재 단계", "3구역 지장물 해체 진행 중\n부지조성 본격 착공\n공식 발표는 아직 미확인"),
    ("일정", "첫 분양 2029년 계획\n준공 목표 2030년"),
    ("작은 변화까지", "보상 공고 · 입찰\n위례과천선 심의까지\n계속 정리해 드릴게요"),
    ("자세한 타임라인은", "설명란 링크에서\n확인하세요"),
]

bg = Image.open(BG).convert("RGB")
# center-crop to 9:16
scale = max(W / bg.width, H / bg.height)
bg = bg.resize((int(bg.width * scale), int(bg.height * scale)))
x = (bg.width - W) // 2; y = (bg.height - H) // 2
bg = bg.crop((x, y, x + W, y + H)).filter(ImageFilter.GaussianBlur(2))

for i, (title, body) in enumerate(slides):
    img = bg.copy()
    overlay = Image.new("RGBA", (W, H), (10, 18, 32, 150))
    img = Image.alpha_composite(img.convert("RGBA"), overlay)
    d = ImageDraw.Draw(img)
    # top label
    f_label = ImageFont.truetype(BOLD, 44)
    d.rounded_rectangle([60, 90, 470, 170], radius=40, fill=(37, 99, 235, 255))
    d.text((95, 108), "과천과천지구", font=f_label, fill="white")
    # title
    f_title = ImageFont.truetype(BOLD, 96)
    d.multiline_text((W/2, 700), title, font=f_title, fill="white", anchor="mm", align="center", spacing=16)
    # divider
    d.rounded_rectangle([W/2-70, 800, W/2+70, 812], radius=6, fill=(96, 165, 250, 255))
    # body
    f_body = ImageFont.truetype(REG, 68)
    d.multiline_text((W/2, 1080), body, font=f_body, fill=(226, 232, 240), anchor="mm", align="center", spacing=24)
    # footer
    f_foot = ImageFont.truetype(REG, 40)
    d.text((W/2, H-110), "2026년 12월 12일 기준 · 과천시·국토부·LH 자료 종합", font=f_foot, fill=(148, 163, 184), anchor="mm")
    img.convert("RGB").save(os.path.join(BASE, f"slide{i}.jpg"), quality=90)
print("slides done")
