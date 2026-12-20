import cv2
import numpy as np

import config


class EkranAnalizci:
    def __init__(self, profil):
        self.siyah_esik = profil["siyah_esik"]
        self.donma_sure = profil["donma_sure"]
        self.tek_renk_std = profil["tek_renk_std"]
        self.min_canli_hucre = profil["min_canli_hucre"]
        self.satir, self.sutun = config.IZGARA
        self.hucre_esik = config.HUCRE_ESIK
        self.onceki = None
        self.degisim_zamani = None
        self.canli_mi = False   # son karede ekran gerçekten hareketli miydi
        self.kernel = np.ones((3, 3), np.uint8)

    def canli_hucre_say(self, maske):
        """Maskeyi ızgaraya böler, değişim yüzdesi eşiği aşan hücreleri sayar."""
        h, w = maske.shape
        sayac = 0
        for i in range(self.satir):
            for j in range(self.sutun):
                hucre = maske[
                    i * h // self.satir:(i + 1) * h // self.satir,
                    j * w // self.sutun:(j + 1) * w // self.sutun,
                ]
                if 100 * np.count_nonzero(hucre) / hucre.size > self.hucre_esik:
                    sayac += 1
        return sayac

    def analiz_et(self, frame, simdi):
        self.canli_mi = False

        gri = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gri = cv2.resize(gri, (320, 180))
        gri = cv2.GaussianBlur(gri, (5, 5), 0)

        # 1) Siyah ekran
        if gri.mean() < self.siyah_esik:
            self.onceki = gri
            return "SIYAH_EKRAN"

        # 2) Tek renk (beyaz/mavi ekran, boş arka plan)
        if gri.std() < self.tek_renk_std:
            self.onceki = gri
            return "TEK_RENK"

        # 3) Donma: kare farkı + eşikleme + aşınma + genişleme + ızgara
        if self.onceki is None:
            self.onceki = gri
            self.degisim_zamani = simdi
            self.canli_mi = True
            return "NORMAL"

        if self.degisim_zamani is None:
            self.degisim_zamani = simdi

        fark = cv2.absdiff(gri, self.onceki)
        self.onceki = gri

        _, esik = cv2.threshold(fark, config.FARK_ESIK, 255, cv2.THRESH_BINARY)
        temiz = cv2.dilate(cv2.erode(esik, self.kernel), self.kernel, iterations=2)

        canli = self.canli_hucre_say(temiz)
        # print("canli hucre:", canli)   # ayar yaparken yorumu kaldır

        if canli >= self.min_canli_hucre:
            self.degisim_zamani = simdi
            self.canli_mi = True
            return "NORMAL"

        if simdi - self.degisim_zamani >= self.donma_sure:
            return "DONMA"
        return "NORMAL"