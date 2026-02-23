package com.example.premiumtts.data.local.preferences

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.floatPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

private val Context.dataStore: DataStore<Preferences> by preferencesDataStore(name = "app_preferences")

class AppPreferences(private val context: Context) {
    
    companion object {
        private val DEFAULT_VOICE_KEY = stringPreferencesKey("default_voice")
        private val DEFAULT_LANGUAGE_KEY = stringPreferencesKey("default_language")
        private val AUTO_PLAY_KEY = booleanPreferencesKey("auto_play")
        private val NOTIFICATION_ENABLED_KEY = booleanPreferencesKey("notification_enabled")
        private val READER_SPEED_KEY = floatPreferencesKey("reader_speed")
    }
    
    val defaultVoice: Flow<String?> = context.dataStore.data.map { preferences ->
        preferences[DEFAULT_VOICE_KEY]
    }
    
    val defaultLanguage: Flow<String?> = context.dataStore.data.map { preferences ->
        preferences[DEFAULT_LANGUAGE_KEY]
    }
    
    val autoPlay: Flow<Boolean> = context.dataStore.data.map { preferences ->
        preferences[AUTO_PLAY_KEY] ?: false
    }
    
    val notificationEnabled: Flow<Boolean> = context.dataStore.data.map { preferences ->
        preferences[NOTIFICATION_ENABLED_KEY] ?: true
    }

    val readerSpeed: Flow<Float> = context.dataStore.data.map { preferences ->
        preferences[READER_SPEED_KEY] ?: 1.0f
    }
    
    suspend fun setDefaultVoice(voice: String) {
        context.dataStore.edit { preferences ->
            preferences[DEFAULT_VOICE_KEY] = voice
        }
    }
    
    suspend fun setDefaultLanguage(language: String) {
        context.dataStore.edit { preferences ->
            preferences[DEFAULT_LANGUAGE_KEY] = language
        }
    }
    
    suspend fun setAutoPlay(enabled: Boolean) {
        context.dataStore.edit { preferences ->
            preferences[AUTO_PLAY_KEY] = enabled
        }
    }
    
    suspend fun setNotificationEnabled(enabled: Boolean) {
        context.dataStore.edit { preferences ->
            preferences[NOTIFICATION_ENABLED_KEY] = enabled
        }
    }

    suspend fun setReaderSpeed(speed: Float) {
        context.dataStore.edit { preferences ->
            preferences[READER_SPEED_KEY] = speed
        }
    }
}
