import ctypes
import time
from collections import deque

import cv2
import mss
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import config

PENCERE = "FAIR - Goruntu Isleme Demosu"
ESIK = config.FARK_ESIK   # fark eşiği (analyzer.py ile aynı)dem
ARALIK = 1.0   # main.py ile aynı: kareler arası karşılaştırma süresi (sn)
KERNEL = np.ones((3, 3), np.uint8)

# True: demo penceresi ekran yakalamada görünmez (Windows 10 2004+ / Windows 11).
# Çalışmazsa otomatik olarak sol üst 16:9 alana döner.
YAKALAMADAN_GIZLE = True

PROFIL = config.PROFILLER[config.AKTIF_PROFIL]
SATIR, SUTUN = config.IZGARA

# Renk paleti (RGB)
ARKA = (22, 24, 30)
KART = (34, 37, 46)
KART_ACIK = (58, 63, 78)
METIN = (236, 239, 245)
SOLUK = (150, 158, 176)
YESIL = (46, 204, 113)
TURUNCU = (243, 156, 18)
KIRMIZI = (231, 76, 60)
MAVI = (52, 152, 219)
KOYU = (20, 22, 28)

GAP = 12
UST_H = 54
BASLIK_H = 42
ALT_H = 132

# --- Ekran ve pencere ölçüleri -------------------------------------------------
DEMO_MONITOR_NO = 1   # demo hangi monitörde açılsın (ikinci monitör varsa 2)

with mss.MSS() as _m:
    MON = _m.monitors[config.MONITOR_NO]
    DEMO_MON = _m.monitors[DEMO_MONITOR_NO] if DEMO_MONITOR_NO < len(_m.monitors) else MON

_gen = MON["width"] // 2
SOL_UST = {"top": MON["top"], "left": MON["left"], "width": _gen, "height": _gen * 9 // 16}

# Yakalanan alan: main.py ile aynı olmalı
TEK_MONITOR_TAM = (not config.BOLGE) and DEMO_MON == MON and YAKALAMADAN_GIZLE
if config.BOLGE:
    ALAN = config.BOLGE
elif DEMO_MON != MON:
    ALAN = MON            # iki monitör: main.py gibi tüm monitörü izle
elif YAKALAMADAN_GIZLE:
    ALAN = MON            # gizleme çalışırsa tüm ekran (aşağıda doğrulanır)
else:
    ALAN = SOL_UST

if DEMO_MON == MON:
    # tek monitör: demo, ekranın sağ tarafında açılır
    PENCERE_X = SOL_UST["left"] + SOL_UST["width"] + 10
    PENCERE_Y = MON["top"]
    SERBEST_W = MON["width"] - SOL_UST["width"] - 20
else:
    # ikinci monitör: demo o monitörü kullanır
    PENCERE_X = DEMO_MON["left"]
    PENCERE_Y = DEMO_MON["top"]
    SERBEST_W = DEMO_MON["width"] - 20

pw_genislik = (SERBEST_W - 3 * GAP) // 2
pw_yukseklik = ((DEMO_MON["height"] - 80 - UST_H - ALT_H) // 3 - BASLIK_H - GAP) * 16 // 9
PW = min(pw_genislik, pw_yukseklik) // 2 * 2
PH = PW * 9 // 16
W = 2 * PW + 3 * GAP
H = UST_H + 3 * (BASLIK_H + PH + GAP) + ALT_H


# --- Fontlar --------------------------------------------------------------------
def font_yukle(boyut, kalin=False):
    adaylar = ["segoeuib.ttf", "arialbd.ttf"] if kalin else ["segoeui.ttf", "arial.ttf"]
    for ad in adaylar:
        try:
            return ImageFont.truetype(ad, boyut)
        except OSError:
            continue
    return ImageFont.load_default()


F_BASLIK = font_yukle(22, True)
F_PANEL = font_yukle(15, True)
F_ACIKLAMA = font_yukle(12)
F_METRIK = font_yukle(14)
F_METRIK_B = font_yukle(14, True)
F_DURUM = font_yukle(30, True)

PANEL_BILGI = [
    ("Orijinal", "Yakalanan ekran bölgesi"),
    ("Gri + Gaussian blur", "320×180'e küçültülür, renk atılır, gürültü yumuşar"),
    ("Kare farkı (absdiff)", "Şimdiki kare − 1 sn önceki kare (4× parlatıldı)"),
    ("Eşikleme", f"Fark > {ESIK} olan pikseller beyaz"),
    ("Aşınma (erosion)", "İmleç gibi küçük lekeler silinir"),
    ("Genişleme + 3×3 ızgara", "Yeşil hücre = canlı bölge"),
]


# --- Yardımcılar ------------------------------------------------------------------
def konum(k):
    sutun, satir = k % 2, k // 2
    x = GAP + sutun * (PW + GAP)
    y = UST_H + satir * (BASLIK_H + PH + GAP)
    return x, y


def gri_panel(img, interp=cv2.INTER_LINEAR):
    return cv2.cvtColor(cv2.resize(img, (PW, PH), interpolation=interp), cv2.COLOR_GRAY2BGR)


def hucre_durumlari(maske):
    """Maskeyi ızgaraya böler, her hücre için (satır, sütun, canlı mı) döner."""
    h, w = maske.shape
    sonuc = []
    for i in range(SATIR):
        for j in range(SUTUN):
            hucre = maske[i * h // SATIR:(i + 1) * h // SATIR,
                          j * w // SUTUN:(j + 1) * w // SUTUN]
            oran = 100 * np.count_nonzero(hucre) / hucre.size
            sonuc.append((i, j, oran > config.HUCRE_ESIK))
    return sonuc


def izgara_paneli(maske, durumlar):
    panel = gri_panel(maske, cv2.INTER_NEAREST)
    for i, j, canli_mi in durumlar:
        x1, x2 = j * PW // SUTUN, (j + 1) * PW // SUTUN
        y1, y2 = i * PH // SATIR, (i + 1) * PH // SATIR
        if canli_mi:
            kaplama = panel.copy()
            cv2.rectangle(kaplama, (x1, y1), (x2, y2), YESIL[::-1], -1)
            panel = cv2.addWeighted(kaplama, 0.35, panel, 0.65, 0)
        cizgi = YESIL if canli_mi else KART_ACIK
        cv2.rectangle(panel, (x1, y1), (x2 - 1, y2 - 1), cizgi[::-1], 2 if canli_mi else 1)
    return panel


def cubuk(d, x, cy, genislik, oran, esik_oran, renk):
    d.rounded_rectangle([x, cy - 5, x + genislik, cy + 5], radius=5, fill=KART_ACIK)
    oran = max(0.0, min(1.0, oran))
    if oran > 0:
        d.rounded_rectangle([x, cy - 5, x + max(10, int(genislik * oran)), cy + 5],
                            radius=5, fill=renk)
    if esik_oran is not None:
        ex = x + int(genislik * esik_oran)
        d.line([ex, cy - 9, ex, cy + 9], fill=METIN, width=2)


def tuval_ciz(paneller, m):
    tuval = np.full((H, W, 3), ARKA[::-1], np.uint8)
    for k, img in enumerate(paneller):
        x, yb = konum(k)
        y = yb + BASLIK_H
        tuval[y:y + PH, x:x + PW] = img
        cv2.rectangle(tuval, (x - 1, y - 1), (x + PW, y + PH), KART_ACIK[::-1], 1)

    pil = Image.fromarray(cv2.cvtColor(tuval, cv2.COLOR_BGR2RGB))
    d = ImageDraw.Draw(pil)

    # Üst başlık
    d.text((GAP + 4, UST_H // 2), "FAIR  ·  Görüntü İşleme Hattı",
           font=F_BASLIK, fill=METIN, anchor="lm")
    d.text((W - GAP - 4, UST_H // 2),
           f"Profil: {config.AKTIF_PROFIL}   ·   Karşılaştırma aralığı: {ARALIK:.0f} sn"
           f"   ·   Tam ekran: f   ·   Çıkış: q",
           font=F_ACIKLAMA, fill=SOLUK, anchor="rm")

    # Panel başlıkları
    for k, (baslik, aciklama) in enumerate(PANEL_BILGI):
        x, yb = konum(k)
        d.ellipse([x, yb + 3, x + 22, yb + 25], fill=MAVI)
        d.text((x + 11, yb + 14), str(k + 1), font=F_PANEL, fill=KOYU, anchor="mm")
        d.text((x + 32, yb + 14), baslik, font=F_PANEL, fill=METIN, anchor="lm")
        d.text((x + 2, yb + 33), aciklama, font=F_ACIKLAMA, fill=SOLUK, anchor="lm")

    # Alt gösterge paneli
    y_d = H - ALT_H
    d.rounded_rectangle([GAP, y_d, W - GAP, H - GAP], radius=10, fill=KART)

    rozet_w = 230
    rx = W - GAP - 16 - rozet_w
    x0 = GAP + 16
    bar_x = x0 + 130
    bar_w = rx - 20 - bar_x - 150
    deger_x = bar_x + bar_w + 14
    satirlar = [y_d + 22 + 26 * i for i in range(4)]

    # 1) Parlaklık
    renk = YESIL if m["parlaklik"] >= PROFIL["siyah_esik"] else KIRMIZI
    d.text((x0, satirlar[0]), "Parlaklık", font=F_METRIK, fill=SOLUK, anchor="lm")
    cubuk(d, bar_x, satirlar[0], bar_w, m["parlaklik"] / 255, PROFIL["siyah_esik"] / 255, renk)
    d.text((deger_x, satirlar[0]),
           f"{m['parlaklik']:.0f}  (siyah < {PROFIL['siyah_esik']})",
           font=F_METRIK_B, fill=renk, anchor="lm")

    # 2) Kontrast
    renk = YESIL if m["std"] >= PROFIL["tek_renk_std"] else KIRMIZI
    d.text((x0, satirlar[1]), "Kontrast (std)", font=F_METRIK, fill=SOLUK, anchor="lm")
    cubuk(d, bar_x, satirlar[1], bar_w, m["std"] / 64, PROFIL["tek_renk_std"] / 64, renk)
    d.text((deger_x, satirlar[1]),
           f"{m['std']:.1f}  (tek renk < {PROFIL['tek_renk_std']})",
           font=F_METRIK_B, fill=renk, anchor="lm")

    # 3) Canlı hücreler
    n = SATIR * SUTUN
    kutu = max(6, min(18, bar_w // n - 4))
    for idx, (_, _, canli_mi) in enumerate(m["durumlar"]):
        kx = bar_x + idx * (kutu + 4)
        d.rounded_rectangle([kx, satirlar[2] - kutu // 2, kx + kutu, satirlar[2] + kutu // 2],
                            radius=3, fill=YESIL if canli_mi else KART_ACIK)
    renk = YESIL if m["canli"] >= PROFIL["min_canli_hucre"] else TURUNCU
    d.text((x0, satirlar[2]), "Canlı hücre", font=F_METRIK, fill=SOLUK, anchor="lm")
    d.text((deger_x, satirlar[2]),
           f"{m['canli']}/{n}  (en az {PROFIL['min_canli_hucre']})",
           font=F_METRIK_B, fill=renk, anchor="lm")

    # 4) Hareketsiz süre
    oran = m["hareketsiz"] / PROFIL["donma_sure"]
    renk = KIRMIZI if oran >= 1 else (TURUNCU if oran > 0.05 else YESIL)
    d.text((x0, satirlar[3]), "Hareketsiz süre", font=F_METRIK, fill=SOLUK, anchor="lm")
    cubuk(d, bar_x, satirlar[3], bar_w, oran, None, renk)
    d.text((deger_x, satirlar[3]),
           f"{min(m['hareketsiz'], 999):.1f} / {PROFIL['donma_sure']} sn",
           font=F_METRIK_B, fill=renk, anchor="lm")

    # Durum rozeti
    ry1, ry2 = y_d + 14, H - GAP - 14
    d.rounded_rectangle([rx, ry1, rx + rozet_w, ry2], radius=12, fill=m["durum_renk"])
    yazi_renk = (255, 255, 255) if m["durum_renk"] == KIRMIZI else KOYU
    d.text((rx + rozet_w // 2, (ry1 + ry2) // 2 - 10), m["durum"],
           font=F_DURUM, fill=yazi_renk, anchor="mm")
    d.text((rx + rozet_w // 2, (ry1 + ry2) // 2 + 26), m["durum_aciklama"],
           font=F_ACIKLAMA, fill=yazi_renk, anchor="mm")

    return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)


# --- Pencereyi yakalamadan gizleme ------------------------------------------------
def yakalamadan_gizle():
    """Demo penceresini ekran yakalamadan çıkarır. Başarılıysa True döner."""
    try:
        user32 = ctypes.windll.user32
        user32.FindWindowW.restype = ctypes.c_void_p
        user32.SetWindowDisplayAffinity.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        hwnd = user32.FindWindowW(None, PENCERE)
        if not hwnd:
            return False
        return bool(user32.SetWindowDisplayAffinity(hwnd, 0x11))  # WDA_EXCLUDEFROMCAPTURE
    except Exception:
        return False


# --- Tuş kontrolü -----------------------------------------------------------------
tam_ekran = False


def tus_kontrol():
    """q: çık, f: tam ekran aç/kapat. Çıkılacaksa True döner."""
    global tam_ekran
    tus = cv2.waitKey(30) & 0xFF
    if tus == ord("f"):
        tam_ekran = not tam_ekran
        cv2.setWindowProperty(
            PENCERE, cv2.WND_PROP_FULLSCREEN,
            cv2.WINDOW_FULLSCREEN if tam_ekran else cv2.WINDOW_NORMAL,
        )
    return tus == ord("q")


# --- Ana döngü --------------------------------------------------------------------
with mss.MSS() as ekran:
    cv2.namedWindow(PENCERE, cv2.WINDOW_NORMAL | cv2.WINDOW_KEEPRATIO)
    cv2.resizeWindow(PENCERE, W, H)
    cv2.moveWindow(PENCERE, PENCERE_X, PENCERE_Y)
    cv2.waitKey(1)

    try:
        cv2.setWindowProperty(PENCERE, cv2.WND_PROP_TOPMOST, 1)  # her zaman üstte
    except Exception:
        pass

    gizli = YAKALAMADAN_GIZLE and yakalamadan_gizle()
    if TEK_MONITOR_TAM and not gizli:
        ALAN = SOL_UST   # gizleme çalışmadı: eski düzene dön
        print("Uyari: pencere yakalamadan gizlenemedi, sol ust alan izleniyor.")

    if ALAN == MON:
        alan_adi = "Tüm ekran"
    elif ALAN == SOL_UST:
        alan_adi = "Sol üst 16:9 alan"
    else:
        alan_adi = "Seçili bölge"
    PANEL_BILGI[0] = ("Orijinal",
                      f"İzlenen alan: {alan_adi}" + ("  ·  demo yakalamadan gizli" if gizli else ""))

    gecmis = deque()
    son_aktif = time.time()
    onceki_demo_durum = None

    while True:
        kare = cv2.cvtColor(np.array(ekran.grab(ALAN)), cv2.COLOR_BGRA2BGR)
        kucuk = cv2.resize(kare, (320, 180))
        gri = cv2.cvtColor(kucuk, cv2.COLOR_BGR2GRAY)
        gri = cv2.GaussianBlur(gri, (5, 5), 0)

        # Referans kare: yaklaşık 1 sn önceki kare
        simdi = time.time()
        gecmis.append((simdi, gri))
        while len(gecmis) > 1 and simdi - gecmis[1][0] >= ARALIK:
            gecmis.popleft()
        eski_zaman, eski = gecmis[0]

        if simdi - eski_zaman < ARALIK - 0.1:
            if tus_kontrol():
                break
            continue

        fark = cv2.absdiff(gri, eski)
        _, esik = cv2.threshold(fark, ESIK, 255, cv2.THRESH_BINARY)
        asinmis = cv2.erode(esik, KERNEL)
        genis = cv2.dilate(asinmis, KERNEL, iterations=2)

        durumlar = hucre_durumlari(genis)
        canli = sum(1 for _, _, c in durumlar if c)
        parlaklik = float(gri.mean())
        std = float(gri.std())

        if parlaklik < PROFIL["siyah_esik"]:
            durum, renk, aciklama = "SİYAH EKRAN", KIRMIZI, "Parlaklık eşiğin altında"
        elif std < PROFIL["tek_renk_std"]:
            durum, renk, aciklama = "TEK RENK", KIRMIZI, "Görüntüde kontrast yok"
        elif canli >= PROFIL["min_canli_hucre"]:
            son_aktif = simdi
            durum, renk, aciklama = "NORMAL", YESIL, "Ekran canlı"
        elif simdi - son_aktif >= PROFIL["donma_sure"]:
            durum, renk, aciklama = "DONMA", KIRMIZI, f"{PROFIL['donma_sure']} sn hareket yok"
        else:
            durum, renk, aciklama = "HAREKETSİZ", TURUNCU, "Donma sayacı işliyor"

        if durum != onceki_demo_durum:
            print(time.strftime("%H:%M:%S"), "DEMO:", onceki_demo_durum, "->", durum, flush=True)
            onceki_demo_durum = durum

        paneller = [
            cv2.resize(kare, (PW, PH), interpolation=cv2.INTER_AREA),
            gri_panel(gri),
            cv2.resize(cv2.applyColorMap(cv2.convertScaleAbs(fark, alpha=4),
                                         cv2.COLORMAP_INFERNO), (PW, PH)),
            gri_panel(esik, cv2.INTER_NEAREST),
            gri_panel(asinmis, cv2.INTER_NEAREST),
            izgara_paneli(genis, durumlar),
        ]

        tuval = tuval_ciz(paneller, {
            "parlaklik": parlaklik, "std": std, "durumlar": durumlar, "canli": canli,
            "hareketsiz": simdi - son_aktif if canli < PROFIL["min_canli_hucre"] else 0.0,
            "durum": durum, "durum_renk": renk, "durum_aciklama": aciklama,
        })
        cv2.imshow(PENCERE, tuval)

        if tus_kontrol():
            break

cv2.destroyAllWindows()