class DurumFiltresi:
    """Analizcinin anlık (ham) durumunu, yeterince uzun sürmüşse onaylı duruma çevirir."""

    def __init__(self, profil):
        self.onay_sure = profil["onay_sure"]
        self.toparlanma_sure = profil["toparlanma_sure"]
        self.onayli = "NORMAL"
        self.aday = None
        self.aday_baslangic = None
        self.gecis_zamani = None  # onaylanan son geçişin gerçek başlangıç anı

    def _gereken_sure(self, durum):
        if durum == "NORMAL":
            return self.toparlanma_sure
        if durum == "DONMA":
            return 0  # donma_sure zaten analizcide bekletildi
        return self.onay_sure

    def isle(self, ham, simdi):
        if ham == self.onayli:
            self.aday = None
            return self.onayli

        if ham != self.aday:
            self.aday = ham
            self.aday_baslangic = simdi

        if simdi - self.aday_baslangic >= self._gereken_sure(ham):
            self.onayli = ham
            self.gecis_zamani = self.aday_baslangic
            self.aday = None

        return self.onayli