package com.example.fair

import android.os.SystemClock
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

class DurumViewModel : ViewModel() {

    private val _durum = MutableStateFlow<DurumYaniti?>(null)
    val durum: StateFlow<DurumYaniti?> = _durum

    private val _hata = MutableStateFlow<String?>(null)
    val hata: StateFlow<String?> = _hata

    private val _veriEski = MutableStateFlow(false)
    val veriEski: StateFlow<Boolean> = _veriEski

    private var sonGorulenKontrol: Double? = null
    private var sonDegisim = SystemClock.elapsedRealtime()

    suspend fun yenile() {
        try {
            val yanit = ApiIstemci.servis.durumGetir()

            if (yanit.sonKontrol != sonGorulenKontrol) {
                sonGorulenKontrol = yanit.sonKontrol
                sonDegisim = SystemClock.elapsedRealtime()
            }
            _veriEski.value = SystemClock.elapsedRealtime() - sonDegisim > ESKI_ESIK_MS

            _durum.value = yanit
            _hata.value = null
        } catch (e: Exception) {
            _hata.value = "Sunucuya ulaşılamıyor: ${e.message}"
        }
    }

    companion object {
        private const val ESKI_ESIK_MS = 10_000L
    }
}