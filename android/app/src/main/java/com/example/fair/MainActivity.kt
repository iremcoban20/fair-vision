package com.example.fair

import com.example.fair.databinding.ActivityMainBinding
import android.os.Bundle
import android.view.View
import androidx.activity.viewModels
import androidx.appcompat.app.AppCompatActivity
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.launch
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

class MainActivity : AppCompatActivity() {

    private lateinit var binding: ActivityMainBinding
    private val viewModel: DurumViewModel by viewModels()
    private val saatBicimi = SimpleDateFormat("dd.MM.yyyy HH:mm:ss", Locale("tr", "TR"))

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityMainBinding.inflate(layoutInflater)
        setContentView(binding.root)

        lifecycleScope.launch {
            // Uygulama ekrandayken çalışır, arka plana geçince durur
            repeatOnLifecycle(Lifecycle.State.STARTED) {
                launch {
                    combine(viewModel.durum, viewModel.hata, viewModel.veriEski) { d, h, e ->
                        Triple(d, h, e)
                    }.collect { (d, h, e) -> goster(d, h, e) }
                }
                launch {
                    while (true) {
                        viewModel.yenile()
                        delay(2000)
                    }
                }
            }
        }
    }

    private fun goster(d: DurumYaniti?, hata: String?, eski: Boolean) {
        if (d == null) {
            binding.txtDurum.text = if (hata != null) "Bağlantı yok" else "Bağlanıyor…"
            binding.kartDurum.setCardBackgroundColor(GRI)
            binding.txtSonKontrol.text = ""
            binding.txtSonOlay.text = ""
        } else {
            val (metin, renk) = durumBilgisi(d.durum)
            binding.txtDurum.text = metin
            binding.kartDurum.setCardBackgroundColor(renk)
            binding.txtSonKontrol.text = "Son kontrol: ${zamanMetni(d.sonKontrol)}"
            binding.txtSonOlay.text = d.sonOlay?.let {
                "Son olay: ${durumBilgisi(it.tur).first} · ${zamanMetni(it.zaman)}"
            } ?: "Son olay: yok"
        }

        binding.txtProfil.visibility = if (d?.profil != null) View.VISIBLE else View.GONE
        binding.txtProfil.text = "Profil: ${d?.profil}"

        binding.txtUyari.visibility = if (eski) View.VISIBLE else View.GONE

        binding.txtHata.visibility = if (hata != null) View.VISIBLE else View.GONE
        binding.txtHata.text = hata
    }

    private fun durumBilgisi(durum: String): Pair<String, Int> = when (durum) {
        "NORMAL" -> "Normal" to YESIL
        "DONMA" -> "Ekran donmuş" to KIRMIZI
        "SIYAH_EKRAN" -> "Siyah ekran" to KIRMIZI
        "TEK_RENK" -> "Tek renk ekran" to KIRMIZI
        "HATA" -> "İzleme hatası" to TURUNCU
        "BASLATILIYOR" -> "Başlatılıyor" to GRI
        else -> durum to GRI
    }

    private fun zamanMetni(unix: Double?): String =
        if (unix == null) "-" else saatBicimi.format(Date((unix * 1000).toLong()))

    companion object {
        private val YESIL = 0xFF2ECC71.toInt()
        private val KIRMIZI = 0xFFE74C3C.toInt()
        private val TURUNCU = 0xFFF39C12.toInt()
        private val GRI = 0xFF7F8C8D.toInt()
    }
}