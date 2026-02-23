package com.example.premiumtts.ui.screen

import androidx.compose.animation.animateColorAsState
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowBack
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.premiumtts.data.model.Voice
import com.example.premiumtts.ui.viewmodel.TextReaderViewModel

/**
 * Экран читалки текста с подсветкой (Text Reader)
 * 
 * Демонстрирует:
 * - Загрузку текста
 * - Подсветку текущего предложения при чтении
 * - Выбор голоса для озвучки
 * - Автопрокрутку к текущему предложению
 * 
 * Это базовая версия для демонстрации концепта.
 * В будущем можно добавить:
 * - Реальную синхронизацию с аудио
 * - Загрузку файлов (TXT, EPUB)
 * - Регулировку скорости чтения
 * - Сохранение позиции чтения
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TextReaderScreen(
    viewModel: TextReaderViewModel,
    availableVoices: List<Voice>,
    onBack: () -> Unit
) {
    val uiState by viewModel.uiState.collectAsState()
    val snackbarHostState = remember { SnackbarHostState() }
    var showVoicePicker by remember { mutableStateOf(false) }
    
    // Демо-текст на английском для показа учителю
    val demoText = """
        Welcome to the PremiumTTS Text Reader! This is a demonstration of synchronized text highlighting.
        
        Imagine you are learning English and need to hear the correct pronunciation of each sentence.
        
        This app can read any text aloud while highlighting the current sentence. It's perfect for language learners!
        
        You can upload your own textbooks, articles, or any learning materials. The app will read them to you sentence by sentence.
        
        Currently, this is a simple demo with simulated timing. In the future, it will use real audio synthesis for perfect synchronization.
    """.trimIndent()
    
    // Автозагрузка демо-текста при первом открытии
    LaunchedEffect(Unit) {
        if (uiState.fullText.isEmpty()) {
            viewModel.loadText(demoText)
        }
    }

    // Показать ошибку
    uiState.error?.let { error ->
        LaunchedEffect(error) {
            snackbarHostState.showSnackbar(error)
            viewModel.clearError()
        }
    }

    Scaffold(
        snackbarHost = { SnackbarHost(snackbarHostState) },
        topBar = {
            TopAppBar(
                title = { Text("Text Reader 📖") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.Default.ArrowBack, contentDescription = "Назад")
                    }
                }
            )
        },
        bottomBar = {
            // Панель управления
            Surface(
                shadowElevation = 8.dp,
                tonalElevation = 3.dp
            ) {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(16.dp)
                ) {
                    // Выбор голоса
                    OutlinedButton(
                        onClick = { showVoicePicker = true },
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text(
                            text = uiState.selectedVoice?.name ?: "Select Voice",
                            modifier = Modifier.weight(1f)
                        )
                    }
                    
                    Spacer(modifier = Modifier.height(12.dp))
                    
                    // Кнопка Play/Stop
                    Button(
                        onClick = {
                            if (uiState.isPlaying) {
                                viewModel.stopReading()
                            } else {
                                viewModel.startReading()
                            }
                        },
                        modifier = Modifier.fillMaxWidth(),
                        enabled = uiState.selectedVoice != null,
                        colors = ButtonDefaults.buttonColors(
                            containerColor = if (uiState.isPlaying) 
                                MaterialTheme.colorScheme.error 
                            else 
                                MaterialTheme.colorScheme.primary
                        )
                    ) {
                        Icon(
                            Icons.Default.PlayArrow,
                            contentDescription = if (uiState.isPlaying) "Playing" else "Play"
                        )
                        Spacer(modifier = Modifier.width(8.dp))
                        Text(if (uiState.isPlaying) "Playing..." else "Start Reading")
                    }
                }
            }
        }
    ) { paddingValues ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(paddingValues)
                .padding(16.dp)
                .verticalScroll(rememberScrollState())
        ) {
            // Заголовок
            Text(
                text = "📚 Demo: Reading English Textbook",
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Bold,
                modifier = Modifier.padding(bottom = 16.dp)
            )
            
            // Инструкция
            Card(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(bottom = 16.dp),
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.secondaryContainer
                )
            ) {
                Column(modifier = Modifier.padding(16.dp)) {
                    Text(
                        text = "How to use:",
                        fontWeight = FontWeight.Bold,
                        color = MaterialTheme.colorScheme.onSecondaryContainer
                    )
                    Text(
                        text = "1. Select a voice\n2. Press 'Start Reading'\n3. Watch sentences highlight as they're read",
                        fontSize = 14.sp,
                        color = MaterialTheme.colorScheme.onSecondaryContainer
                    )
                }
            }
            
            // Текст с подсветкой
            if (uiState.sentences.isNotEmpty()) {
                HighlightedText(
                    sentences = uiState.sentences,
                    currentIndex = uiState.currentSentenceIndex
                )
            }
        }
        
        // Диалог выбора голоса
        if (showVoicePicker) {
            AlertDialog(
                onDismissRequest = { showVoicePicker = false },
                title = { Text("Select Voice") },
                text = {
                    Column(
                        verticalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        availableVoices.forEach { voice ->
                            OutlinedCard(
                                onClick = {
                                    viewModel.setVoice(voice)
                                    showVoicePicker = false
                                },
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Column(modifier = Modifier.padding(16.dp)) {
                                    Text(voice.name, fontWeight = FontWeight.Bold)
                                    Text(
                                        voice.language,
                                        fontSize = 12.sp,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                }
                            }
                        }
                    }
                },
                confirmButton = {
                    TextButton(onClick = { showVoicePicker = false }) {
                        Text("Cancel")
                    }
                }
            )
        }
    }
}

/**
 * Компонент для отображения текста с подсветкой текущего предложения
 */
@Composable
fun HighlightedText(
    sentences: List<String>,
    currentIndex: Int
) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        sentences.forEachIndexed { index, sentence ->
            val isHighlighted = index == currentIndex
            val backgroundColor by animateColorAsState(
                targetValue = if (isHighlighted) 
                    Color(0xFFFFEB3B) // Желтая подсветка
                else 
                    Color.Transparent,
                label = "background"
            )
            
            Text(
                text = buildAnnotatedString {
                    withStyle(
                        style = SpanStyle(
                            fontWeight = if (isHighlighted) FontWeight.Bold else FontWeight.Normal,
                            fontSize = if (isHighlighted) 18.sp else 16.sp
                        )
                    ) {
                        append(sentence)
                    }
                },
                modifier = Modifier
                    .fillMaxWidth()
                    .background(
                        color = backgroundColor,
                        shape = MaterialTheme.shapes.small
                    )
                    .padding(8.dp),
                lineHeight = 24.sp
            )
        }
    }
}
