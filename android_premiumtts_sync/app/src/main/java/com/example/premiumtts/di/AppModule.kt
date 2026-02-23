package com.example.premiumtts.di

import com.example.premiumtts.data.api.YandexIAMApi
import com.example.premiumtts.data.api.YandexTTSApi
import com.example.premiumtts.data.local.database.AppDatabase
import com.example.premiumtts.data.local.preferences.AppPreferences
import com.example.premiumtts.data.repository.TTSRepository
import com.example.premiumtts.ui.viewmodel.HistoryViewModel
import com.example.premiumtts.ui.viewmodel.MainViewModel
import com.example.premiumtts.ui.viewmodel.ReaderViewModel
import com.example.premiumtts.ui.viewmodel.SynthesisViewModel
import com.example.premiumtts.util.AudioPlayer
import com.example.premiumtts.util.ConfigReader
import com.example.premiumtts.util.FileManager
import com.example.premiumtts.util.JwtGenerator
import com.example.premiumtts.util.NotificationHelper
import com.example.premiumtts.util.ServiceAccount
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import org.koin.androidx.viewmodel.dsl.viewModel
import org.koin.core.qualifier.named
import org.koin.dsl.module
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.concurrent.TimeUnit

val appModule = module {
    
    // Service Account
    single {
        ServiceAccount(
            id = ConfigReader.getServiceAccountId(),
            serviceAccountId = ConfigReader.getServiceAccountIdFull(),
            privateKey = ConfigReader.getPrivateKey(),
            folderId = ConfigReader.getFolderId()
        )
    }
    
    // Logging Interceptor
    single {
        HttpLoggingInterceptor().apply {
            level = HttpLoggingInterceptor.Level.BODY
        }
    }
    
    // IAM OkHttpClient
    single(named("iam")) {
        OkHttpClient.Builder()
            .addInterceptor(get<HttpLoggingInterceptor>())
            .connectTimeout(30, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .writeTimeout(30, TimeUnit.SECONDS)
            .build()
    }
    
    // TTS OkHttpClient
    single(named("tts")) {
        OkHttpClient.Builder()
            .addInterceptor(get<HttpLoggingInterceptor>())
            .connectTimeout(60, TimeUnit.SECONDS)
            .readTimeout(120, TimeUnit.SECONDS)
            .writeTimeout(60, TimeUnit.SECONDS)
            .build()
    }
    
    // IAM Retrofit
    single(named("iam")) {
        Retrofit.Builder()
            .baseUrl("https://iam.api.cloud.yandex.net/")
            .client(get(named("iam")))
            .addConverterFactory(GsonConverterFactory.create())
            .build()
    }
    
    // TTS Retrofit
    single(named("tts")) {
        Retrofit.Builder()
            .baseUrl("https://tts.api.cloud.yandex.net/")
            .client(get(named("tts")))
            .addConverterFactory(GsonConverterFactory.create())
            .build()
    }
    
    // APIs
    single { get<Retrofit>(named("iam")).create(YandexIAMApi::class.java) }
    single { get<Retrofit>(named("tts")).create(YandexTTSApi::class.java) }
    
    // JWT Generator
    single { JwtGenerator(get()) }
    
    // Repository
    single { TTSRepository(get(), get(), get()) }
    
    // Database
    single { AppDatabase.getDatabase(get()) }
    single { get<AppDatabase>().audioFileDao() }
    single { get<AppDatabase>().bookDao() }
    
    // Utils
    single { FileManager(get()) }
    single { NotificationHelper(get()) }
    single { AppPreferences(get()) }
    single { AudioPlayer() }
    
    // ViewModels
    viewModel { MainViewModel() }
    viewModel { SynthesisViewModel(get(), get(), get(), get(), get()) }
    viewModel { HistoryViewModel(get(), get(), get()) }
    viewModel { ReaderViewModel(get(), get(), get(), get(), get(), get()) }
}
