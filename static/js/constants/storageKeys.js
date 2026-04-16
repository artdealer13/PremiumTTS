/**
 * Central registry of localStorage keys
 * Consolidates all magic strings for localStorage operations
 */

// Session and identity
export const SESSION_ID_KEY = "session_id";

// Telemetry and health checks
export const TELEMETRY_HEALTH_OK = "premiumtts_telemetry_health_ok";
export const TELEMETRY_QUICK_SETTINGS_FIRST = "premiumtts_telemetry_quick_settings_first";

// Onboarding
export const ONBOARDING_COMPLETED_KEY = "magnolia_onboarding_completed";

// Theme
export const THEME_KEY = "theme";

// Settings persistence prefix
export const SETTINGS_PREFIX = "magnolia_settings_";
export const SETTINGS_VERSION_KEY = "version";

// State Manager prefix (premium_tts_v1_)
export const STATE_MANAGER_PREFIX = "premium_tts_v1_";

// Quick Actions
export const QUICK_ACTIONS_FAVORITE_VOICES = "magnolia_favoriteVoices";
export const QUICK_ACTIONS_LAST_SYNTHESIS = "magnolia_lastSynthesis";
export const QUICK_ACTIONS_RECENT_TEXTS = "magnolia_recentTexts";

// Helper function for settings key
export function settingsKey(name) {
    return `${SETTINGS_PREFIX}${name}`;
}
