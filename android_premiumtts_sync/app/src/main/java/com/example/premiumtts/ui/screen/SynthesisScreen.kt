package com.example.premiumtts.ui.screen

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowBack
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import com.example.premiumtts.data.model.AudioQuality
import com.example.premiumtts.domain.processor.TextProcessor
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.premiumtts.data.model.Voice
import com.example.premiumtts.ui.viewmodel.SynthesisResult
import com.example.premiumtts.ui.viewmodel.SynthesisViewModel
import com.example.premiumtts.util.ConfigReader
import com.example.premiumtts.util.ErrorDetail
import com.example.premiumtts.util.ErrorDetailMapper
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.net.HttpURLConnection
import java.net.URL

private enum class ApiHealthState {
    Unknown,
    Checking,
    Ok,
    Degraded,
    Error,
}

private enum class OutputType {
    Combined,
    Separate,
}

private enum class UiStatusType {
    Info,
    Success,
    Warning,
    Error,
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SynthesisScreen(
    voice: Voice,
    viewModel: SynthesisViewModel,
    onBack: () -> Unit,
    onPlayAudio: (String) -> Unit
) {
    val maxTextLength = TextProcessor.MAX_TOTAL_LENGTH
    val largeTextThreshold = 10_000
    val articleThreshold = 20_000
    val warningThreshold = 40_000

    val uiState by viewModel.uiState.collectAsState()
    val snackbarHostState = remember { SnackbarHostState() }
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var persistentError by remember { mutableStateOf<String?>(null) }
    var persistentErrorDetail by remember { mutableStateOf<ErrorDetail?>(null) }
    var apiHealthState by remember { mutableStateOf(ApiHealthState.Unknown) }
    var apiHealthMessage by remember { mutableStateOf("Нажмите «Проверить API»") }
    var selectedOutputType by remember { mutableStateOf(OutputType.Combined) }
    var uiStatusMessage by remember { mutableStateOf<String?>(null) }
    var uiStatusType by remember { mutableStateOf(UiStatusType.Info) }
    val textLength = uiState.text.length
    val textProgress = (textLength.toFloat() / maxTextLength.toFloat()).coerceIn(0f, 1f)
    val estimatedChunks = kotlin.math.max(1, kotlin.math.ceil(textLength / TextProcessor.DEFAULT_MAX_LENGTH.toDouble()).toInt())
    val lengthModeLabel = when {
        textLength > 30_000 -> "Large Document Mode"
        textLength > largeTextThreshold -> "Article Mode"
        else -> null
    }
    val lengthColor = when {
        textLength > warningThreshold -> MaterialTheme.colorScheme.error
        textLength > articleThreshold -> MaterialTheme.colorScheme.tertiary
        else -> MaterialTheme.colorScheme.onSurfaceVariant
    }

    fun showUiStatus(message: String, type: UiStatusType = UiStatusType.Info) {
        uiStatusMessage = message
        uiStatusType = type
    }

    LaunchedEffect(uiStatusMessage) {
        if (uiStatusMessage != null) {
            delay(4200)
            uiStatusMessage = null
        }
    }

    suspend fun checkApiHealthForRecovery() {
        apiHealthState = ApiHealthState.Checking

        val configured = ConfigReader.isConfigured()
        if (!configured) {
            apiHealthState = ApiHealthState.Error
            apiHealthMessage = "Ключи API не настроены в local.properties"
            showUiStatus("❌ Ключи API не настроены", UiStatusType.Error)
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
            apiHealthState = ApiHealthState.Ok
            apiHealthMessage = "API доступен, можно повторить синтез"
            showUiStatus("✅ API доступен", UiStatusType.Success)
        } else {
            apiHealthState = ApiHealthState.Degraded
            apiHealthMessage = "Сеть/API недоступны, попробуйте позже"
            showUiStatus("⚠️ API недоступен, проверьте сеть", UiStatusType.Warning)
        }
    }
    
    // Устанавливаем голос при первом показе
    LaunchedEffect(voice) {
        if (uiState.voice == null || uiState.voice?.id != voice.id) {
            viewModel.setVoice(voice)
        }
    }

    LaunchedEffect(Unit) {
        checkApiHealthForRecovery()
    }
    
    Scaffold(
        snackbarHost = { SnackbarHost(snackbarHostState) },
        topBar = {
            TopAppBar(
                title = { Text("Синтез речи") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.Default.ArrowBack, contentDescription = "Назад")
                    }
                },
                actions = {
                    SynthesisTopBarHealthBadge(apiHealthState = apiHealthState)
                    TextButton(onClick = {
                        scope.launch {
                            checkApiHealthForRecovery()
                        }
                    }) {
                        Text("Проверить")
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
                .verticalScroll(rememberScrollState())
        ) {
            uiStatusMessage?.let { message ->
                StatusBanner(
                    message = message,
                    type = uiStatusType,
                )
                Spacer(modifier = Modifier.height(12.dp))
            }

            // Предупреждение, если ключи не настроены
            if (!ConfigReader.isConfigured()) {
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.errorContainer
                    )
                ) {
                    Text(
                        text = "Ключи API не настроены. Добавьте ключи в local.properties и сделайте Build → Rebuild Project. Подробнее: KEYS_SETUP.md в проекте.",
                        modifier = Modifier.padding(16.dp),
                        color = MaterialTheme.colorScheme.onErrorContainer,
                        fontSize = 14.sp
                    )
                }
                Spacer(modifier = Modifier.height(16.dp))
            }
            // Информация о голосе
            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.primaryContainer
                )
            ) {
                Column(
                    modifier = Modifier.padding(16.dp)
                ) {
                    Text(
                        text = "Голос: ${voice.name}",
                        fontSize = 18.sp,
                        fontWeight = FontWeight.Bold
                    )
                    Text(
                        text = "Язык: ${voice.language}",
                        fontSize = 14.sp,
                        color = MaterialTheme.colorScheme.onPrimaryContainer
                    )
                }
            }
            
            Spacer(modifier = Modifier.height(16.dp))
            
            // Поле ввода текста
            Text(
                text = "Введите текст:",
                fontSize = 16.sp,
                fontWeight = FontWeight.Medium,
                modifier = Modifier.padding(bottom = 8.dp)
            )
            
            OutlinedTextField(
                value = uiState.text,
                onValueChange = { newText ->
                    viewModel.setText(newText.take(maxTextLength))
                },
                modifier = Modifier
                    .fillMaxWidth()
                    .height(200.dp),
                placeholder = { Text("Введите текст для синтеза… (макс. 50 000 символов)") },
                maxLines = 10,
                singleLine = false,
                supportingText = {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            text = "$textLength / $maxTextLength",
                            color = lengthColor
                        )
                        Text(
                            text = "~$estimatedChunks чанк(ов)",
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            )

            Spacer(modifier = Modifier.height(8.dp))

            LinearProgressIndicator(
                progress = { textProgress },
                modifier = Modifier.fillMaxWidth(),
                color = if (textLength > warningThreshold) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.primary,
                trackColor = MaterialTheme.colorScheme.surfaceVariant
            )

            if (lengthModeLabel != null) {
                Spacer(modifier = Modifier.height(6.dp))
                Text(
                    text = "Режим: $lengthModeLabel",
                    fontSize = 12.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            
            Spacer(modifier = Modifier.height(20.dp))
            
            // Качество аудио
            Text(
                text = "Качество:",
                fontSize = 16.sp,
                fontWeight = FontWeight.Medium,
                modifier = Modifier.padding(bottom = 8.dp)
            )
            var qualityExpanded by remember { mutableStateOf(false) }
            ExposedDropdownMenuBox(
                expanded = qualityExpanded,
                onExpandedChange = { qualityExpanded = it }
            ) {
                OutlinedTextField(
                    value = uiState.audioQuality.displayName,
                    onValueChange = { },
                    readOnly = true,
                    modifier = Modifier
                        .fillMaxWidth()
                        .menuAnchor(),
                    trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = qualityExpanded) }
                )
                ExposedDropdownMenu(
                    expanded = qualityExpanded,
                    onDismissRequest = { qualityExpanded = false }
                ) {
                    AudioQuality.entries.forEach { quality ->
                        DropdownMenuItem(
                            text = { Text(quality.displayName) },
                            onClick = {
                                viewModel.setAudioQuality(quality)
                                qualityExpanded = false
                            }
                        )
                    }
                }
            }
            
            Spacer(modifier = Modifier.height(20.dp))

            Text(
                text = "Выходной формат:",
                fontSize = 16.sp,
                fontWeight = FontWeight.Medium,
                modifier = Modifier.padding(bottom = 8.dp)
            )

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    modifier = Modifier.weight(1f)
                ) {
                    RadioButton(
                        selected = selectedOutputType == OutputType.Combined,
                        onClick = {
                            selectedOutputType = OutputType.Combined
                            showUiStatus("🎵 Режим: единый файл", UiStatusType.Info)
                        }
                    )
                    Text("Единый файл")
                }

                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    modifier = Modifier.weight(1f)
                ) {
                    RadioButton(
                        selected = selectedOutputType == OutputType.Separate,
                        onClick = {
                            selectedOutputType = OutputType.Separate
                            showUiStatus("📂 Режим: отдельные части (demo preview)", UiStatusType.Info)
                        }
                    )
                    Text("Отдельные части")
                }
            }

            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)
            ) {
                val outputPreviewText = if (selectedOutputType == OutputType.Separate && estimatedChunks > 1) {
                    "📂 Будет создано $estimatedChunks отдельных файлов + 1 общий (${estimatedChunks + 1} всего)"
                } else {
                    "🎵 Будет создан 1 итоговый аудиофайл"
                }
                Text(
                    text = outputPreviewText,
                    modifier = Modifier.padding(12.dp),
                    fontSize = 12.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            Spacer(modifier = Modifier.height(20.dp))
            
            // Кнопка синтеза
            Button(
                onClick = { viewModel.synthesize() },
                modifier = Modifier.fillMaxWidth(),
                enabled = !uiState.isProcessing && 
                    uiState.text.isNotBlank() && 
                    uiState.text.length <= TextProcessor.MAX_TOTAL_LENGTH
            ) {
                if (uiState.isProcessing) {
                    LinearProgressIndicator(
                        modifier = Modifier.size(20.dp),
                        color = MaterialTheme.colorScheme.onPrimary
                    )
                    Spacer(modifier = Modifier.width(8.dp))
                    Text("Синтез...")
                } else {
                    Text("Синтезировать")
                }
            }
            
            Spacer(modifier = Modifier.height(16.dp))

            if (uiState.totalChunks > 0 || uiState.statusMessage.isNotBlank()) {
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.surfaceVariant
                    )
                ) {
                    Column(modifier = Modifier.padding(12.dp)) {
                        if (uiState.totalChunks > 0) {
                            Text(
                                text = "Чанк ${uiState.currentChunk.coerceAtLeast(1)}/${uiState.totalChunks}",
                                fontSize = 13.sp,
                                fontWeight = FontWeight.Medium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                            Text(
                                text = "Успешно: ${uiState.successfulChunks}  •  Ошибок: ${uiState.failedChunks}",
                                fontSize = 12.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                        if (uiState.statusMessage.isNotBlank()) {
                            Spacer(modifier = Modifier.height(4.dp))
                            Text(
                                text = uiState.statusMessage,
                                fontSize = 12.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                }

                Spacer(modifier = Modifier.height(16.dp))
            }
            
            // Результат
            when (val result = uiState.result) {
                is SynthesisResult.Success -> {
                    persistentError = null
                    persistentErrorDetail = null
                    showUiStatus("✅ Синтез завершён", UiStatusType.Success)
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        colors = CardDefaults.cardColors(
                            containerColor = MaterialTheme.colorScheme.primaryContainer
                        )
                    ) {
                        Column(
                            modifier = Modifier.padding(16.dp)
                        ) {
                            Text(
                                text = "Успешно!",
                                fontSize = 18.sp,
                                fontWeight = FontWeight.Bold,
                                color = MaterialTheme.colorScheme.onPrimaryContainer
                            )
                            if (uiState.failedChunks > 0) {
                                Spacer(modifier = Modifier.height(6.dp))
                                Text(
                                    text = "Часть чанков не обработалась, но файл создан для демо.",
                                    fontSize = 12.sp,
                                    color = MaterialTheme.colorScheme.onPrimaryContainer
                                )
                            }
                            Spacer(modifier = Modifier.height(8.dp))
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                Button(
                                    onClick = { onPlayAudio(result.response.filePath) },
                                    modifier = Modifier.weight(1f)
                                ) {
                                    Text("Воспроизвести")
                                }
                                Button(
                                    onClick = { viewModel.exportAudioFile(result.response.filename) },
                                    modifier = Modifier.weight(1f)
                                ) {
                                    Text("Поделиться")
                                }
                            }
                        }
                    }
                }
                is SynthesisResult.Error -> {
                    LaunchedEffect(result) {
                        persistentError = result.message
                        persistentErrorDetail = ErrorDetailMapper.fromMessage(result.message)
                        showUiStatus("❌ ${result.message}", UiStatusType.Error)
                        snackbarHostState.showSnackbar(
                            message = result.message,
                            actionLabel = "OK"
                        )
                        viewModel.resetResult()
                    }
                }
                is SynthesisResult.Loading -> {
                    Box(
                        modifier = Modifier.fillMaxWidth(),
                        contentAlignment = Alignment.Center
                    ) {
                        Column(
                            horizontalAlignment = Alignment.CenterHorizontally,
                            verticalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            LinearProgressIndicator()
                            Text(
                                text = "Синтез речи...",
                                fontSize = 14.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                }
                is SynthesisResult.Idle -> {
                    // Ничего не показываем
                }
            }

            persistentError?.let { errorMessage ->
                Spacer(modifier = Modifier.height(16.dp))
                RecoveryCard(
                    errorMessage = errorMessage,
                    errorDetail = persistentErrorDetail,
                    apiHealthState = apiHealthState,
                    apiHealthMessage = apiHealthMessage,
                    onCheckApi = {
                        scope.launch {
                            checkApiHealthForRecovery()
                        }
                    },
                    onRetry = {
                        viewModel.synthesize()
                    },
                    onDismiss = {
                        persistentError = null
                        persistentErrorDetail = null
                        apiHealthState = ApiHealthState.Unknown
                        apiHealthMessage = "Нажмите «Проверить API»"
                    }
                )
            }
        }
    }
}

@Composable
private fun StatusBanner(
    message: String,
    type: UiStatusType,
) {
    val (containerColor, textColor) = when (type) {
        UiStatusType.Info -> MaterialTheme.colorScheme.secondaryContainer to MaterialTheme.colorScheme.onSecondaryContainer
        UiStatusType.Success -> MaterialTheme.colorScheme.primaryContainer to MaterialTheme.colorScheme.onPrimaryContainer
        UiStatusType.Warning -> MaterialTheme.colorScheme.tertiaryContainer to MaterialTheme.colorScheme.onTertiaryContainer
        UiStatusType.Error -> MaterialTheme.colorScheme.errorContainer to MaterialTheme.colorScheme.onErrorContainer
    }

    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = containerColor)
    ) {
        Text(
            text = message,
            modifier = Modifier.padding(12.dp),
            color = textColor,
            fontSize = 13.sp,
            fontWeight = FontWeight.Medium
        )
    }
}

@Composable
private fun SynthesisTopBarHealthBadge(
    apiHealthState: ApiHealthState,
) {
    val (label, color) = when (apiHealthState) {
        ApiHealthState.Ok -> "● OK" to MaterialTheme.colorScheme.primary
        ApiHealthState.Degraded -> "● DEG" to MaterialTheme.colorScheme.tertiary
        ApiHealthState.Error -> "● ERR" to MaterialTheme.colorScheme.error
        ApiHealthState.Checking -> "● ..." to MaterialTheme.colorScheme.secondary
        ApiHealthState.Unknown -> "● ?" to MaterialTheme.colorScheme.onSurfaceVariant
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
private fun RecoveryCard(
    errorMessage: String,
    errorDetail: ErrorDetail?,
    apiHealthState: ApiHealthState,
    apiHealthMessage: String,
    onCheckApi: () -> Unit,
    onRetry: () -> Unit,
    onDismiss: () -> Unit,
) {
    val containerColor = when (apiHealthState) {
        ApiHealthState.Ok -> MaterialTheme.colorScheme.primaryContainer
        ApiHealthState.Degraded -> MaterialTheme.colorScheme.tertiaryContainer
        ApiHealthState.Error -> MaterialTheme.colorScheme.errorContainer
        ApiHealthState.Checking -> MaterialTheme.colorScheme.secondaryContainer
        ApiHealthState.Unknown -> MaterialTheme.colorScheme.errorContainer
    }

    val textColor = when (apiHealthState) {
        ApiHealthState.Ok -> MaterialTheme.colorScheme.onPrimaryContainer
        ApiHealthState.Degraded -> MaterialTheme.colorScheme.onTertiaryContainer
        ApiHealthState.Error -> MaterialTheme.colorScheme.onErrorContainer
        ApiHealthState.Checking -> MaterialTheme.colorScheme.onSecondaryContainer
        ApiHealthState.Unknown -> MaterialTheme.colorScheme.onErrorContainer
    }

    val stateTitle = when (apiHealthState) {
        ApiHealthState.Ok -> "● Recovery: API OK"
        ApiHealthState.Degraded -> "● Recovery: API Degraded"
        ApiHealthState.Error -> "● Recovery: API Error"
        ApiHealthState.Checking -> "● Recovery: Checking"
        ApiHealthState.Unknown -> "● Recovery: Требуется проверка"
    }

    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = containerColor)
    ) {
        Column(modifier = Modifier.padding(16.dp)) {
            Text(
                text = "Ошибка синтеза",
                fontSize = 16.sp,
                fontWeight = FontWeight.Bold,
                color = textColor
            )
            Spacer(modifier = Modifier.height(6.dp))
            Text(
                text = errorMessage,
                fontSize = 13.sp,
                color = textColor
            )
            errorDetail?.let {
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = "Code: ${it.code}  •  HTTP: ${it.status}",
                    fontSize = 12.sp,
                    color = textColor
                )
            }
            Spacer(modifier = Modifier.height(10.dp))
            Text(
                text = stateTitle,
                fontSize = 13.sp,
                fontWeight = FontWeight.Medium,
                color = textColor
            )
            Text(
                text = apiHealthMessage,
                fontSize = 12.sp,
                color = textColor
            )
            Spacer(modifier = Modifier.height(12.dp))
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                OutlinedButton(
                    onClick = onCheckApi,
                    modifier = Modifier.weight(1f)
                ) {
                    Text("Проверить API")
                }
                Button(
                    onClick = onRetry,
                    modifier = Modifier.weight(1f)
                ) {
                    Text("Повторить")
                }
            }
            TextButton(onClick = onDismiss) {
                Text("Скрыть")
            }
        }
    }
}
