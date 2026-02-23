package com.example.premiumtts

import android.app.Application
import com.example.premiumtts.di.appModule
import org.koin.android.ext.koin.androidContext
import org.koin.android.ext.koin.androidLogger
import org.koin.core.context.startKoin
import org.koin.core.logger.Level
import timber.log.Timber

class PremiumTTSApplication : Application() {

    override fun onCreate() {
        super.onCreate()
        setupTimber()
        setupCrashHandler()
        
        // Инициализация Koin
        startKoin {
            androidLogger(Level.ERROR)
            androidContext(this@PremiumTTSApplication)
            modules(appModule)
        }
        
        Timber.i("PremiumTTS Application started")
    }
    
    private fun setupTimber() {
        if (BuildConfig.DEBUG) {
            // Debug build - логи в Logcat
            Timber.plant(Timber.DebugTree())
        } else {
            // Release build - можно добавить Crashlytics tree
            Timber.plant(object : Timber.Tree() {
                override fun log(priority: Int, tag: String?, message: String, t: Throwable?) {
                    // TODO: Send to Crashlytics/Firebase Analytics
                }
            })
        }
    }

    private fun setupCrashHandler() {
        val defaultHandler = Thread.getDefaultUncaughtExceptionHandler()
        Thread.setDefaultUncaughtExceptionHandler { thread, throwable ->
            Timber.e(throwable, "Необработанное исключение в потоке ${thread.name}")
            defaultHandler?.uncaughtException(thread, throwable)
        }
    }
}
