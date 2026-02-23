package com.example.premiumtts.ui.screen

import androidx.compose.foundation.layout.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.example.premiumtts.util.AudioPlayer
import kotlinx.coroutines.delay

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PlayerScreen(
    filePath: String,
    audioPlayer: AudioPlayer,
    onClose: () -> Unit
) {
    var isPlaying by remember { mutableStateOf(false) }
    var currentPosition by remember { mutableStateOf(0) }
    var duration by remember { mutableStateOf(0) }
    
    LaunchedEffect(filePath) {
        duration = 0
        audioPlayer.playAudio(filePath) {
            isPlaying = false
        }
        isPlaying = true
    }
    
    // Single polling loop: duration is cached once available (it doesn't change during playback)
    // Интервал 500ms снижает IPC spam ("Process seems to be sending too many oneway calls")
    LaunchedEffect(Unit) {
        while (true) {
            isPlaying = audioPlayer.isPlaying()
            if (isPlaying) {
                currentPosition = audioPlayer.getCurrentPosition()
                if (duration == 0) duration = audioPlayer.getDuration()
            }
            delay(500)
        }
    }
    
    DisposableEffect(Unit) {
        onDispose {
            audioPlayer.stop()
        }
    }
    
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .padding(16.dp),
        elevation = CardDefaults.cardElevation(defaultElevation = 8.dp)
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Text(
                text = "Воспроизведение",
                style = MaterialTheme.typography.titleMedium
            )
            
            Spacer(modifier = Modifier.height(16.dp))
            
            Row(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                IconButton(onClick = {
                    if (isPlaying) {
                        audioPlayer.pause()
                    } else {
                        audioPlayer.resume()
                    }
                }) {
                    Text(
                        text = if (isPlaying) "⏸" else "▶",
                        style = MaterialTheme.typography.headlineMedium
                    )
                }
                
                IconButton(onClick = {
                    audioPlayer.stop()
                    onClose()
                }) {
                    Text(
                        text = "⏹",
                        style = MaterialTheme.typography.headlineMedium
                    )
                }
            }
            
            Spacer(modifier = Modifier.height(8.dp))
            
            if (duration > 0) {
                Text(
                    text = "${formatTime(currentPosition)} / ${formatTime(duration)}",
                    style = MaterialTheme.typography.bodyMedium
                )
            }
        }
    }
}

private fun formatTime(milliseconds: Int): String {
    val seconds = milliseconds / 1000
    val minutes = seconds / 60
    val remainingSeconds = seconds % 60
    return String.format("%d:%02d", minutes, remainingSeconds)
}
