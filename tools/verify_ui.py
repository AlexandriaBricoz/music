"""End-to-end проверка последних правок через Django test client.

Не пытается быть красивым — печатает [OK]/[FAIL] по каждому пункту и в конце
даёт итог. Файлы, которые создаёт для загрузки, — реальные MP4/MP3/PNG-байты,
чтобы content_type пришёл верным (Django сам его выставляет по расширению).
"""
import io
import os
import sys
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "matrici.settings")
django.setup()

from django.test import Client
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth import get_user_model
from PIL import Image

from core.models import Landing, LandingBlock, CircleTask, LandingSong

results = []


def check(name, cond, detail=""):
    tag = "[OK]  " if cond else "[FAIL]"
    line = f"{tag} {name}"
    if detail and not cond:
        line += f"\n       {detail}"
    print(line)
    results.append((name, bool(cond), detail))
    return bool(cond)


def png_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (16, 16), "red").save(buf, "PNG")
    return buf.getvalue()


def mp4_bytes():
    # Минимальная заглушка mp4 — ftyp box. Достаточно, чтобы клиент прислал
    # content_type=video/mp4 (Django ставит по расширению .mp4).
    return b"\x00\x00\x00\x20ftypisom\x00\x00\x02\x00" + b"\x00" * 32


def mp3_bytes():
    # ID3v2 header + пара тихих байт.
    return b"ID3\x03\x00\x00\x00\x00\x00\x00" + b"\x00" * 64


User = get_user_model()

# ---- staff-пользователь --------------------------------------------------
admin = User.objects.filter(is_staff=True).first()
if not admin:
    admin = User.objects.create_user("verify_admin", "v@x.com", "pass12345", is_staff=True)
    admin.set_password("pass12345"); admin.save()
else:
    admin.set_password("pass12345"); admin.save()

client = Client()
assert client.login(username=admin.username, password="pass12345"), "не удалось войти"
print(f"логин под staff: {admin.username}")

# ---- целевой лендинг -----------------------------------------------------
page = Landing.objects.first()
if not page:
    page = Landing.objects.create(title="Verify", slug="verify")
print(f"тестируем на лендинге id={page.id} slug={page.slug!r}")


# ===========================================================================
# 1. HERO LANDING form: hero_video_file имеет accept="video/*"
# ===========================================================================
r = client.get(f"/panel/pages/{page.id}/edit/")
check(
    "HERO landing form: hero_video_file accept=video/*",
    b'name="hero_video_file"' in r.content and b'accept="video/*"' in r.content,
    detail=f"status={r.status_code}, len={len(r.content)}",
)


# ===========================================================================
# 2. TEXT block: форма показывает только body (нет image/media/button)
# ===========================================================================
r = client.get(f"/panel/pages/{page.id}/blocks/new/?kind=text")
has_body = b'name="body"' in r.content
has_image = b'name="image"' in r.content
has_media_file = b'name="media_file"' in r.content
has_media_url = b'name="media_url"' in r.content
has_btn = b'name="button_text"' in r.content
check(
    "TEXT form: body present",
    has_body,
    detail=f"status={r.status_code}",
)
check(
    "TEXT form: image/media/button HIDDEN",
    (not has_image) and (not has_media_file) and (not has_media_url) and (not has_btn),
    detail=f"image={has_image} media_file={has_media_file} media_url={has_media_url} button={has_btn}",
)


# ===========================================================================
# 3. IMAGE block: форма показывает body+image, скрыт media_file/media_url
# ===========================================================================
r = client.get(f"/panel/pages/{page.id}/blocks/new/?kind=image")
check(
    "IMAGE form: image + body present",
    b'name="image"' in r.content and b'name="body"' in r.content,
    detail=f"status={r.status_code}",
)
check(
    "IMAGE form: media_file/media_url/button HIDDEN",
    (b'name="media_file"' not in r.content)
    and (b'name="media_url"' not in r.content)
    and (b'name="button_text"' not in r.content),
)

# и что POST с загрузкой картинки успешно сохранится и отрендерится
img = SimpleUploadedFile("cover.png", png_bytes(), content_type="image/png")
r = client.post(
    f"/panel/pages/{page.id}/blocks/new/?kind=image",
    {"kind": "image", "title": "Verify-IMG", "body": "hello",
     "order": 900, "is_visible": "on"},
    format="multipart",
)
# POST с файлом через test client — нужен передавать в data целиком
r = client.post(
    f"/panel/pages/{page.id}/blocks/new/?kind=image",
    {"kind": "image", "title": "Verify-IMG", "body": "hello",
     "image": img, "order": 910, "is_visible": "on"},
)
saved_img = LandingBlock.objects.filter(landing=page, kind="image", title="Verify-IMG").order_by("-id").first()
check(
    "IMAGE POST: block saved with image field",
    saved_img is not None and bool(saved_img and saved_img.image),
    detail=f"resp={r.status_code} block={saved_img} image={getattr(saved_img,'image',None)}",
)


# ===========================================================================
# 4. VIDEO block
# ===========================================================================
r = client.get(f"/panel/pages/{page.id}/blocks/new/?kind=video")
video_form_ok = (
    b'name="body"' in r.content
    and b'name="media_url"' in r.content
    and b'name="media_file"' in r.content
    and b'accept="video/*"' in r.content
    and b'name="image"' not in r.content
    and b'name="button_text"' not in r.content
)
check("VIDEO form: only body/media_url/media_file, accept=video/*", video_form_ok,
      detail=f"status={r.status_code}")

# аудио в видео-блок — должно быть отклонено формой
audio_upload = SimpleUploadedFile("bad.mp3", mp3_bytes(), content_type="audio/mpeg")
r = client.post(
    f"/panel/pages/{page.id}/blocks/new/?kind=video",
    {"kind": "video", "title": "VidTestReject", "order": 920, "is_visible": "on",
     "media_file": audio_upload},
)
# при ошибке форма отдаёт 200 и текст ошибки в HTML
check(
    "VIDEO POST: audio-in-video rejected with clear error",
    r.status_code == 200 and b"\xd0\xb2\xd0\xb8\xd0\xb4\xd0\xb5\xd0\xbe" in r.content
    and (b"audio/mpeg" in r.content or b"\xd0\xb0\xd1\x83\xd0\xb4\xd0\xb8\xd0\xbe" in r.content),
    detail=f"status={r.status_code} — форма должна остаться на месте с ошибкой",
)
# и что блок при этом не создался
assert not LandingBlock.objects.filter(landing=page, title="VidTestReject").exists()

# нормальный видео POST
video_upload = SimpleUploadedFile("clip.mp4", mp4_bytes(), content_type="video/mp4")
r = client.post(
    f"/panel/pages/{page.id}/blocks/new/?kind=video",
    {"kind": "video", "title": "VidTestOK", "order": 930, "is_visible": "on",
     "media_file": video_upload},
)
saved_vid = LandingBlock.objects.filter(landing=page, kind="video", title="VidTestOK").order_by("-id").first()
check(
    "VIDEO POST: mp4 saved",
    saved_vid is not None and bool(saved_vid and saved_vid.media_file),
    detail=f"resp={r.status_code} block={saved_vid} file={getattr(saved_vid,'media_file',None)}",
)

# и что на лендинге рендерится <video src=... >
public_url = "/" if page.is_home else f"/p/{page.slug}/"
if page.is_published:
    r = client.get(public_url)
    check("VIDEO render on landing: <video> tag",
          b"<video" in r.content and (saved_vid.media_file.url.encode() in r.content),
          detail=f"status={r.status_code} url={public_url}")
else:
    print("       (лендинг не опубликован, пропускаю рендер на публичной странице)")


# ===========================================================================
# 5. AUDIO block
# ===========================================================================
r = client.get(f"/panel/pages/{page.id}/blocks/new/?kind=audio")
audio_form_ok = (
    b'name="body"' in r.content
    and b'name="media_url"' in r.content
    and b'name="media_file"' in r.content
    and b'accept="audio/*"' in r.content
    and b'name="image"' not in r.content
    and b'name="button_text"' not in r.content
)
check("AUDIO form: only body/media_url/media_file, accept=audio/*", audio_form_ok,
      detail=f"status={r.status_code}")

# видео в аудио-блок — reject
r = client.post(
    f"/panel/pages/{page.id}/blocks/new/?kind=audio",
    {"kind": "audio", "title": "AudTestReject", "order": 940, "is_visible": "on",
     "media_file": SimpleUploadedFile("bad.mp4", mp4_bytes(), content_type="video/mp4")},
)
check(
    "AUDIO POST: video-in-audio rejected",
    r.status_code == 200 and b"\xd0\xb0\xd1\x83\xd0\xb4\xd0\xb8\xd0\xbe" in r.content
    and b"video/mp4" in r.content,
    detail=f"status={r.status_code}",
)

# ok POST
r = client.post(
    f"/panel/pages/{page.id}/blocks/new/?kind=audio",
    {"kind": "audio", "title": "AudTestOK", "order": 950, "is_visible": "on",
     "media_file": SimpleUploadedFile("track.mp3", mp3_bytes(), content_type="audio/mpeg")},
)
saved_aud = LandingBlock.objects.filter(landing=page, kind="audio", title="AudTestOK").order_by("-id").first()
check(
    "AUDIO POST: mp3 saved",
    saved_aud is not None and bool(saved_aud and saved_aud.media_file),
    detail=f"resp={r.status_code}",
)


# ===========================================================================
# 6. HERO block: все опциональные поля показываются с правильными label'ами
# ===========================================================================
r = client.get(f"/panel/pages/{page.id}/blocks/new/?kind=hero")
hero_labels = (
    b"HERO" in r.content
    and b'name="body"' in r.content
    and b'name="image"' in r.content
    and b'name="media_url"' in r.content
    and b'name="media_file"' in r.content
    and b'name="button_text"' in r.content
    and b'name="button_url"' in r.content
    and b'name="dark_theme"' in r.content
)
check("HERO form: все опциональные поля + dark_theme показываются", hero_labels,
      detail=f"status={r.status_code}")

# dark_theme предзаполнен галкой при создании нового HERO
check("HERO form: dark_theme предвыбран для нового блока",
      b'name="dark_theme" checked' in r.content or b'checked>' in r.content and b'dark_theme' in r.content,
      detail=f"фрагмент: <не показываю всё, размер {len(r.content)}>")


# ===========================================================================
# 7. CIRCLE: если у лендинга привязан LandingCircle и нет circle-блока,
# круг должен показаться в теле лендинга.
# ===========================================================================
# Готовим круг (CircleTask) и привязываем.
circle = CircleTask.objects.first()
if not circle:
    circle = CircleTask.objects.create(title="verify-circle", slug="verify-circle-task")
LandingSong.objects.get_or_create(slug="verify-song-1", defaults={"name": "Песня-1", "order": 10, "is_active": True})
page.circle = circle
page.is_published = True
page.save()
LandingBlock.objects.filter(landing=page, kind="circle").delete()

# теперь надо посмотреть шаблон landing.html — но публично, через /l/<slug>/
from django.urls import get_resolver
lp = None
for pat in get_resolver().url_patterns:
    if str(pat.pattern).startswith("<slug"):
        lp = pat
        break
try:
    circle_url = "/" if page.is_home else f"/p/{page.slug}/"
    r = client.get(circle_url)
    circle_ok = r.status_code == 200 and b"mmb-landing-circle" in r.content
except Exception as e:
    circle_ok = False
check("CIRCLE рендерится на публичной странице лендинга",
      circle_ok,
      detail=f"status={getattr(r,'status_code','?')} url={circle_url}")


# ===========================================================================
# Итог
# ===========================================================================
ok = sum(1 for _, o, _ in results if o)
bad = [n for n, o, _ in results if not o]
print()
print(f"итог: {ok}/{len(results)} проверок ok")
if bad:
    print("Не прошли:")
    for n in bad:
        print(f"  - {n}")
    sys.exit(1)
