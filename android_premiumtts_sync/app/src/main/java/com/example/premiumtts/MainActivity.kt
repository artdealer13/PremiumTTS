package com.example.premiumtts

import android.Manifest
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.example.premiumtts.data.model.Voice
import com.example.premiumtts.ui.screen.*
import com.example.premiumtts.ui.theme.PremiumTTSTheme
import com.example.premiumtts.ui.viewmodel.HistoryViewModel
import com.example.premiumtts.ui.viewmodel.MainViewModel
import com.example.premiumtts.ui.viewmodel.ReaderViewModel
import com.example.premiumtts.ui.viewmodel.SynthesisViewModel
import com.example.premiumtts.util.AudioPlayer
import com.google.gson.Gson
import org.koin.android.ext.android.inject
import org.koin.androidx.compose.koinViewModel
import java.net.URLDecoder
import java.net.URLEncoder
import java.nio.charset.StandardCharsets

class MainActivity : ComponentActivity() {

    // Используем Koin-синглтон чтобы ReaderViewModel и PlayerScreen работали с одним плеером
    private val audioPlayer: AudioPlayer by inject()

    private val notificationPermissionLauncher =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { /* no-op */ }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()

        // Запрашиваем разрешение на уведомления (Android 13+)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            notificationPermissionLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
        }

        setContent {
            PremiumTTSTheme {
                Surface(
                    modifier = Modifier.fillMaxSize(),
                    color = MaterialTheme.colorScheme.background
                ) {
                    AppNavigation(audioPlayer = audioPlayer)
                }
            }
        }
    }

    override fun onDestroy() {
        super.onDestroy()
        audioPlayer.stop()
    }
}

@Composable
fun AppNavigation(audioPlayer: AudioPlayer) {
    val navController = rememberNavController()
    var currentAudioPath by remember { mutableStateOf<String?>(null) }
    
    Box(modifier = Modifier.fillMaxSize()) {
        NavHost(
            navController = navController,
            startDestination = "main"
        ) {
            composable("main") {
                val viewModel: MainViewModel = koinViewModel()
                
                MainScreen(
                    viewModel = viewModel,
                    onVoiceSelected = { voice ->
                        val voiceJson = Gson().toJson(voice)
                        val encodedVoice = URLEncoder.encode(voiceJson, StandardCharsets.UTF_8.toString())
                        navController.navigate("synthesis/$encodedVoice")
                    },
                    onNavigateToHistory = {
                        navController.navigate("history")
                    },
                    onNavigateToReader = {
                        navController.navigate("reader")
                    }
                )
            }
            
            composable(
                route = "synthesis/{voiceJson}",
                arguments = listOf(navArgument("voiceJson") { type = NavType.StringType })
            ) { backStackEntry ->
                val viewModel: SynthesisViewModel = koinViewModel()
                val voiceJson = backStackEntry.arguments?.getString("voiceJson") ?: ""
                val decodedVoice = URLDecoder.decode(voiceJson, StandardCharsets.UTF_8.toString())
                val voice = Gson().fromJson(decodedVoice, Voice::class.java)
                
                SynthesisScreen(
                    voice = voice,
                    viewModel = viewModel,
                    onBack = {
                        navController.popBackStack()
                    },
                    onPlayAudio = { filePath ->
                        currentAudioPath = filePath
                    }
                )
            }
            
            composable("history") {
                val viewModel: HistoryViewModel = koinViewModel()
                
                HistoryScreen(
                    viewModel = viewModel,
                    onBack = {
                        navController.popBackStack()
                    },
                    onPlayAudio = { filePath ->
                        currentAudioPath = filePath
                    }
                )
            }

            composable("reader") {
                val viewModel: ReaderViewModel = koinViewModel()
                val mainViewModel: MainViewModel = koinViewModel()
                val mainUiState by mainViewModel.uiState.collectAsState()

                ReaderScreen(
                    viewModel = viewModel,
                    voices = mainUiState.voices,
                    onBack = {
                        navController.popBackStack()
                    }
                )
            }
        }
        
        // Плеер внизу экрана как overlay
        currentAudioPath?.let { filePath ->
            Box(
                modifier = Modifier
                    .align(Alignment.BottomCenter)
                    .fillMaxWidth()
            ) {
                PlayerScreen(
                    filePath = filePath,
                    audioPlayer = audioPlayer,
                    onClose = {
                        currentAudioPath = null
                    }
                )
            }
        }
    }
}
