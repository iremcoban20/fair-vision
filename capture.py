import cv2
import mss
import numpy as np

import config


class EkranYakalayici:
    def __enter__(self):
        self.ekran = mss.mss()
        self.monitor = config.BOLGE or self.ekran.monitors[config.MONITOR_NO]
        return self

    def __exit__(self, *args):
        self.ekran.close()

    def kare_al(self):
        kare = np.array(self.ekran.grab(self.monitor))
        return cv2.cvtColor(kare, cv2.COLOR_BGRA2BGR)