package com.example.fair

import com.google.gson.annotations.SerializedName

data class SonOlay(
    val tur: String,
    val zaman: Double
)

data class DurumYaniti(
    val durum: String,
    @SerializedName("son_kontrol") val sonKontrol: Double?,
    @SerializedName("son_olay") val sonOlay: SonOlay?,
    val profil: String? = null   // PC tarafına eklenince dolacak
)

data class Olay(
    val id: Int,
    val tur: String,
    val baslangic: Double,
    val bitis: Double?
)

data class Rapor(
    val saat: Int,
    @SerializedName("kesinti_sayisi") val kesintiSayisi: Int,
    @SerializedName("toplam_kesinti_sn") val toplamKesintiSn: Double,
    @SerializedName("uptime_yuzde") val uptimeYuzde: Double
)