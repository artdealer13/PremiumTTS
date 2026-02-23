package com.example.premiumtts.ui.screen

import android.provider.OpenableColumns
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.premiumtts.data.model.Book
import com.example.premiumtts.data.model.TextSegment
import com.example.premiumtts.data.model.Voice
import com.example.premiumtts.ui.viewmodel.ReaderViewModel

/**
 * Экран читалки с подсветкой предложений и TTS
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ReaderScreen(
    viewModel: ReaderViewModel,
    voices: List<Voice>,
    onBack: () -> Unit
) {
    val uiState by viewModel.uiState.collectAsState()
    val snackbarHostState = remember { SnackbarHostState() }
    var voiceMenuExpanded by remember { mutableStateOf(false) }
    val context = androidx.compose.ui.platform.LocalContext.current
    val importLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocument()
    ) { uri ->
        if (uri == null) return@rememberLauncherForActivityResult
        try {
            val resolver = context.contentResolver
            val displayName = resolver.query(uri, null, null, null, null)?.use { cursor ->
                val index = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                if (index >= 0 && cursor.moveToFirst()) cursor.getString(index) else null
            }
            val safeName = (displayName ?: "book_${System.currentTimeMillis()}.txt")
                .replace(Regex("[^a-zA-Z0-9._-]"), "_")

            val booksDir = java.io.File(context.filesDir, "books").apply { mkdirs() }
            val targetFile = java.io.File(booksDir, safeName)
            resolver.openInputStream(uri)?.use { input ->
                targetFile.outputStream().use { output -> input.copyTo(output) }
            }
            viewModel.importBook(targetFile)
        } catch (e: Exception) {
            viewModel.clearError()
        }
    }

    LaunchedEffect(Unit) {
        viewModel.loadBooks()
    }

    LaunchedEffect(voices, uiState.selectedVoice) {
        viewModel.syncVoices(voices)
    }

    Scaffold(
        snackbarHost = { SnackbarHost(snackbarHostState) },
        topBar = {
            TopAppBar(
                title = { Text("Читалка + TTS") },
                navigationIcon = {
                    IconButton(onClick = {
                        if (uiState.currentBook != null) {
                            viewModel.closeCurrentBook()
                        } else {
                            onBack()
                        }
                    }) {
                        Icon(Icons.Default.ArrowBack, contentDescription = "Назад")
                    }
                },
                actions = {
                    if (uiState.currentBook != null) {
                        Box {
                            IconButton(onClick = { voiceMenuExpanded = true }) {
                                Icon(Icons.Default.Settings, contentDescription = "Настройки")
                            }
                            DropdownMenu(
                                expanded = voiceMenuExpanded,
                                onDismissRequest = { voiceMenuExpanded = false }
                            ) {
                                if (voices.isEmpty()) {
                                    DropdownMenuItem(
                                        text = { Text("Нет доступных голосов") },
                                        onClick = { voiceMenuExpanded = false }
                                    )
                                } else {
                                    voices.forEach { voice ->
                                        DropdownMenuItem(
                                            text = { Text("${voice.name} (${voice.language})") },
                                            onClick = {
                                                viewModel.setVoice(voice)
                                                voiceMenuExpanded = false
                                            }
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
            )
        }
    ) { paddingValues ->
        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(paddingValues)
        ) {
            if (uiState.currentBook == null) {
                BookListContent(
                    books = uiState.books,
                    onBookClick = { viewModel.openBook(it) },
                    onDeleteBook = { viewModel.deleteBook(it) },
                    onImportBook = {
                        importLauncher.launch(
                            arrayOf(
                                "text/plain",
                                "text/html",
                                "application/xhtml+xml",
                                "application/epub+zip",
                                "application/xml",
                                "text/xml"
                            )
                        )
                    }
                )
            } else {
                ReaderContent(
                    book = uiState.currentBook!!,
                    segments = uiState.segments,
                    currentIndex = uiState.currentSegmentIndex,
                    selectedVoice = uiState.selectedVoice,
                    playbackSpeed = uiState.playbackSpeed,
                    isPlaying = uiState.isPlaying,
                    isPaused = uiState.isPaused,
                    isSynthesizing = uiState.isSynthesizing,
                    onPlayPause = { viewModel.togglePlayPause() },
                    onSeekBackward = { viewModel.seekBackward() },
                    onSeekForward = { viewModel.seekForward() },
                    onPrevious = { viewModel.moveToPreviousSegment() },
                    onNext = { viewModel.moveToNextSegment() },
                    onSentenceClick = { index -> viewModel.jumpToSegment(index) },
                    onSentenceLongPress = { index -> viewModel.startFromSegment(index) },
                    onSpeedSelected = { speed -> viewModel.setPlaybackSpeed(speed) }
                )
            }

            if (uiState.isLoading) {
                CircularProgressIndicator(modifier = Modifier.align(Alignment.Center))
            }
        }

        uiState.error?.let { error ->
            LaunchedEffect(error) {
                snackbarHostState.showSnackbar(message = error, actionLabel = "OK")
                viewModel.clearError()
            }
        }
    }
}

@Composable
fun BookListContent(
    books: List<Book>,
    onBookClick: (Book) -> Unit,
    onDeleteBook: (Book) -> Unit,
    onImportBook: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(16.dp)
    ) {
        Button(
            onClick = onImportBook,
            modifier = Modifier.fillMaxWidth()
        ) {
            Icon(Icons.Default.Add, contentDescription = null)
            Spacer(modifier = Modifier.width(8.dp))
            Text("Импортировать книгу")
        }

        Spacer(modifier = Modifier.height(16.dp))

        if (books.isEmpty()) {
            Text(
                text = "Нет книг. Импортируйте TXT или EPUB файл.",
                style = MaterialTheme.typography.bodyLarge,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(16.dp)
            )
        } else {
            LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                itemsIndexed(books) { _, book ->
                    BookItem(
                        book = book,
                        onClick = { onBookClick(book) },
                        onDelete = { onDeleteBook(book) }
                    )
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun BookItem(
    book: Book,
    onClick: () -> Unit,
    onDelete: () -> Unit
) {
    Card(onClick = onClick, modifier = Modifier.fillMaxWidth()) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Column(modifier = Modifier.weight(1f)) {
                Text(text = book.title, fontSize = 18.sp, fontWeight = FontWeight.Bold)
                Text(
                    text = book.author,
                    fontSize = 14.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                if (book.currentPosition > 0) {
                    Text(
                        text = "Прогресс: ${book.currentPosition}/${book.totalSentences}",
                        fontSize = 12.sp,
                        color = MaterialTheme.colorScheme.primary
                    )
                }
            }
            IconButton(onClick = onDelete) {
                Icon(
                    Icons.Default.Delete,
                    contentDescription = "Удалить",
                    tint = MaterialTheme.colorScheme.error
                )
            }
        }
    }
}

@Composable
fun ReaderContent(
    book: Book,
    segments: List<TextSegment>,
    currentIndex: Int,
    selectedVoice: Voice?,
    playbackSpeed: Float,
    isPlaying: Boolean,
    isPaused: Boolean,
    isSynthesizing: Boolean,
    onPlayPause: () -> Unit,
    onSeekBackward: () -> Unit,
    onSeekForward: () -> Unit,
    onPrevious: () -> Unit,
    onNext: () -> Unit,
    onSentenceClick: (Int) -> Unit,
    onSentenceLongPress: (Int) -> Unit,
    onSpeedSelected: (Float) -> Unit
) {
    val listState = rememberLazyListState()

    // Автоскролл к текущему предложению
    LaunchedEffect(currentIndex) {
        if (segments.isNotEmpty() && currentIndex < segments.size) {
            // Показываем 2 предложения выше текущего для контекста
            val scrollTarget = (currentIndex - 2).coerceAtLeast(0)
            listState.animateScrollToItem(index = scrollTarget)
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(horizontal = 16.dp, vertical = 8.dp)
    ) {
        // Заголовок книги
        Text(text = book.title, fontSize = 20.sp, fontWeight = FontWeight.Bold)
        Text(
            text = book.author,
            fontSize = 14.sp,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(bottom = 8.dp)
        )
        Text(
            text = "Голос: ${selectedVoice?.name ?: "не выбран"}",
            fontSize = 12.sp,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(bottom = 8.dp)
        )

        Row(
            modifier = Modifier.padding(bottom = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            listOf(1.0f, 1.25f, 1.5f).forEach { speed ->
                FilterChip(
                    selected = playbackSpeed == speed,
                    onClick = { onSpeedSelected(speed) },
                    label = { Text("${speed}x") }
                )
            }
        }

        // Прогресс-бар
        LinearProgressIndicator(
            progress = { currentIndex.toFloat() / segments.size.coerceAtLeast(1) },
            modifier = Modifier.fillMaxWidth()
        )
        Text(
            text = "${currentIndex + 1} из ${segments.size}",
            fontSize = 12.sp,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier
                .align(Alignment.End)
                .padding(bottom = 8.dp)
        )

        // Список всех предложений с подсветкой текущего
        LazyColumn(
            state = listState,
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth(),
            verticalArrangement = Arrangement.spacedBy(2.dp),
            contentPadding = PaddingValues(vertical = 4.dp)
        ) {
            itemsIndexed(segments) { index, segment ->
                SentenceItem(
                    text = segment.text,
                    isCurrent = index == currentIndex,
                    isActivelyPlaying = isPlaying && index == currentIndex,
                    isSynthesizing = isSynthesizing && index == currentIndex,
                    onClick = { onSentenceClick(index) },
                    onLongClick = { onSentenceLongPress(index) }
                )
            }
        }

        ReaderStatusBar(
            isPlaying = isPlaying,
            isPaused = isPaused,
            isSynthesizing = isSynthesizing,
            playbackSpeed = playbackSpeed,
            remainingSentences = (segments.size - currentIndex - 1).coerceAtLeast(0),
            eta = estimateEta(segments, currentIndex, playbackSpeed),
            modifier = Modifier.fillMaxWidth()
        )

        // Индикатор синтеза
        if (isSynthesizing) {
            LinearProgressIndicator(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(vertical = 4.dp)
            )
        } else {
            Spacer(modifier = Modifier.height(8.dp))
        }

        // Кнопки управления
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(bottom = 8.dp),
            horizontalArrangement = Arrangement.SpaceEvenly,
            verticalAlignment = Alignment.CenterVertically
        ) {
            IconButton(
                onClick = onPrevious,
                enabled = currentIndex > 0
            ) {
                Icon(
                    Icons.Default.KeyboardArrowLeft,
                    contentDescription = "Предыдущее",
                    modifier = Modifier.size(32.dp)
                )
            }

            TextButton(
                onClick = onSeekBackward,
                enabled = isPlaying || isPaused
            ) {
                Text("↺ -10с")
            }

            FloatingActionButton(
                onClick = onPlayPause,
                containerColor = MaterialTheme.colorScheme.primary
            ) {
                if (isSynthesizing) {
                    CircularProgressIndicator(
                        color = MaterialTheme.colorScheme.onPrimary,
                        strokeWidth = 3.dp,
                        modifier = Modifier.size(24.dp)
                    )
                } else {
                    Text(
                        text = if (isPlaying) "II" else ">",
                        color = MaterialTheme.colorScheme.onPrimary,
                        style = MaterialTheme.typography.titleLarge,
                    )
                }
            }

            TextButton(
                onClick = onSeekForward,
                enabled = isPlaying || isPaused
            ) {
                Text("+10с ↻")
            }

            IconButton(
                onClick = onNext,
                enabled = currentIndex < segments.size - 1
            ) {
                Icon(
                    Icons.Default.KeyboardArrowRight,
                    contentDescription = "Следующее",
                    modifier = Modifier.size(32.dp)
                )
            }
        }
    }
}

@Composable
private fun ReaderStatusBar(
    isPlaying: Boolean,
    isPaused: Boolean,
    isSynthesizing: Boolean,
    playbackSpeed: Float,
    remainingSentences: Int,
    eta: String,
    modifier: Modifier = Modifier
) {
    val statusText = when {
        isSynthesizing -> "Синтез…"
        isPlaying -> "Воспроизведение"
        isPaused -> "Пауза"
        else -> "Готово"
    }

    Surface(
        modifier = modifier,
        tonalElevation = 2.dp,
        shape = RoundedCornerShape(10.dp),
        color = MaterialTheme.colorScheme.surfaceVariant
    ) {
        Column(modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = statusText,
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = "ETA: $eta",
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            Spacer(modifier = Modifier.height(2.dp))
            Text(
                text = "Скорость: ${playbackSpeed}x • Осталось: $remainingSentences • Удерживайте предложение, чтобы читать с него",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

private fun estimateEta(segments: List<TextSegment>, currentIndex: Int, playbackSpeed: Float): String {
    if (segments.isEmpty() || currentIndex >= segments.lastIndex) return "00:00"
    val remainingChars = segments
        .drop(currentIndex + 1)
        .sumOf { it.text.length }
    val charsPerSecond = 14.0 * playbackSpeed.coerceAtLeast(0.5f)
    val totalSeconds = kotlin.math.ceil(remainingChars / charsPerSecond).toInt().coerceAtLeast(0)
    val minutes = totalSeconds / 60
    val seconds = totalSeconds % 60
    return "%02d:%02d".format(minutes, seconds)
}

@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun SentenceItem(
    text: String,
    isCurrent: Boolean,
    isActivelyPlaying: Boolean,
    isSynthesizing: Boolean,
    onClick: () -> Unit,
    onLongClick: () -> Unit
) {
    val backgroundColor = when {
        isSynthesizing -> MaterialTheme.colorScheme.tertiaryContainer
        isActivelyPlaying -> MaterialTheme.colorScheme.primaryContainer
        isCurrent -> MaterialTheme.colorScheme.secondaryContainer.copy(alpha = 0.6f)
        else -> MaterialTheme.colorScheme.surface
    }
    val textColor = when {
        isSynthesizing -> MaterialTheme.colorScheme.onTertiaryContainer
        isActivelyPlaying -> MaterialTheme.colorScheme.onPrimaryContainer
        isCurrent -> MaterialTheme.colorScheme.onSecondaryContainer
        else -> MaterialTheme.colorScheme.onSurface
    }

    Text(
        text = text,
        fontSize = 17.sp,
        lineHeight = 26.sp,
        color = textColor,
        fontWeight = if (isCurrent) FontWeight.SemiBold else FontWeight.Normal,
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(8.dp))
            .background(backgroundColor)
            .combinedClickable(
                onClick = onClick,
                onLongClick = onLongClick
            )
            .padding(
                horizontal = 12.dp,
                vertical = if (isCurrent) 10.dp else 5.dp
            )
    )
}
