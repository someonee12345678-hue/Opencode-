package local.universal.builder.core

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

private class PretendTab(
    override val id: String,
    override val jar: Jar,
    private val engine: PretendEngine
) : EngineTab {
    private val _state = MutableStateFlow(TabState())
    override val state: StateFlow<TabState> = _state.asStateFlow()

    private val _pendingAsk = MutableStateFlow<PageAsks?>(null)
    override val pendingAsk: StateFlow<PageAsks?> = _pendingAsk.asStateFlow()

    private val _grantedVisitPermissions = MutableStateFlow<Map<String, Set<SitePermission>>>(emptyMap())
    override val grantedVisitPermissions: StateFlow<Map<String, Set<SitePermission>>> =
        _grantedVisitPermissions.asStateFlow()

    var closed: Boolean = false
        private set

    override fun load(url: String) {
        check(!closed) { "Tab is closed." }
        check(engine.currentChoices?.canGoOnline == true) { "Cannot load before setup is complete." }
        val host = Address.extractHostOnly(url) ?: "unknown"
        val secure = url.startsWith("https://")
        _state.value = _state.value.copy(
            url = url,
            title = "Loaded $host",
            progress = 100,
            isLoading = false,
            security = if (secure) SecurityState.SECURE else SecurityState.INSECURE
        )
        engine.leaving.record(
            siteUrlOrHost = url,
            contactedUrlOrHost = url,
            kind = LeavingKind.PAGE,
            allowed = true,
            reason = "Page load",
            isPrivate = jar.isPrivate
        )
    }

    fun simulateTrackerBlocked(trackerUrl: String) {
        val currentUrl = _state.value.url
        val choices = engine.currentChoices
        val blocked = choices?.trackers != TrackerChoice.DONT_BLOCK
        engine.leaving.record(
            siteUrlOrHost = currentUrl,
            contactedUrlOrHost = trackerUrl,
            kind = LeavingKind.SCRIPT,
            allowed = !blocked,
            reason = if (blocked) "Tracker blocked" else "Tracker allowed",
            isPrivate = jar.isPrivate
        )
    }

    fun simulatePermissionRequest(permission: SitePermission, onResult: (Boolean) -> Unit) {
        val choices = engine.currentChoices
        val policy = when (permission) {
            SitePermission.CAMERA -> choices?.camera
            SitePermission.MICROPHONE -> choices?.microphone
            SitePermission.LOCATION -> choices?.location
            SitePermission.NOTIFICATIONS -> choices?.notifications
            else -> PermissionPolicy.ASK_EACH_TIME
        }
        if (policy == PermissionPolicy.NEVER) {
            onResult(false)
            return
        }
        val host = Address.extractHostOnly(_state.value.url) ?: "unknown"
        val ask = PageAsks.PermissionAsk(
            id = "ask-${permission.name}",
            siteHost = host,
            permission = permission,
            message = "Allow ${permission.label} for this visit?"
        ) { granted ->
            if (granted) {
                val map = _grantedVisitPermissions.value.toMutableMap()
                val existing = map[host].orEmpty()
                map[host] = existing + permission
                _grantedVisitPermissions.value = map
            }
            _pendingAsk.value = null
            onResult(granted)
        }
        _pendingAsk.value = ask
    }

    override fun stop() {
        _state.value = _state.value.copy(isLoading = false)
    }

    override fun reload() {
        if (_state.value.url.isNotEmpty()) load(_state.value.url)
    }

    override fun goBack() {}
    override fun goForward() {}
    override fun findInPage(query: String) {}
    override fun findNext() {}
    override fun findPrevious() {}
    override fun clearFind() {}

    override fun setDesktopMode(enabled: Boolean) {
        _state.value = _state.value.copy(desktopMode = enabled)
    }

    override fun clearVisitPermissions(siteHost: String) {
        val map = _grantedVisitPermissions.value.toMutableMap()
        map.remove(siteHost)
        _grantedVisitPermissions.value = map
    }

    override fun close() {
        _pendingAsk.value?.dismiss()
        _pendingAsk.value = null
        closed = true
    }
}

private class PretendEngine : BrowserEngine {
    override val name: String = "PretendEngine"
    override val version: String = "1.0.0"
    override val leaving: LeavingLog = LeavingLog()

    private val _applyReport = MutableStateFlow(ApplyReport())
    override val applyReport: StateFlow<ApplyReport> = _applyReport.asStateFlow()

    var currentChoices: Choices? = null
        private set

    override var onTabOpenedByPage: ((EngineTab) -> Unit)? = null

    val openedTabs = mutableListOf<PretendTab>()
    val wipedCategories = mutableSetOf<Wipe>()
    val forgottenSites = mutableSetOf<String>()
    var closed: Boolean = false
        private set

    override fun apply(choices: Choices) {
        currentChoices = choices
        _applyReport.value = ApplyReport(unsupported = emptyList(), leavingNotice = null)
    }

    override fun open(jar: Jar): EngineTab {
        val tab = PretendTab("tab-${openedTabs.size + 1}", jar, this)
        openedTabs += tab
        return tab
    }

    override suspend fun wipe(what: Set<Wipe>) {
        wipedCategories += what
        if (Wipe.HISTORY in what || Wipe.ALL_SITE_DATA in what) {
            leaving.clear()
        }
    }

    override suspend fun forgetSite(host: String): Boolean {
        forgottenSites += host
        leaving.clearSite(host)
        openedTabs.forEach { it.clearVisitPermissions(host) }
        return true
    }

    override fun close() {
        openedTabs.forEach { it.close() }
        closed = true
    }
}

class PretendEngineRoundTripTest {

    @Test
    fun passesThroughSetupOpenAskBlockWipeAndClose() = runTest {
        val engine = PretendEngine()

        // 1. Setup: start incomplete, then complete with camera asking each time.
        val incomplete = Choices()
        assertFalse(incomplete.canGoOnline)

        val ready = Choices.strict().copy(camera = PermissionPolicy.ASK_EACH_TIME)
        assertTrue(ready.canGoOnline)
        engine.apply(ready)

        // 2. Open everyday tab and load a page.
        val tab = engine.open(Jar.EVERYDAY) as PretendTab
        tab.load("https://meeting.example.com/room?token=abc")
        assertEquals("https://meeting.example.com/room?token=abc", tab.state.value.url)
        assertEquals(SecurityState.SECURE, tab.state.value.security)

        // 3. Ask: page requests camera (allowed for visit) and microphone (Policy NEVER -> refused immediately).
        var micResult: Boolean? = null
        tab.simulatePermissionRequest(SitePermission.MICROPHONE) { micResult = it }
        assertEquals(false, micResult)
        assertNull(tab.pendingAsk.value)

        var camResult: Boolean? = null
        tab.simulatePermissionRequest(SitePermission.CAMERA) { camResult = it }
        val pending = tab.pendingAsk.value as PageAsks.PermissionAsk
        assertEquals(SitePermission.CAMERA, pending.permission)
        pending.answer(true)
        assertEquals(true, camResult)
        assertEquals(setOf(SitePermission.CAMERA), tab.grantedVisitPermissions.value["meeting.example.com"])

        // 4. Block: tracker is blocked and logged without query strings.
        tab.simulateTrackerBlocked("https://track.example.net/c.js?user=123")
        val summary = engine.leaving.summaryForSite("meeting.example.com")
        assertEquals(1, summary.totalContacted)
        assertEquals(1, summary.totalBlocked)

        // 5. Private tab writes nothing to Leaving.
        val privateTab = engine.open(Jar.PRIVATE) as PretendTab
        privateTab.load("https://secret.example.org/doc")
        privateTab.simulateTrackerBlocked("https://ads.example.net/x.js")
        assertEquals(2, engine.leaving.snapshot().size)

        // 6. Forget site & Wipe & Close.
        assertTrue(engine.forgetSite("meeting.example.com"))
        assertTrue(engine.leaving.forSite("meeting.example.com").isEmpty())
        assertTrue(tab.grantedVisitPermissions.value["meeting.example.com"].isNullOrEmpty())

        engine.wipe(setOf(Wipe.COOKIES, Wipe.HISTORY, Wipe.CACHE, Wipe.ALL_SITE_DATA))
        assertTrue(Wipe.COOKIES in engine.wipedCategories)
        assertTrue(engine.leaving.snapshot().isEmpty())

        engine.close()
        assertTrue(engine.closed)
        assertTrue(tab.closed)
        assertTrue(privateTab.closed)
    }
}
