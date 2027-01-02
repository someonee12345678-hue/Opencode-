package local.universal.builder

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import local.universal.builder.core.Address
import local.universal.builder.core.AddressDecision
import local.universal.builder.core.ApplyReport
import local.universal.builder.core.BrowserEngine
import local.universal.builder.core.Choices
import local.universal.builder.core.ChoicesStore
import local.universal.builder.core.EngineTab
import local.universal.builder.core.ImportResult
import local.universal.builder.core.Jar
import local.universal.builder.core.JarCatalog
import local.universal.builder.core.LoadResult
import local.universal.builder.core.OnCloseChoice
import local.universal.builder.core.PlacedPiece
import local.universal.builder.core.SavedSession
import local.universal.builder.core.SavedTab
import local.universal.builder.core.SessionStore
import local.universal.builder.core.ViewRegistry
import local.universal.builder.core.Wipe
import local.universal.builder.core.wipeWhenClosing

enum class AppScreen {
    STARTING,
    SETUP,
    BROWSER,
    TABS,
    LEAVING,
    SETTINGS
}

data class ClosedTabRecord(
    val jar: Jar,
    val url: String
)

data class AppUiState(
    val screen: AppScreen = AppScreen.STARTING,
    val choices: Choices = Choices(),
    val damagedFileMessage: String? = null,
    val tabs: List<EngineTab> = emptyList(),
    val activeTabId: String? = null,
    val jars: List<Jar> = listOf(Jar.EVERYDAY, Jar.PRIVATE),
    val undoClosedTabs: List<ClosedTabRecord>? = null,
    val pendingExternalUrl: String? = null,
    val statusBanner: String? = null,
    val activeViewId: String = "tabs",
    val placedPieces: List<PlacedPiece> = emptyList()
) {
    val activeTab: EngineTab?
        get() = tabs.firstOrNull { it.id == activeTabId } ?: tabs.firstOrNull()
}

class BrowserController(
    val engine: BrowserEngine,
    private val choicesStore: ChoicesStore,
    private val sessionStore: SessionStore,
    private val jarCatalog: JarCatalog,
    private val viewRegistry: ViewRegistry
) {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)

    private val _uiState = MutableStateFlow(
        AppUiState(
            jars = jarCatalog.all(),
            placedPieces = viewRegistry.layout("tabs")
        )
    )
    val uiState: StateFlow<AppUiState> = _uiState.asStateFlow()

    val applyReport: StateFlow<ApplyReport> = engine.applyReport

    init {
        engine.onTabOpenedByPage = ::showTabOpenedByPage
        loadInitialChoices()
    }

    private fun showTabOpenedByPage(tab: EngineTab) {
        _uiState.update { it.copy(tabs = it.tabs + tab, activeTabId = tab.id, undoClosedTabs = null) }
    }

    /** Finishes any clean-up the phone cut short last time, and only then opens the first tab. */
    private fun startBrowsing(choices: Choices) {
        scope.launch {
            val cleaned = runCatching {
                // Permissions are for one visit, so none may outlive the app.
                engine.wipe(choices.wipeWhenClosing() + Wipe.SITE_PERMISSIONS)
            }.isSuccess
            val saved = sessionStore.load()
            val tabs = saved.tabs
                .takeIf { choices.onClose == OnCloseChoice.KEEP_TABS }.orEmpty()
                .mapNotNull { old -> jarCatalog.findById(old.jarId)?.let { engine.open(it) to old.url } }
            tabs.forEach { (tab, url) -> tab.load(url) }
            val open = tabs.map { it.first }.ifEmpty { listOf(engine.open(Jar.EVERYDAY)) }
            _uiState.update {
                it.copy(
                    screen = AppScreen.BROWSER,
                    tabs = open,
                    activeTabId = (open.getOrNull(saved.active) ?: open.first()).id,
                    statusBanner = if (cleaned) it.statusBanner else "The clean-up from last time didn't finish. Use Wipe everything in Settings."
                )
            }
        }
    }

    fun saveSession() {
        val state = _uiState.value
        val kept = if (state.choices.onClose == OnCloseChoice.KEEP_TABS) {
            state.tabs.filter { !it.jar.isPrivate && it.state.value.url.startsWith("http") }
        } else {
            emptyList()
        }
        runCatching {
            sessionStore.save(
                SavedSession(
                    tabs = kept.map { SavedTab(it.state.value.url, it.jar.id) },
                    active = kept.indexOfFirst { it.id == state.activeTabId }.coerceAtLeast(0),
                    customJars = state.jars.filter { it != Jar.EVERYDAY && it != Jar.PRIVATE }
                )
            )
        }
    }

    /** Coming back after the app was closed but not stopped. */
    fun ensureTab() {
        val state = _uiState.value
        if (state.choices.canGoOnline && state.tabs.isEmpty() && state.screen != AppScreen.STARTING) openTab(Jar.EVERYDAY)
    }

    private fun loadInitialChoices() {
        when (val result = choicesStore.load()) {
            is LoadResult.Loaded -> {
                val loaded = result.choices
                if (loaded.canGoOnline) {
                    engine.apply(loaded)
                    _uiState.update { it.copy(choices = loaded, damagedFileMessage = null) }
                    startBrowsing(loaded)
                } else {
                    _uiState.update {
                        it.copy(
                            screen = AppScreen.SETUP,
                            choices = loaded,
                            damagedFileMessage = null
                        )
                    }
                }
            }
            LoadResult.Missing -> {
                _uiState.update {
                    it.copy(
                        screen = AppScreen.SETUP,
                        choices = Choices(),
                        damagedFileMessage = null
                    )
                }
            }
            is LoadResult.Damaged -> {
                _uiState.update {
                    it.copy(
                        screen = AppScreen.SETUP,
                        choices = Choices(),
                        damagedFileMessage = "Your saved choices file was damaged and set aside. Please choose your rules again."
                    )
                }
            }
        }
    }

    fun completeSetup(choices: Choices) {
        if (!choices.canGoOnline) return
        choicesStore.save(choices)
        engine.apply(choices)

        val currentTabs = _uiState.value.tabs
        val updatedTabs = if (currentTabs.isEmpty()) {
            listOf(engine.open(Jar.EVERYDAY))
        } else {
            currentTabs
        }
        val activeId = _uiState.value.activeTabId ?: updatedTabs.first().id

        _uiState.update {
            it.copy(
                screen = AppScreen.BROWSER,
                choices = choices,
                damagedFileMessage = null,
                tabs = updatedTabs,
                activeTabId = activeId
            )
        }
    }

    fun updateChoices(updated: Choices) {
        if (!updated.canGoOnline) return
        choicesStore.save(updated)
        engine.apply(updated)
        _uiState.update { it.copy(choices = updated) }
    }

    fun navigateTo(screen: AppScreen) {
        if (!_uiState.value.choices.canGoOnline && screen != AppScreen.SETUP) {
            return
        }
        _uiState.update { it.copy(screen = screen) }
    }

    fun openTab(jar: Jar, url: String? = null, switchToBrowser: Boolean = true): EngineTab? {
        if (!_uiState.value.choices.canGoOnline) return null
        val tab = engine.open(jar)
        _uiState.update { current ->
            current.copy(
                tabs = current.tabs + tab,
                activeTabId = tab.id,
                undoClosedTabs = null,
                screen = if (switchToBrowser) AppScreen.BROWSER else current.screen
            )
        }
        if (!url.isNullOrBlank()) {
            tab.load(url)
        }
        return tab
    }

    fun selectTab(tabId: String, switchToBrowser: Boolean = true) {
        _uiState.update { current ->
            if (current.tabs.any { it.id == tabId }) {
                current.copy(
                    activeTabId = tabId,
                    screen = if (switchToBrowser) AppScreen.BROWSER else current.screen
                )
            } else {
                current
            }
        }
    }

    fun closeTab(tabId: String) {
        val current = _uiState.value
        val index = current.tabs.indexOfFirst { it.id == tabId }
        if (index == -1) return
        val target = current.tabs[index]
        target.close()

        val remaining = current.tabs.filterNot { it.id == tabId }
        val finalTabs = if (remaining.isEmpty() && current.choices.canGoOnline) {
            listOf(engine.open(Jar.EVERYDAY))
        } else {
            remaining
        }
        val nextActive = when {
            current.activeTabId != tabId -> current.activeTabId
            finalTabs.isEmpty() -> null
            index < finalTabs.size -> finalTabs[index].id
            else -> finalTabs.last().id
        }

        _uiState.update {
            it.copy(
                tabs = finalTabs,
                activeTabId = nextActive
            )
        }
    }

    fun closeAllTabs() {
        val current = _uiState.value
        if (current.tabs.isEmpty()) return

        val snapshot = current.tabs
            .filter { !it.jar.isPrivate }
            .map { ClosedTabRecord(jar = it.jar, url = it.state.value.url) }

        current.tabs.forEach { it.close() }
        val freshTab = if (current.choices.canGoOnline) {
            engine.open(Jar.EVERYDAY)
        } else {
            null
        }

        _uiState.update {
            it.copy(
                tabs = listOfNotNull(freshTab),
                activeTabId = freshTab?.id,
                undoClosedTabs = snapshot.takeIf { list -> list.isNotEmpty() }
            )
        }
    }

    fun undoCloseAllTabs() {
        val toRestore = _uiState.value.undoClosedTabs ?: return
        if (!_uiState.value.choices.canGoOnline) return

        val currentTabs = _uiState.value.tabs
        val shouldReplaceBlank = currentTabs.size == 1 && currentTabs.first().state.value.url.isBlank()
        if (shouldReplaceBlank) {
            currentTabs.first().close()
        }

        val restored = toRestore.map { record ->
            val tab = engine.open(record.jar)
            if (record.url.isNotBlank()) {
                tab.load(record.url)
            }
            tab
        }
        val combined = if (shouldReplaceBlank) restored else currentTabs + restored

        _uiState.update {
            it.copy(
                tabs = combined,
                activeTabId = restored.lastOrNull()?.id ?: combined.firstOrNull()?.id,
                undoClosedTabs = null
            )
        }
    }

    fun dismissUndoBanner() {
        _uiState.update { it.copy(undoClosedTabs = null) }
    }

    fun createCustomJar(rawName: String): Result<Jar> {
        return runCatching {
            val created = jarCatalog.addCustom(rawName)
            _uiState.update { it.copy(jars = jarCatalog.all()) }
            saveSession()
            created
        }
    }

    fun submitAddressBar(rawInput: String) {
        val state = _uiState.value
        if (!state.choices.canGoOnline) return
        val tab = state.activeTab ?: openTab(Jar.EVERYDAY) ?: return

        val template = state.choices.resolvedSearchTemplate()
        when (val decision = Address.decide(rawInput, template)) {
            is AddressDecision.OpenUrl -> tab.load(decision.url)
            is AddressDecision.Search -> {
                val searchUrl = decision.searchUrl
                if (searchUrl != null) {
                    tab.load(searchUrl)
                } else {
                    showBanner("Choose a valid search address in Settings first.")
                }
            }
        }
    }

    fun receiveExternalLink(rawUrl: String) {
        val trimmed = rawUrl.trim()
        val lower = trimmed.lowercase()
        if (!lower.startsWith("http://") && !lower.startsWith("https://")) return
        _uiState.update { it.copy(pendingExternalUrl = trimmed) }
    }

    fun approveExternalLink(jar: Jar = Jar.EVERYDAY) {
        val url = _uiState.value.pendingExternalUrl ?: return
        _uiState.update { it.copy(pendingExternalUrl = null) }
        if (!_uiState.value.choices.canGoOnline) {
            showBanner("Finish setup first, then open the link again.")
            return
        }
        openTab(jar = jar, url = url, switchToBrowser = true)
    }

    fun dismissExternalLink() {
        _uiState.update { it.copy(pendingExternalUrl = null) }
    }

    fun forgetSite(host: String) {
        scope.launch {
            engine.forgetSite(host)
            showBanner("Cleared data for $host.")
        }
    }

    fun wipeEverything() {
        scope.launch {
            val currentTabs = _uiState.value.tabs
            currentTabs.forEach { it.close() }
            engine.wipe(
                setOf(
                    Wipe.COOKIES,
                    Wipe.HISTORY,
                    Wipe.CACHE,
                    Wipe.SITE_PERMISSIONS,
                    Wipe.ALL_SITE_DATA
                )
            )
            val freshTab = if (_uiState.value.choices.canGoOnline) {
                engine.open(Jar.EVERYDAY)
            } else {
                null
            }
            _uiState.update {
                it.copy(
                    tabs = listOfNotNull(freshTab),
                    activeTabId = freshTab?.id,
                    undoClosedTabs = null,
                    statusBanner = "Everything wiped."
                )
            }
        }
    }

    fun exportChoicesJson(): String = choicesStore.exportJson(_uiState.value.choices)

    fun importChoicesJson(rawJson: String): ImportResult {
        val result = choicesStore.importAndSave(rawJson)
        if (result is ImportResult.Success) {
            val imported = result.choices
            if (imported.canGoOnline) {
                engine.apply(imported)
                val tabs = _uiState.value.tabs.ifEmpty { listOf(engine.open(Jar.EVERYDAY)) }
                _uiState.update {
                    it.copy(
                        choices = imported,
                        tabs = tabs,
                        activeTabId = it.activeTabId ?: tabs.first().id,
                        screen = if (it.screen == AppScreen.SETUP) AppScreen.BROWSER else it.screen,
                        statusBanner = "Choices imported."
                    )
                }
            } else {
                _uiState.update {
                    it.copy(
                        choices = imported,
                        screen = AppScreen.SETUP,
                        statusBanner = "Imported choices still have open questions."
                    )
                }
            }
        }
        return result
    }

    fun showBanner(message: String) {
        _uiState.update { it.copy(statusBanner = message) }
    }

    fun clearBanner() {
        _uiState.update { it.copy(statusBanner = null) }
    }

    fun handleAppClosing() {
        val choices = _uiState.value.choices
        if (!choices.canGoOnline) return

        val closeTabs = choices.onClose == OnCloseChoice.CLOSE_TABS ||
            choices.onClose == OnCloseChoice.CLOSE_AND_WIPE

        if (closeTabs) {
            _uiState.value.tabs.forEach { it.close() }
            _uiState.update { it.copy(tabs = emptyList(), activeTabId = null, undoClosedTabs = null) }
        }

        val wipeSet = choices.wipeWhenClosing()
        if (wipeSet.isNotEmpty()) {
            scope.launch {
                engine.wipe(wipeSet)
            }
        }
    }
}
