package local.universal.builder.engine.gecko

import android.content.Context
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
    context: Context,
    private val androidPermissionRequester: (Array<String>, (Boolean) -> Unit) -> Unit,
    private val onDownloadApproved: (url: String, fileName: String, mimeType: String) -> Unit
) : BrowserEngine {

    override val name: String = "GeckoView"
    override val version: String = org.mozilla.geckoview.BuildConfig.MOZ_APP_VERSION
    override val leaving: LeavingLog = LeavingLog()

    private val _applyReport = MutableStateFlow(
        ApplyReport(leavingNotice = LEAVING_NOTICE)
    )
    override val applyReport: StateFlow<ApplyReport> = _applyReport.asStateFlow()

    private val runtime: GeckoRuntime
    private val openTabs = CopyOnWriteArrayList<GeckoTab>()

    @Volatile
    private var currentChoices: Choices? = null

    init {
        val runtimeSettings = GeckoRuntimeSettings.Builder()
            .remoteDebuggingEnabled(false)
            .consoleOutput(false)
            .aboutConfigEnabled(false)
            .automaticFontSizeAdjustment(true)
            .build()

        runtime = GeckoRuntime.create(context.applicationContext, runtimeSettings)
    }

    override fun apply(choices: Choices) {
        currentChoices = choices
        val unsupported = mutableListOf<UnsupportedChoice>()
        val cb = runtime.settings.contentBlocking

        // 1. Cookies
        when (choices.cookies) {
            CookieChoice.SITE_ONLY -> {
                cb.setCookieBehavior(ContentBlocking.CookieBehavior.ACCEPT_FIRST_PARTY)
            }
            CookieChoice.ISOLATED_JARS -> {
                cb.setCookieBehavior(ContentBlocking.CookieBehavior.ACCEPT_FIRST_PARTY_AND_ISOLATE_OTHERS)
            }
            CookieChoice.CLEAR_ON_CLOSE -> {
                cb.setCookieBehavior(ContentBlocking.CookieBehavior.ACCEPT_FIRST_PARTY)
            }
            CookieChoice.BLOCK_ALL -> {
                cb.setCookieBehavior(ContentBlocking.CookieBehavior.ACCEPT_NONE)
            }
            null -> Unit
        }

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

        val etpLevel = when (choices.trackers) {
            TrackerChoice.BLOCK_KNOWN -> ContentBlocking.EtpLevel.DEFAULT
            TrackerChoice.BLOCK_STRICT -> ContentBlocking.EtpLevel.STRICT
            TrackerChoice.DONT_BLOCK -> ContentBlocking.EtpLevel.NONE
            null -> ContentBlocking.EtpLevel.DEFAULT
        }
        cb.setEnhancedTrackingProtectionLevel(etpLevel)
        cb.setStrictSocialTrackingProtection(choices.trackers == TrackerChoice.BLOCK_STRICT)

        // 4. Global Privacy Control ("Don't sell or share my data")
        if (choices.globalPrivacyControl == GlobalPrivacyChoice.SEND) {
            unsupported += UnsupportedChoice(
                question = ChoiceQuestion.GLOBAL_PRIVACY_CONTROL,
                detail = "This engine can't send the \"Don't sell or share\" header through a public setting yet."
            )
        }

        // 5. Dangerous site warnings (Google Safe Browsing lists)
        when (choices.dangerousSiteWarnings) {
            SafeBrowsingChoice.ON -> cb.setSafeBrowsing(ContentBlocking.SafeBrowsing.DEFAULT)
            SafeBrowsingChoice.OFF -> cb.setSafeBrowsing(ContentBlocking.SafeBrowsing.NONE)
            null -> cb.setSafeBrowsing(ContentBlocking.SafeBrowsing.NONE)
        }

        // 6. Encrypted DNS (DoH)
        if (choices.dns == DnsChoice.ENCRYPTED_FALLBACK || choices.dns == DnsChoice.ENCRYPTED_ONLY) {
            unsupported += UnsupportedChoice(
                question = ChoiceQuestion.DNS,
                detail = "This engine can't set encrypted DNS (DoH) on its own yet. Use Android's Private DNS setting until supported."
            )
        }

        _applyReport.value = ApplyReport(
            unsupported = unsupported,
            leavingNotice = LEAVING_NOTICE
        )
    }

    override fun open(jar: Jar): EngineTab {
        val tab = GeckoTab(
            id = "gecko-tab-${UUID.randomUUID()}",
            jar = jar,
            runtime = runtime,
            leaving = leaving,
            choicesProvider = { currentChoices },
            androidPermissionRequester = androidPermissionRequester,
            onDownloadApproved = onDownloadApproved
        )
        openTabs += tab
        return tab
    }

    override suspend fun wipe(what: Set<Wipe>) {
        var flags = 0L
        if (Wipe.COOKIES in what) {
            flags = flags or StorageController.ClearFlags.COOKIES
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
            flags = flags or StorageController.ClearFlags.SITE_DATA
            leaving.clear()
        }
        if (Wipe.ALL_SITE_DATA in what) {
            leaving.clear()
        }
        if (flags != 0L) {
            runtime.storageController.clearData(flags).await()
        }
    }

    override suspend fun forgetSite(host: String): Boolean {
        val cleanHost = host.trim().lowercase()
        if (cleanHost.isEmpty()) return false
        runtime.storageController.clearDataFromHost(cleanHost, StorageController.ClearFlags.ALL).await()
        leaving.clearSite(cleanHost)
        openTabs.forEach { it.clearVisitPermissions(cleanHost) }
        return true
    }

    override fun close() {
        val tabsSnapshot = openTabs.toList()
        openTabs.clear()
        tabsSnapshot.forEach { it.close() }
        runtime.shutdown()
    }

    companion object {
        const val LEAVING_NOTICE = "Pages and blocked trackers only, for now"
    }
}
