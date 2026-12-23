from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

import auth
import config
import database
import state

app = FastAPI(title="FAIR Ekran Izleme")

_sema = HTTPBearer(auto_error=False)
KULLANICI_ADI_DESENI = r"^[A-Za-z0-9_.-]{3,32}$"


class GirisIstegi(BaseModel):
    kullanici_adi: str = Field(min_length=1, max_length=64)
    parola: str = Field(min_length=1, max_length=128)


class KayitIstegi(BaseModel):
    kullanici_adi: str = Field(pattern=KULLANICI_ADI_DESENI)
    parola: str = Field(min_length=8, max_length=128)
    kayit_kodu: str = Field(min_length=1, max_length=64)


class CozumIstegi(BaseModel):
    aciklama: Optional[str] = Field(default=None, max_length=300)


def oturum_gerekli(kimlik: Optional[HTTPAuthorizationCredentials] = Depends(_sema)):
    basliklar = {"WWW-Authenticate": "Bearer"}
    if kimlik is None:
        raise HTTPException(status_code=401, detail="Giriş gerekli", headers=basliklar)
    kullanici = auth.token_dogrula(kimlik.credentials)
    if kullanici is None:
        raise HTTPException(status_code=401, detail="Oturum geçersiz", headers=basliklar)
    kullanici["token"] = kimlik.credentials
    return kullanici


def yetkili_gerekli(kullanici: dict = Depends(oturum_gerekli)):
    if kullanici["rol"] != "yetkili":
        raise HTTPException(status_code=403, detail="Bu işlem için yetkin yok")
    return kullanici


def _istemci(request: Request) -> str:
    return request.client.host if request.client else "bilinmiyor"


# --- Kimlik ---------------------------------------------------------------------
@app.post("/auth/kayit", status_code=201)
def kayit(istek: KayitIstegi, request: Request):
    anahtar = f"kayit:{_istemci(request)}"
    kalan = auth.kilit_kalan_sure(anahtar)
    if kalan:
        raise HTTPException(status_code=429, detail=f"Çok fazla hatalı deneme. {kalan} sn sonra tekrar dene.")

    rol = auth.kod_rolu(istek.kayit_kodu)
    if rol is None:
        auth.hatali_deneme_kaydet(anahtar)
        raise HTTPException(status_code=403, detail="Kayıt kodu hatalı")

    kullanici_id = auth.kullanici_olustur(istek.kullanici_adi, istek.parola, rol)
    if kullanici_id is None:
        raise HTTPException(status_code=409, detail="Bu kullanıcı adı zaten alınmış")

    auth.hatali_deneme_temizle(anahtar)
    return {
        "token": auth.oturum_ac(kullanici_id),
        "kullanici_adi": istek.kullanici_adi,
        "rol": rol,
    }


@app.post("/auth/giris")
def giris(istek: GirisIstegi, request: Request):
    anahtar = f"giris:{_istemci(request)}"
    kalan = auth.kilit_kalan_sure(anahtar)
    if kalan:
        raise HTTPException(status_code=429, detail=f"Çok fazla hatalı deneme. {kalan} sn sonra tekrar dene.")

    kullanici = auth.parola_dogrula(istek.kullanici_adi, istek.parola)
    if kullanici is None:
        auth.hatali_deneme_kaydet(anahtar)
        raise HTTPException(status_code=401, detail="Kullanıcı adı veya parola hatalı")

    auth.hatali_deneme_temizle(anahtar)
    return {
        "token": auth.oturum_ac(kullanici["id"]),
        "kullanici_adi": kullanici["kullanici_adi"],
        "rol": kullanici["rol"],
    }


@app.post("/auth/cikis", status_code=204)
def cikis(kullanici: dict = Depends(oturum_gerekli)):
    auth.oturum_kapat(kullanici["token"])


@app.get("/auth/ben")
def ben(kullanici: dict = Depends(oturum_gerekli)):
    return {"kullanici_adi": kullanici["kullanici_adi"], "rol": kullanici["rol"]}


# --- İzleme verisi (giriş gerekli) ---------------------------------------------------
@app.get("/status", dependencies=[Depends(oturum_gerekli)])
def durum():
    veri = state.oku()
    veri["profil"] = config.AKTIF_PROFIL
    return veri


@app.get("/arizalar", dependencies=[Depends(oturum_gerekli)])
def arizalar():
    return database.aktif_arizalari_getir()


@app.post("/arizalar/{olay_id}/coz")
def ariza_coz(olay_id: int, istek: CozumIstegi, kullanici: dict = Depends(yetkili_gerekli)):
    sonuc = database.ariza_coz(olay_id, kullanici["kullanici_adi"], istek.aciklama)
    if sonuc == "yok":
        raise HTTPException(status_code=404, detail="Arıza bulunamadı")
    if sonuc == "zaten":
        raise HTTPException(status_code=409, detail="Bu arıza zaten kapatılmış")
    if sonuc == "suruyor":
        raise HTTPException(status_code=409, detail="Sorun hâlâ sürüyor, düzeldikten sonra kapatılabilir")
    return {"tamam": True}


@app.get("/events", dependencies=[Depends(oturum_gerekli)])
def olaylar(limit: int = 50):
    return database.olaylari_getir(limit)


@app.get("/report", dependencies=[Depends(oturum_gerekli)])
def rapor(saat: int = 24):
    return database.rapor(saat)