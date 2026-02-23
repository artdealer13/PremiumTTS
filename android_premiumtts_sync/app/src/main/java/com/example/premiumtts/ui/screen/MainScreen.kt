package com.example.premiumtts.ui.screen

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.premiumtts.data.model.Voice
import com.example.premiumtts.ui.viewmodel.MainViewModel
import com.example.premiumtts.util.ConfigReader
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.net.HttpURLConnection
import java.net.URL

private enum class HealthUiState {
    Ok,
    Degraded,
    Error,
    Checking,
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MainScreen(
    viewModel: MainViewModel,
    onVoiceSelected: (Voice) -> Unit,
    onNavigateToHistory: () -> Unit,
    onNavigateToReader: () -> Unit = {}
) {
    val uiState by viewModel.uiState.collectAsState()
    val scope = rememberCoroutineScope()
    var healthState by remember { mutableStateOf(HealthUiState.Checking) }
    var healthMessage by remember { mutableStateOf("Проверка статуса...") }
    var lastCheckedAt by remember { mutableStateOf<Long?>(null) }

    suspend fun runHealthCheck() {
        healthState = HealthUiState.Checking
        val configured = ConfigReader.isConfigured()

        if (!configured) {
            healthState = HealthUiState.Error
            healthMessage = "Ключи API не настроены"
            lastCheckedAt = System.currentTimeMillis()
            return
        }

        val isReachable = withContext(Dispatchers.IO) {
            try {
                val connection = (URL("https://tts.api.cloud.yandex.net").openConnection() as HttpURLConnection)
                connection.requestMethod = "HEAD"
                connection.connectTimeout = 4000
                connection.readTimeout = 4000
                connection.instanceFollowRedirects = true
                connection.connect()
                val code = connection.responseCode
                connection.disconnect()
                code in 200..499
            } catch (_: Exception) {
                false
            }
        }

        if (isReachable) {
            healthState = HealthUiState.Ok
            healthMessage = "API доступен"
        } else {
            healthState = HealthUiState.Degraded
            healthMessage = "Нет доступа к API (сеть/блокировка)"
        }
        lastCheckedAt = System.currentTimeMillis()
    }

    LaunchedEffect(Unit) {
        while (true) {
            runHealthCheck()
            delay(30_000)
        }
    }
    
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Premium TTS") },
                actions = {
                    TopBarHealthBadge(healthState = healthState)
                    TextButton(onClick = onNavigateToReader) {
                        Text("📚 Читалка")
                    }
                    TextButton(onClick = onNavigateToHistory) {
                        Text("История")
                    }
                }
            )
        }
    ) { paddingValues ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(paddingValues)
                .padding(16.dp)
        ) {
            StatusCard(
                healthState = healthState,
                healthMessage = healthMessage,
                lastCheckedAt = lastCheckedAt,
                onRefresh = {
                    scope.launch {
                        runHealthCheck()
                    }
                }
            )

            Spacer(modifier = Modifier.height(12.dp))

            // Выбор языка
            LanguageSelector(
                selectedLanguage = uiState.selectedLanguage,
                onLanguageSelected = { language ->
                    viewModel.selectLanguage(language)
                }
            )
            
            Spacer(modifier = Modifier.height(16.dp))
            
            // Список голосов
            Text(
                text = "Выберите голос:",
                fontSize = 18.sp,
                fontWeight = FontWeight.Bold,
                modifier = Modifier.padding(bottom = 8.dp)
            )
            
            if (uiState.voices.isEmpty()) {
                Box(
                    modifier = Modifier.fillMaxSize(),
                    contentAlignment = Alignment.Center
                ) {
                    Text("Нет доступных голосов")
                }
            } else {
                LazyVerticalGrid(
                    columns = GridCells.Fixed(2),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    items(uiState.voices) { voice ->
                        VoiceCard(
                            voice = voice,
                            isSelected = voice.id == uiState.selectedVoice?.id,
                            onClick = {
                                viewModel.selectVoice(voice)
                                onVoiceSelected(voice)
                            }
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun TopBarHealthBadge(
    healthState: HealthUiState,
) {
    val (label, color) = when (healthState) {
        HealthUiState.Ok -> "● OK" to MaterialTheme.colorScheme.primary
        HealthUiState.Degraded -> "● DEG" to MaterialTheme.colorScheme.tertiary
        HealthUiState.Error -> "● ERR" to MaterialTheme.colorScheme.error
        HealthUiState.Checking -> "● ..." to MaterialTheme.colorScheme.secondary
    }

    Text(
        text = label,
        color = color,
        fontSize = 12.sp,
        fontWeight = FontWeight.Bold,
        modifier = Modifier.padding(end = 8.dp)
    )
}

@Composable
private fun StatusCard(
    healthState: HealthUiState,
    healthMessage: String,
    lastCheckedAt: Long?,
    onRefresh: () -> Unit,
) {
    val (containerColor, textColor, title) = when (healthState) {
        HealthUiState.Ok -> Triple(
            MaterialTheme.colorScheme.primaryContainer,
            MaterialTheme.colorScheme.onPrimaryContainer,
            "● API OK"
        )
        HealthUiState.Degraded -> Triple(
            MaterialTheme.colorScheme.tertiaryContainer,
            MaterialTheme.colorScheme.onTertiaryContainer,
            "● API Degraded"
        )
        HealthUiState.Error -> Triple(
            MaterialTheme.colorScheme.errorContainer,
            MaterialTheme.colorScheme.onErrorContainer,
            "● API Error"
        )
        HealthUiState.Checking -> Triple(
            MaterialTheme.colorScheme.secondaryContainer,
            MaterialTheme.colorScheme.onSecondaryContainer,
            "● API Checking"
        )
    }

    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = containerColor)
    ) {
        Column(modifier = Modifier.padding(12.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = title,
                    fontSize = 14.sp,
                    fontWeight = FontWeight.Bold,
                    color = textColor
                )
                TextButton(onClick = onRefresh) {
                    Text("Проверить", color = textColor)
                }
            }

            Text(
                text = healthMessage,
                fontSize = 13.sp,
                color = textColor
            )

            lastCheckedAt?.let {
                Text(
                    text = "Обновлено: ${java.text.SimpleDateFormat("HH:mm:ss", java.util.Locale.getDefault()).format(java.util.Date(it))}",
                    fontSize = 12.sp,
                    color = textColor
                )
            }
        }
    }
}

@Composable
fun LanguageSelector(
    selectedLanguage: String,
    onLanguageSelected: (String) -> Unit
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        LanguageButton(
            language = "ru-RU",
            label = "Русский",
            isSelected = selectedLanguage == "ru-RU",
            onClick = { onLanguageSelected("ru-RU") },
            modifier = Modifier.weight(1f)
        )
        LanguageButton(
            language = "en-US",
            label = "English",
            isSelected = selectedLanguage == "en-US",
            onClick = { onLanguageSelected("en-US") },
            modifier = Modifier.weight(1f)
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun LanguageButton(
    language: String,
    label: String,
    isSelected: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    FilterChip(
        selected = isSelected,
        onClick = onClick,
        label = { Text(label) },
        modifier = modifier
    )
}

@Composable
fun VoiceCard(
    voice: Voice,
    isSelected: Boolean,
    onClick: () -> Unit
) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .height(120.dp)
            .clickable { onClick() },
        colors = CardDefaults.cardColors(
            containerColor = if (isSelected) {
                MaterialTheme.colorScheme.primaryContainer
            } else {
                MaterialTheme.colorScheme.surface
            }
        ),
        elevation = CardDefaults.cardElevation(
            defaultElevation = if (isSelected) 8.dp else 2.dp
        )
    ) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(16.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center
        ) {
            Text(
                text = voice.name,
                fontSize = 20.sp,
                fontWeight = FontWeight.Bold
            )
            Spacer(modifier = Modifier.height(4.dp))
            Text(
                text = voice.gender,
                fontSize = 14.sp,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            if (voice.premium) {
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = "Premium",
                    fontSize = 12.sp,
                    color = MaterialTheme.colorScheme.primary
                )
            }
        }
    }
}
