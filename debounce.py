class DurumFiltresi:
    

    def __init__(self, profil):
        self.onay_sure = profil["onay_sure"]
        self.toparlanma_sure = profil["toparlanma_sure"]
        self.toparlanma_canli = profil.get("toparlanma_canli", False)
        self.onayli = "NORMAL"
        self.aday = None
        self.aday_baslangic = None
        self.ayrilma_zamani = None  
        self.gecis_zamani = None    
        self.onceki_bitis = None    

    def _gereken_sure(self, durum):
        if durum == "NORMAL":
            return self.toparlanma_sure
        if durum == "DONMA":
            return 0  
        return self.onay_sure

    def isle(self, ham, simdi, canli=True):
        if (self.toparlanma_canli and self.onayli == "DONMA"
                and ham == "NORMAL" and not canli):
            ham = "DONMA"

        if ham == self.onayli:
            self.aday = None
            self.ayrilma_zamani = None
            return self.onayli

        if self.ayrilma_zamani is None:
            self.ayrilma_zamani = simdi

        if ham != self.aday:
            self.aday = ham
            self.aday_baslangic = simdi

        if simdi - self.aday_baslangic >= self._gereken_sure(ham):
            self.onayli = ham
            self.gecis_zamani = self.aday_baslangic
            self.onceki_bitis = self.ayrilma_zamani
            self.aday = None
            self.ayrilma_zamani = None

        return self.onayli