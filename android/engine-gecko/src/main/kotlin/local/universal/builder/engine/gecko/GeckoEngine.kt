package local.universal.builder.engine.gecko

import android.content.Context
import java.io.InputStream
import java.util.UUID
import java.util.concurrent.CopyOnWriteArrayList
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import local.universal.builder.core.ApplyReport
import local.universal.builder.core.BrowserEngine
import local.universal.builder.core.ChoiceQuestion
import local.universal.builder.core.Choices
import local.universal.builder.core.CookieChoice
import local.universal.builder.core.DnsChoice
import local.universal.builder.core.EngineTab
import local.universal.builder.core.FingerprintingChoice
import local.universal.builder.core.GlobalPrivacyChoice
import local.universal.builder.core.PermissionPolicy
import local.universal.builder.core.Jar
import local.universal.builder.core.LeavingLog
import local.universal.builder.core.SafeBrowsingChoice
import local.universal.builder.core.TrackerChoice
import local.universal.builder.core.UnsupportedChoice
import local.universal.builder.core.Wipe
import org.mozilla.geckoview.ContentBlocking
import org.mozilla.geckoview.GeckoRuntime
import org.mozilla.geckoview.GeckoRuntimeSettings
import org.mozilla.geckoview.StorageController

class GeckoEngine(
    private val context: Context,
    private val androidPermissionRequester: (Array<String>, (Boolean) -> Unit) -> Unit,
    private val onDownloadApproved: (fileName: String, mimeType: String, body: InputStream) -> Unit
) : BrowserEngine {

    override val name: String = "GeckoView"
    override val version: String = org.mozilla.geckoview.BuildConfig.MOZ_APP_VERSION
    override val leaving: LeavingLog = LeavingLog()

    private val _applyReport = MutableStateFlow(
        ApplyReport(leavingNotice = LEAVING_NOTICE)
    )
    override val applyReport: StateFlow<ApplyReport> = _applyReport.asStateFlow()

    // Not started until the first rules are applied, so nothing goes online during setup.
    private var startedRuntime: GeckoRuntime? = null
    private val openTabs = CopyOnWriteArrayList<GeckoTab>()

    override var onTabOpenedByPage: ((EngineTab) -> Unit)? = null

    @Volatile
    private var currentChoices: Choices? = null

    private fun startRuntime(choices: Choices): GeckoRuntime {
        startedRuntime?.let { return it }
        val settings = GeckoRuntimeSettings.Builder()
            .remoteDebuggingEnabled(false)
            .consoleOutput(false)
            .aboutConfigEnabled(false)
            .automaticFontSizeAdjustment(true)
            .loginAutofillEnabled(false)
            .globalPrivacyControlEnabled(choices.globalPrivacyControl == GlobalPrivacyChoice.SEND)
            .contentBlocking(ContentBlocking.Settings.Builder().build())
            .build()
        // Set before the engine starts, so its very first lookup already follows the rules.
        applyTo(settings, choices)
        return GeckoRuntime.create(context.applicationContext, settings).also { startedRuntime = it }
    }

    override fun apply(choices: Choices) {
        currentChoices = choices
        val running = startedRuntime
        if (running == null) startRuntime(choices) else applyTo(running.settings, choices)

        val unsupported = mutableListOf<UnsupportedChoice>()
        if (choices.notifications == PermissionPolicy.ASK_EACH_TIME) {
            unsupported += UnsupportedChoice(
                question = ChoiceQuestion.NOTIFICATIONS,
                detail = "Sites can't show notifications in this version, so every request is refused."
            )
        }
        _applyReport.value = ApplyReport(unsupported = unsupported, leavingNotice = LEAVING_NOTICE)
    }

    private fun applyTo(settings: GeckoRuntimeSettings, choices: Choices) {
        val cb = settings.contentBlocking

        // 1. Cookies
        val cookieRule = when (choices.cookies) {
            CookieChoice.ISOLATED_JARS -> ContentBlocking.CookieBehavior.ACCEPT_FIRST_PARTY_AND_ISOLATE_OTHERS
            CookieChoice.BLOCK_ALL -> ContentBlocking.CookieBehavior.ACCEPT_NONE
            CookieChoice.SITE_ONLY,
            CookieChoice.CLEAR_ON_CLOSE,
            null -> ContentBlocking.CookieBehavior.ACCEPT_FIRST_PARTY
        }
        cb.setCookieBehavior(cookieRule)
        cb.setCookieBehaviorPrivateMode(cookieRule)

        // 2. Trackers + 3. Fingerprinting
        val baseAntiTracking = when (choices.trackers) {
            TrackerChoice.BLOCK_KNOWN -> ContentBlocking.AntiTracking.DEFAULT
            TrackerChoice.BLOCK_STRICT -> ContentBlocking.AntiTracking.STRICT
            TrackerChoice.DONT_BLOCK -> ContentBlocking.AntiTracking.NONE
            null -> ContentBlocking.AntiTracking.DEFAULT
        }
        val combinedAntiTracking = when (choices.fingerprinting) {
            FingerprintingChoice.PROTECT ->
                baseAntiTracking or ContentBlocking.AntiTracking.FINGERPRINTING
            FingerprintingChoice.DONT_PROTECT ->
                baseAntiTracking and ContentBlocking.AntiTracking.FINGERPRINTING.inv()
            null -> baseAntiTracking
        }
        cb.setAntiTracking(combinedAntiTracking)
        val protect = choices.fingerprinting != FingerprintingChoice.DONT_PROTECT
        settings.setFingerprintingProtection(protect)
        settings.setFingerprintingProtectionPrivateBrowsing(protect)
        settings.setBaselineFingerprintingProtection(protect)

        val etpLevel = when (choices.trackers) {
            TrackerChoice.BLOCK_KNOWN -> ContentBlocking.EtpLevel.DEFAULT
            TrackerChoice.BLOCK_STRICT -> ContentBlocking.EtpLevel.STRICT
            TrackerChoice.DONT_BLOCK -> ContentBlocking.EtpLevel.NONE
            null -> ContentBlocking.EtpLevel.DEFAULT
        }
        cb.setEnhancedTrackingProtectionLevel(etpLevel)
        cb.setStrictSocialTrackingProtection(choices.trackers == TrackerChoice.BLOCK_STRICT)

        // 4. Global Privacy Control ("Don't sell or share my data")
        settings.setGlobalPrivacyControl(choices.globalPrivacyControl == GlobalPrivacyChoice.SEND)

        // 5. Dangerous site warnings (Google Safe Browsing lists)
        when (choices.dangerousSiteWarnings) {
            SafeBrowsingChoice.ON -> cb.setSafeBrowsing(ContentBlocking.SafeBrowsing.DEFAULT)
            SafeBrowsingChoice.OFF -> cb.setSafeBrowsing(ContentBlocking.SafeBrowsing.NONE)
            null -> cb.setSafeBrowsing(ContentBlocking.SafeBrowsing.NONE)
        }

        // 6. Encrypted DNS (DoH)
        val dnsUrl = choices.resolvedDnsUrl()
        settings.setDohAutoselectEnabled(false)
        if (dnsUrl == null) {
            settings.setTrustedRecursiveResolverMode(GeckoRuntimeSettings.TRR_MODE_DISABLED)
        } else {
            settings.setTrustedRecursiveResolverUri(dnsUrl)
            settings.setTrustedRecursiveResolverMode(
                if (choices.dns == DnsChoice.ENCRYPTED_ONLY) {
                    GeckoRuntimeSettings.TRR_MODE_ONLY
                } else {
                    GeckoRuntimeSettings.TRR_MODE_FIRST
                }
            )
        }
    }

    override fun open(jar: Jar): EngineTab = makeTab(jar, openNow = true)

    private fun makeTab(jar: Jar, openNow: Boolean): GeckoTab {
        val tab = GeckoTab(
            context = context.applicationContext,
            id = "gecko-tab-${UUID.randomUUID()}",
            jar = jar,
            runtime = checkNotNull(startedRuntime) { "Rules must be applied before a tab is opened." },
            leaving = leaving,
            choicesProvider = { currentChoices },
            androidPermissionRequester = androidPermissionRequester,
            onDownloadApproved = onDownloadApproved,
            onPageWantsTab = { sameJar ->
                makeTab(sameJar, openNow = false).also { onTabOpenedByPage?.invoke(it) }
            },
            onClosed = { openTabs -= it },
            openNow = openNow
        )
        openTabs += tab
        return tab
    }

    override suspend fun wipe(what: Set<Wipe>) {
        var flags = 0L
        if (Wipe.COOKIES in what) {
            flags = flags or StorageController.ClearFlags.COOKIES or
                // Sign-ins also live outside cookies.
                StorageController.ClearFlags.DOM_STORAGES or
                StorageController.ClearFlags.AUTH_SESSIONS
        }
        if (Wipe.CACHE in what) {
            flags = flags or StorageController.ClearFlags.ALL_CACHES
        }
        if (Wipe.SITE_PERMISSIONS in what) {
            flags = flags or StorageController.ClearFlags.PERMISSIONS
        }
        if (Wipe.ALL_SITE_DATA in what) {
            flags = flags or StorageController.ClearFlags.ALL
        }
        if (Wipe.HISTORY in what) {
            leaving.clear()
        }
        if (Wipe.ALL_SITE_DATA in what) {
            leaving.clear()
        }
        if (flags != 0L) {
            startedRuntime?.storageController?.clearData(flags)?.await()
        }
    }

    override suspend fun forgetSite(host: String): Boolean {
        val cleanHost = host.trim().lowercase()
        if (cleanHost.isEmpty()) return false
        val storage = startedRuntime?.storageController ?: return false
        val bare = cleanHost.removePrefix("www.")
        // With and without www, because many sites set their sign-in on one and show the other.
        for (name in setOf(cleanHost, bare, "www.$bare")) {
            storage.clearDataFromHost(name, StorageController.ClearFlags.ALL).await()
        }
        leaving.clearSite(cleanHost)
        openTabs.forEach { it.clearVisitPermissions(cleanHost) }
        return true
    }

    override fun close() {
        val tabsSnapshot = openTabs.toList()
        openTabs.clear()
        tabsSnapshot.forEach { it.close() }
        startedRuntime?.shutdown()
    }

    companion object {
        const val LEAVING_NOTICE = "Pages and blocked trackers only, for now"
    }
}
