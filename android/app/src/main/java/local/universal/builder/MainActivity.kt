package local.universal.builder

import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.core.content.ContextCompat
import androidx.lifecycle.lifecycleScope
import java.io.BufferedInputStream
import java.net.HttpURLConnection
import java.net.URL
import java.nio.charset.StandardCharsets
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import local.universal.builder.core.ImportResult
import local.universal.builder.core.PageAsks
import local.universal.builder.ui.BrowserScreen
import local.universal.builder.ui.BuilderTheme
import local.universal.builder.ui.ExternalLinkDialog
import local.universal.builder.ui.LeavingScreen
import local.universal.builder.ui.PageAsksHost
import local.universal.builder.ui.SettingsScreen
import local.universal.builder.ui.SetupScreen
import local.universal.builder.ui.TabsScreen

class MainActivity : ComponentActivity() {

    private lateinit var parts: AppParts

    private var pendingPermissionCallback: ((Boolean) -> Unit)? = null
    private var pendingFileAsk: PageAsks.FileAsk? = null
    private var pendingDownload: PendingDownload? = null

    private val requestPermissionsLauncher = registerForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { results ->
        val allGranted = results.isNotEmpty() && results.values.all { it }
        pendingPermissionCallback?.invoke(allGranted)
        pendingPermissionCallback = null
    }

    private val pickSingleFileLauncher = registerForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { uri ->
        val ask = pendingFileAsk
        pendingFileAsk = null
        ask?.answer(uri?.let { listOf(it.toString()) })
    }

    private val pickMultipleFilesLauncher = registerForActivityResult(
        ActivityResultContracts.OpenMultipleDocuments()
    ) { uris ->
        val ask = pendingFileAsk
        pendingFileAsk = null
        ask?.answer(uris.map { it.toString() }.takeIf { it.isNotEmpty() })
    }

    private val createDownloadDocumentLauncher = registerForActivityResult(
        ActivityResultContracts.CreateDocument("*/*")
    ) { targetUri ->
        val download = pendingDownload
        pendingDownload = null
        if (targetUri != null && download != null) {
            saveDownloadToUri(download, targetUri)
        } else if (download != null) {
            parts.controller.showBanner("Download canceled.")
        }
    }

    private val exportChoicesLauncher = registerForActivityResult(
        ActivityResultContracts.CreateDocument("application/json")
    ) { targetUri ->
        if (targetUri == null) return@registerForActivityResult
        lifecycleScope.launch {
            val result = withContext(Dispatchers.IO) {
                runCatching {
                    val json = parts.controller.exportChoicesJson()
                    contentResolver.openOutputStream(targetUri)?.use { out ->
                        out.write(json.toByteArray(StandardCharsets.UTF_8))
                    } ?: error("Could not open file for writing.")
                }
            }
            if (result.isSuccess) {
                parts.controller.showBanner("Choices exported.")
            } else {
                parts.controller.showBanner("Could not export choices.")
            }
        }
    }

    private val importChoicesLauncher = registerForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { sourceUri ->
        if (sourceUri == null) return@registerForActivityResult
        lifecycleScope.launch {
            val rawResult = withContext(Dispatchers.IO) {
                runCatching {
                    contentResolver.openInputStream(sourceUri)?.use { input ->
                        input.readBytes().toString(StandardCharsets.UTF_8)
                    } ?: error("Could not open file for reading.")
                }
            }
            rawResult.onSuccess { rawJson ->
                when (val imported = parts.controller.importChoicesJson(rawJson)) {
                    is ImportResult.Success -> Unit
                    is ImportResult.Rejected -> parts.controller.showBanner(imported.reason)
                }
            }.onFailure {
                parts.controller.showBanner("Could not read that file.")
            }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()

        parts = (application as BuilderApplication).parts
        parts.attachActivityBridges(
            requestPermissions = ::requestAndroidPermissionsOnDemand,
            requestDownloadSave = ::launchAndroidSaveScreen
        )

        handleIncomingIntent(intent)

        setContent {
            BuilderTheme {
                val controller = parts.controller
                val uiState by controller.uiState.collectAsState()
                val applyReport by controller.applyReport.collectAsState()
                val leavingEvents by controller.engine.leaving.events.collectAsState()
                val activeTab = uiState.activeTab
                val pendingAsk by activeTab?.pendingAsk?.collectAsState()
                    ?: remember { kotlinx.coroutines.flow.MutableStateFlow<PageAsks?>(null) }.collectAsState()
                val activeTabState by activeTab?.state?.collectAsState()
                    ?: remember { kotlinx.coroutines.flow.MutableStateFlow(local.universal.builder.core.TabState()) }.collectAsState()

                BackHandler(enabled = uiState.screen != AppScreen.SETUP && uiState.screen != AppScreen.BROWSER) {
                    controller.navigateTo(AppScreen.BROWSER)
                }

                BackHandler(enabled = uiState.screen == AppScreen.BROWSER && activeTabState.canGoBack) {
                    activeTab?.goBack()
                }

                when (uiState.screen) {
                    AppScreen.SETUP -> {
                        SetupScreen(
                            initialChoices = uiState.choices,
                            damagedFileMessage = uiState.damagedFileMessage,
                            onComplete = { completed -> controller.completeSetup(completed) }
                        )
                    }

                    AppScreen.BROWSER -> {
                        BrowserScreen(
                            uiState = uiState,
                            applyReport = applyReport,
                            surfaceHost = parts.surfaceHost,
                            leavingSummaryForUrl = { url -> controller.engine.leaving.summaryForSite(url) },
                            onSubmitAddress = { text -> controller.submitAddressBar(text) },
                            onSelectTab = { id -> controller.selectTab(id, switchToBrowser = true) },
                            onCloseTab = { id -> controller.closeTab(id) },
                            onNewTab = { jar -> controller.openTab(jar, switchToBrowser = true) },
                            onCreateCustomJar = { name -> controller.createCustomJar(name) },
                            onCloseAllTabs = { controller.closeAllTabs() },
                            onUndoCloseAllTabs = { controller.undoCloseAllTabs() },
                            onDismissUndo = { controller.dismissUndoBanner() },
                            onOpenTabsScreen = { controller.navigateTo(AppScreen.TABS) },
                            onOpenLeavingScreen = { controller.navigateTo(AppScreen.LEAVING) },
                            onOpenSettingsScreen = { controller.navigateTo(AppScreen.SETTINGS) },
                            onForgetSite = { host -> controller.forgetSite(host) },
                            onDismissBanner = { controller.clearBanner() }
                        )
                    }

                    AppScreen.TABS -> {
                        TabsScreen(
                            tabs = uiState.tabs,
                            activeTabId = uiState.activeTabId,
                            jars = uiState.jars,
                            hasUndo = uiState.undoClosedTabs != null,
                            onBack = { controller.navigateTo(AppScreen.BROWSER) },
                            onSelectTab = { id -> controller.selectTab(id, switchToBrowser = true) },
                            onCloseTab = { id -> controller.closeTab(id) },
                            onNewTab = { jar -> controller.openTab(jar, switchToBrowser = true) },
                            onCreateCustomJar = { name -> controller.createCustomJar(name) },
                            onCloseAll = { controller.closeAllTabs() },
                            onUndoCloseAll = { controller.undoCloseAllTabs() },
                            onDismissUndo = { controller.dismissUndoBanner() }
                        )
                    }

                    AppScreen.LEAVING -> {
                        LeavingScreen(
                            events = leavingEvents,
                            totalsBySite = controller.engine.leaving.totalsBySite(),
                            leavingNotice = applyReport.leavingNotice,
                            onBack = { controller.navigateTo(AppScreen.BROWSER) },
                            onClear = { controller.engine.leaving.clear() }
                        )
                    }

                    AppScreen.SETTINGS -> {
                        SettingsScreen(
                            choices = uiState.choices,
                            engineName = controller.engine.name,
                            engineVersion = controller.engine.version,
                            applyReport = applyReport,
                            onBack = { controller.navigateTo(AppScreen.BROWSER) },
                            onUpdateChoices = { updated -> controller.updateChoices(updated) },
                            onExportChoices = { exportChoicesLauncher.launch("builder-choices.json") },
                            onImportChoices = { importChoicesLauncher.launch(arrayOf("application/json", "*/*")) },
                            onWipeEverything = { controller.wipeEverything() }
                        )
                    }
                }

                PageAsksHost(
                    ask = pendingAsk,
                    onLaunchFileChooser = { ask -> launchFileChooser(ask) }
                )

                val externalUrl = uiState.pendingExternalUrl
                if (externalUrl != null) {
                    ExternalLinkDialog(
                        url = externalUrl,
                        canGoOnline = uiState.choices.canGoOnline,
                        onOpenInJar = { jar -> controller.approveExternalLink(jar) },
                        onDismiss = { controller.dismissExternalLink() }
                    )
                }
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        handleIncomingIntent(intent)
    }

    override fun onDestroy() {
        parts.detachActivityBridges()
        if (isFinishing && !isChangingConfigurations) {
            parts.controller.handleAppClosing()
        }
        super.onDestroy()
    }

    private fun handleIncomingIntent(intent: Intent?) {
        if (intent?.action != Intent.ACTION_VIEW) return
        val data: Uri = intent.data ?: return
        val scheme = data.scheme?.lowercase()
        if (scheme == "http" || scheme == "https") {
            parts.controller.receiveExternalLink(data.toString())
        }
    }

    private fun requestAndroidPermissionsOnDemand(
        permissions: Array<String>,
        callback: (Boolean) -> Unit
    ) {
        val missing = permissions.filter { perm ->
            ContextCompat.checkSelfPermission(this, perm) != PackageManager.PERMISSION_GRANTED
        }
        if (missing.isEmpty()) {
            callback(true)
            return
        }
        pendingPermissionCallback?.invoke(false)
        pendingPermissionCallback = callback
        requestPermissionsLauncher.launch(missing.toTypedArray())
    }

    private fun launchFileChooser(ask: PageAsks.FileAsk) {
        pendingFileAsk?.dismiss()
        pendingFileAsk = ask
        val mimeTypes = ask.mimeTypes
            .map { it.trim() }
            .filter { it.isNotEmpty() }
            .ifEmpty { listOf("*/*") }
            .toTypedArray()

        if (ask.multiple) {
            pickMultipleFilesLauncher.launch(mimeTypes)
        } else {
            pickSingleFileLauncher.launch(mimeTypes)
        }
    }

    private fun launchAndroidSaveScreen(download: PendingDownload) {
        pendingDownload = download
        createDownloadDocumentLauncher.launch(download.fileName)
    }

    private fun saveDownloadToUri(download: PendingDownload, targetUri: Uri) {
        parts.controller.showBanner("Saving ${download.fileName}...")
        lifecycleScope.launch {
            val result = withContext(Dispatchers.IO) {
                runCatching {
                    val lower = download.url.lowercase()
                    require(lower.startsWith("http://") || lower.startsWith("https://")) {
                        "Only http and https downloads are allowed."
                    }
                    val connection = (URL(download.url).openConnection() as HttpURLConnection).apply {
                        instanceFollowRedirects = true
                        connectTimeout = 15_000
                        readTimeout = 30_000
                    }
                    try {
                        val code = connection.responseCode
                        require(code in 200..299) { "Server returned $code." }
                        BufferedInputStream(connection.inputStream).use { input ->
                            contentResolver.openOutputStream(targetUri)?.use { output ->
                                input.copyTo(output)
                            } ?: error("Could not open save destination.")
                        }
                    } finally {
                        connection.disconnect()
                    }
                }
            }
            if (result.isSuccess) {
                parts.controller.showBanner("Saved ${download.fileName}. Not opened automatically.")
            } else {
                parts.controller.showBanner("Download failed: ${result.exceptionOrNull()?.message ?: "unknown error"}")
            }
        }
    }
}
