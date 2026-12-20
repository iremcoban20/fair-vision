# FAIR – Ekran Donma ve Siyah Ekran İzleme Sistemi

FAIR, bir bilgisayar ekranını görüntü işleme ile izleyerek **donmuş ekranı**, **siyah ekranı** ve **tek renk ekranı** (beyaz/mavi ekran, boş arka plan) tespit eder. Sonuçlar yerel bir SQLite veritabanına yazılır ve küçük bir HTTP API üzerinden JSON olarak paylaşılır. Böylece bir mobil uygulama anlık durumu, kesinti geçmişini ve uptime raporlarını gösterebilir.

Operasyon izleme ekipleri, dijital tabela ve kiosk yöneticileri ile yayın ve medya süreç sorumluları için tasarlanmıştır.

**Tasarımdan gelen gizlilik:** FAIR hiçbir zaman ekran görüntüsü ya da kayıt saklamaz. Kareler bellekte analiz edilip atılır. Yalnızca durum olayları (tür, başlangıç, bitiş) kaydedilir.

> Durum: PC tarafı (yakalama, analiz, API, veritabanı, demo) çalışıyor. Android uygulaması planlanıyor, henüz yapılmadı.

## Mimari

```
PC (Windows, Python 3.10)                      Android telefon (planlanan)
1. MSS ile ekran yakalama                      1. Retrofit ile API bağlantısı
2. OpenCV ile görüntü analizi     Wi-Fi        2. Anlık durum ekranı
3. Donma / siyah / tek renk       ---------->  3. Kesinti geçmişi
4. FastAPI (JSON)                 HTTP + JSON  4. Uyarı bildirimleri
5. SQLite ile olay kaydı                       5. Uptime ve kesinti raporları
```

## Tespit nasıl çalışıyor

Her saniye bir kare yakalanır ve şu adımlardan geçer:

1. 320x180'e küçültme, gri seviyeye çevirme, Gaussian blur
2. **Siyah ekran:** ortalama parlaklık `siyah_esik` değerinin altında
3. **Tek renk:** parlaklığın standart sapması `tek_renk_std` değerinin altında
4. **Donma:**
   - önceki kareyle mutlak fark (`absdiff`)
   - eşikleme (`FARK_ESIK`) ile ikili değişim maskesi
   - **aşınma (erosion)** imleç yanıp sönmesi, saat gibi küçük değişimleri siler, **genişleme (dilation)** gerçek hareket bölgelerini geri toplar
   - maske **3x3 ızgaraya** bölünür, bir hücrede yeterli piksel değiştiyse (`HUCRE_ESIK`) hücre "canlı" sayılır
   - canlı hücre sayısı `donma_sure` saniye boyunca `min_canli_hucre` değerinin altında kalırsa ekran donmuştur

Tespit edilen durumlar: `NORMAL`, `DONMA`, `SIYAH_EKRAN`, `TEK_RENK`, `HATA` (yakalama/analiz hatası).

### Onay süresi (debounce) ve olay zamanları

Yanlış alarmı önlemek için durumlar kaydedilmeden önce onaylanır:

- Siyah ekran, tek renk ve hata, `onay_sure` saniye kesintisiz sürmedikçe olay açılmaz. Daha kısa aksaklıklar yok sayılır.
- Donma için ek onay yoktur, `donma_sure` zaten bekleme süresidir.
- `NORMAL`'e dönüş `toparlanma_sure` saniye kesintisiz sürmelidir. `yayin` profilinde bu sürede ekranın gerçekten hareketli olması da gerekir, böylece tek bir kısa hareket donma olayını kapatmaz.
- Olaylar onay anıyla değil **gerçek** başlangıç ve bitiş zamanlarıyla kaydedilir, böylece süreler ve uptime doğru kalır.

## Kullanım profilleri

Her profilde aynı görüntü işleme hattı çalışır, yalnızca eşikler değişir. Profil `config.py` içindeki `AKTIF_PROFIL` ile seçilir.

| Profil | Kullanım | `donma_sure` | `min_canli_hucre` | `onay_sure` | `toparlanma_sure` |
|---|---|---|---|---|---|
| `yayin` | Yayın, sürekli hareketli video | 5 sn | 3 | 3 sn | 8 sn |
| `tabela` | Dijital tabela, slaytlar | 90 sn | 2 | 5 sn | 10 sn |
| `kiosk` | Kiosk, çoğunlukla sabit ekran | 300 sn | 1 | 5 sn | 10 sn |
| `operasyon` | Dashboard, izleme panoları | 30 sn | 2 | 5 sn | 10 sn |

Bu değerler başlangıç noktasıdır, gerçek içerikte ayarlanmalıdır. `donma_sure`, sağlıklı içeriğin değişmeden kalabildiği en uzun süreden büyük olmalıdır.

## Kurulum

Gereksinimler: Python 3.10+ (Windows 10/11 üzerinde geliştirildi ve test edildi).

```
python -m pip install -r requirements.txt
```

## Çalıştırma

```
python main.py     # izleme + API + veritabanı
python demo.py     # görüntü işleme demosu, çıkış için q
```

- `main.py`, izleme thread'ini ve API'yi `http://0.0.0.0:8000` adresinde başlatır. Etkileşimli API dokümanı: `http://localhost:8000/docs`.
- İlk çalıştırmada Windows Güvenlik Duvarı 8000 portu için izin ister. Telefonun bağlanabilmesi için özel ağlara izin ver.
- `reload=True` kullanma, izleme döngüsü iki kez başlar.
- Loglar terminale ve `fair.log` dosyasına yazılır (döner dosya, 1 MB x 3).

### Demo

`demo.py`, hattın altı aşamasını canlı gösterir (orijinal, gri + blur, kare farkı ısı haritası, eşikleme, aşınma, genişleme + 3x3 ızgara). Altta parlaklık, kontrast, canlı hücre ve hareketsiz süre göstergeleri bulunur. Demo penceresi ekran yakalamadan hariç tutulur (Windows API), bu yüzden kendi görüntüsünü yakalamaz. Bu desteklenmezse sol üst 16:9 alanı izlemeye döner. Pencereyi köşesinden sürükleyerek büyüt, gerçek tam ekran boş görüntü yakalamasına yol açabilir.

Demo anlık kararı gösterir, `main.py` ise yukarıdaki onay sürelerinden geçmiş kararı kaydeder.

## API

| Endpoint | Açıklama |
|---|---|
| `GET /status` | Anlık durum: `durum`, `son_kontrol` (Unix zamanı), `son_olay` |
| `GET /events?limit=50` | Son olaylar: `id`, `tur`, `baslangic`, `bitis` (Unix zamanı, devam ediyorsa `null`) |
| `GET /report?saat=24` | Son N saatin raporu: `kesinti_sayisi`, `toplam_kesinti_sn`, `uptime_yuzde` |

Örnek:

```json
{
  "durum": "NORMAL",
  "son_kontrol": 1797589500.12,
  "son_olay": { "tur": "DONMA", "zaman": 1797589400.5 }
}
```

`uptime_yuzde = 100 * (1 - toplam kesinti süresi / pencere süresi)`. FAIR'in kendisi çalışmıyorken geçen süre ölçülmez.

## Ayarlar (`config.py`)

| Ayar | Anlamı |
|---|---|
| `AKTIF_PROFIL` | Aktif profilin adı |
| `MONITOR_NO` | İzlenecek monitör (1 = ana monitör) |
| `BOLGE` | Yakalama bölgesi, `None` = tüm monitör |
| `IZGARA` | Izgara boyutu, varsayılan `(3, 3)` |
| `HUCRE_ESIK` | Bir hücreyi "canlı" yapan değişen piksel yüzdesi |
| `FARK_ESIK` | Değişim sayılan piksel farkı |
| `SUNUM_MODU` | `True` olursa yalnızca sol üst 16:9 alan izlenir (tek monitörlü sunumlar için) |

## Proje yapısı

| Dosya | Görevi |
|---|---|
| `main.py` | Thread içinde izleme döngüsü + FastAPI sunucusu, loglama, hata toparlama |
| `capture.py` | MSS ile ekran yakalama |
| `analyzer.py` | Siyah ekran, tek renk ve donma tespiti |
| `debounce.py` | Durum onay filtresi |
| `state.py` | Thread'ler arası güvenli anlık durum |
| `database.py` | SQLite olay kaydı ve raporlar |
| `api.py` | FastAPI endpoint'leri |
| `config.py` | Profiller ve ayarlar |
| `demo.py` | Altı panelli görüntü işleme demosu |

## Bilinen sınırlar

- Gerçekten sabit bir ekran ile donmuş bir ekran, yalnızca görüntü analiziyle ayırt edilemez. İçeriğe uygun profili ve `donma_sure` değerini seç. Kiosklarda en güvenilir sinyal siyah ve tek renk tespitidir.
- API'de kimlik doğrulama yoktur, yalnızca güvenilir ağlarda çalıştır.
- Kontrol saniyede bir yapılır, bundan kısa olaylar kaçabilir.
- Henüz otomatik test yok.

## Yol haritası

- `/status` yanıtına profil adı ve analiz metrikleri (parlaklık, kontrast, canlı hücre) eklemek
- Android uygulaması (Kotlin, Retrofit): anlık durum, geçmiş, rapor, bildirim
- Başlatma parametresiyle profil seçimi (`--profil`), çoklu ekran için cihaz adı
- API için kimlik doğrulama