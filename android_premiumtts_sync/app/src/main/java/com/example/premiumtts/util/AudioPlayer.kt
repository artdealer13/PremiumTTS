package com.example.premiumtts.util

import android.os.Build
import android.media.MediaPlayer
import android.os.Handler
import android.os.Looper
import java.io.IOException

class AudioPlayer {
    @Volatile
    private var mediaPlayer: MediaPlayer? = null
    @Volatile
    private var currentFilePath: String? = null
    @Volatile
    private var playbackSpeed: Float = 1.0f

    /**
     * Воспроизводит аудио файл. Проверяет существование файла перед воспроизведением.
     */
    @Synchronized
    fun playAudio(filePath: String, onComplete: () -> Unit = {}, onError: (Exception) -> Unit = {}) {
        stop()
        if (filePath.isBlank()) {
            onError(IllegalArgumentException("Путь к файлу не указан"))
            return
        }
        if (!java.io.File(filePath).exists()) {
            onError(IOException("Файл не найден: $filePath"))
            return
        }
        try {
            mediaPlayer = MediaPlayer().apply {
                setDataSource(filePath)
                prepare()
                applySpeedInternal()
                setOnCompletionListener {
                    // Не вызываем stop() здесь — плеер уже в состоянии Idle/PlaybackCompleted,
                    // вызов release() из callback вызывает "stop called in state 0" (error -38).
                    // Освобождение произойдёт при закрытии плеера или при следующем playAudio().
                    onComplete()
                }
                setOnErrorListener { _, what, extra ->
                    // Не вызываем stop() из callback — избегаем каскада ошибок и IPC spam.
                    onError(IOException("MediaPlayer error: what=$what, extra=$extra"))
                    true
                }
                start()
            }
            currentFilePath = filePath
        } catch (e: Exception) {
            onError(e)
        }
    }
    
    @Synchronized
    fun pause() {
        try {
            mediaPlayer?.pause()
        } catch (_: Exception) { /* игнорируем IllegalStateException */ }
    }

    @Synchronized
    fun resume() {
        try {
            mediaPlayer?.applySpeedInternal()
            mediaPlayer?.start()
        } catch (_: Exception) { /* игнорируем IllegalStateException */ }
    }

    @Synchronized
    fun setPlaybackSpeed(speed: Float) {
        playbackSpeed = speed.coerceIn(0.75f, 2.0f)
        try {
            mediaPlayer?.applySpeedInternal()
        } catch (_: Exception) { /* ignore */ }
    }

    @Synchronized
    fun getPlaybackSpeed(): Float = playbackSpeed
    
    /**
     * Останавливает воспроизведение и освобождает ресурсы.
     * release() откладывается на следующий цикл main loop, чтобы избежать
     * "pthread_mutex_lock called on a destroyed mutex" — pending callbacks
     * MediaPlayer успевают завершиться до освобождения.
     */
    @Synchronized
    fun stop() {
        val player = mediaPlayer
        mediaPlayer = null
        currentFilePath = null
        if (player != null) {
            Handler(Looper.getMainLooper()).post {
                try {
                    player.release()
                } catch (_: Exception) { /* игнорируем ошибки при освобождении */ }
            }
        }
    }
    
    @Synchronized
    fun getCurrentPosition(): Int = try {
        mediaPlayer?.currentPosition ?: 0
    } catch (_: Exception) { 0 }

    @Synchronized
    fun getDuration(): Int = try {
        mediaPlayer?.duration ?: 0
    } catch (_: Exception) { 0 }

    @Synchronized
    fun isPlaying(): Boolean = try {
        mediaPlayer?.isPlaying ?: false
    } catch (_: Exception) { false }

    @Synchronized
    fun seekTo(position: Int) {
        try {
            mediaPlayer?.seekTo(position)
        } catch (_: Exception) { /* игнорируем IllegalStateException */ }
    }
    
    /**
     * Получает путь к текущему воспроизводимому файлу
     */
    fun getCurrentFilePath(): String? {
        return currentFilePath
    }

    private fun MediaPlayer.applySpeedInternal() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            playbackParams = playbackParams.setSpeed(playbackSpeed)
        }
    }
}
