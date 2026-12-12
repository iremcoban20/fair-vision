from fastapi import FastAPI

import database
import state

app = FastAPI(title="FAIR Ekran Izleme")


@app.get("/status")
def durum():
    return state.oku()


@app.get("/events")
def olaylar(limit: int = 50):
    return database.olaylari_getir(limit)


@app.get("/report")
def rapor(saat: int = 24):
    return database.rapor(saat)