import logging
import threading
import time
from logging.handlers import RotatingFileHandler

import uvicorn

import config
import database
import state
from analyzer import EkranAnalizci
from api import app
from capture import EkranYakalayici
from debounce import DurumFiltresi

KONTROL_ARALIGI = 1.0     # saniye
HOST = "0.0.0.0"          # telefonun yerel ağdan erişebilmesi için
PORT = 8000
EN_COK_ARDISIK_HATA = 5   # bu kadar art arda hatada yakalayıcı yeniden kurulur

log = logging.getLogger("fair")


def log_ayarla():
    bicim = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    log.setLevel(logging.INFO)

    konsol = logging.StreamHandler()
    konsol.setFormatter(bicim)

    dosya = RotatingFileHandler(
        "fair.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    dosya.setFormatter(bicim)

    log.addHandler(konsol)
    log.addHandler(dosya)


def durum_isle(durum, onceki_durum, olay_id, analizci, gecis_zamani, onceki_bitis):
    """Onaylı durum değiştiyse olayı kapatır/açar, yeni (onceki_durum, olay_id) döner."""
    if durum != onceki_durum:
        log.info("%s -> %s", onceki_durum, durum)

        if olay_id is not None:
            database.olay_bitir(olay_id, onceki_bitis)
            olay_id = None

        if durum != "NORMAL":
            # Donma için başlangıç, ekranın son değiştiği an; diğerleri için geçişin gerçek başı
            baslangic = analizci.degisim_zamani if durum == "DONMA" else gecis_zamani
            olay_id = database.olay_baslat(durum, baslangic)
            state.olay_kaydet(durum, baslangic)

        onceki_durum = durum

    return onceki_durum, olay_id


def izleme_dongusu(durdur: threading.Event):
    profil = config.PROFILLER[config.AKTIF_PROFIL]
    analizci = EkranAnalizci(profil)
    filtre = DurumFiltresi(profil)
    onceki_durum = "NORMAL"
    olay_id = None

    while not durdur.is_set():
        try:
            # MSS nesnesi bu thread içinde oluşturulmalı
            with EkranYakalayici() as yakalayici:
                ardisik_hata = 0

                while not durdur.is_set():
                    dongu_basi = time.time()

                    try:
                        frame = yakalayici.kare_al()
                        ham_durum = analizci.analiz_et(frame, dongu_basi)
                        ardisik_hata = 0
                    except Exception:
                        log.exception("Yakalama/analiz hatasi")
                        ham_durum = "HATA"
                        ardisik_hata += 1

                    try:
                        durum = filtre.isle(ham_durum, dongu_basi, analizci.canli_mi)
                        onceki_durum, olay_id = durum_isle(
                            durum, onceki_durum, olay_id, analizci,
                            filtre.gecis_zamani, filtre.onceki_bitis,
                        )
                        state.guncelle(durum, dongu_basi)
                    except Exception:
                        log.exception("Durum isleme/kayit hatasi")

                    if ardisik_hata >= EN_COK_ARDISIK_HATA:
                        raise RuntimeError("Art arda yakalama hatasi, yakalayici yenilenecek")

                    # Döngüyü sabit aralıkta tut
                    gecen = time.time() - dongu_basi
                    durdur.wait(max(0, KONTROL_ARALIGI - gecen))

        except Exception:
            log.exception("Izleme dongusu yeniden baslatiliyor")
            durdur.wait(3)

    # Program kapanırken açık olay varsa kapat
    if olay_id is not None:
        try:
            database.olay_bitir(olay_id, time.time())
        except Exception:
            log.exception("Kapanista olay kapatilamadi")


def main():
    log_ayarla()
    database.baslat()

    kapatilan = database.acik_olaylari_kapat(time.time())
    if kapatilan:
        log.warning("Onceki calismadan kalan %d acik olay kapatildi", kapatilan)

    durdur = threading.Event()
    thread = threading.Thread(target=izleme_dongusu, args=(durdur,), daemon=True)
    thread.start()

    try:
        uvicorn.run(app, host=HOST, port=PORT)  # reload=True kullanma
    finally:
        durdur.set()
        thread.join(timeout=5)


if __name__ == "__main__":
    main()