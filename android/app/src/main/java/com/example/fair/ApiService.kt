package com.example.fair

import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import retrofit2.http.GET
import retrofit2.http.Query

interface ApiService {
    @GET("status")
    suspend fun durumGetir(): DurumYaniti

    @GET("events")
    suspend fun olaylariGetir(@Query("limit") limit: Int = 50): List<Olay>

    @GET("report")
    suspend fun raporGetir(@Query("saat") saat: Int = 24): Rapor
}

object ApiIstemci {
    // Emülatör: 10.0.2.2 bilgisayarı gösterir.
    // Gerçek telefon: bilgisayarın yerel IP adresi, örn. "http://192.168.1.20:8000/"
    const val BASE_URL = "http://10.0.2.2:8000/"

    val servis: ApiService by lazy {
        Retrofit.Builder()
            .baseUrl(BASE_URL)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(ApiService::class.java)
    }
}