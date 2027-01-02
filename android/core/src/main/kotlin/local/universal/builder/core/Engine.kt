package local.universal.builder.core

import java.util.concurrent.atomic.AtomicBoolean
import kotlinx.coroutines.flow.StateFlow

enum class Wipe {
    COOKIES,
    HISTORY,
    CACHE,
    SITE_PERMISSIONS,
    ALL_SITE_DATA
}

enum class SecurityState {
    NONE,
    SECURE,
    INSECURE,
    LOCAL
}

enum class SitePermission(val label: String) {
    CAMERA("Camera"),
    MICROPHONE("Microphone"),
    LOCATION("Location"),
    NOTIFICATIONS("Notifications"),
    MEDIA_PLAYBACK("Protected media"),
    STORAGE_ACCESS("Storage access"),
    LOCAL_NETWORK("Devices on your own network"),
    OTHER("Other permission")
}

data class UnsupportedChoice(
    val question: ChoiceQuestion,
    val detail: String
)

data class ApplyReport(
    val unsupported: List<UnsupportedChoice> = emptyList(),
    val leavingNotice: String? = null
)

data class TabState(
    val url: String = "",
    val title: String = "",
    val progress: Int = 0,
    val isLoading: Boolean = false,
    val canGoBack: Boolean = false,
    val canGoForward: Boolean = false,
    val security: SecurityState = SecurityState.NONE,
    val desktopMode: Boolean = false,
    val crashed: Boolean = false,
    val error: String? = null,
    val findMatchCount: Int = 0,
    val findCurrentIndex: Int = 0
)

class OnceAnswer<T>(
    private val defaultValue: T,
    private val onResult: (T) -> Unit
) {
    private val resolved = AtomicBoolean(false)

    val isAnswered: Boolean
        get() = resolved.get()

    fun answer(value: T): Boolean {
        if (resolved.compareAndSet(false, true)) {
            onResult(value)
            return true
        }
        return false
    }

    fun answerDefault(): Boolean = answer(defaultValue)
}

sealed class PageAsks {
    abstract val id: String
    abstract val siteHost: String
    abstract val isAnswered: Boolean
    abstract fun dismiss()

    class PermissionAsk(
        override val id: String,
        override val siteHost: String,
        val permission: SitePermission,
        val message: String,
        onAnswer: (Boolean) -> Unit
    ) : PageAsks() {
        private val gate = OnceAnswer(defaultValue = false, onResult = onAnswer)
        override val isAnswered: Boolean get() = gate.isAnswered
        fun answer(allowForThisVisit: Boolean): Boolean = gate.answer(allowForThisVisit)
        override fun dismiss() {
            gate.answerDefault()
        }
    }

    class AlertAsk(
        override val id: String,
        override val siteHost: String,
        val title: String,
        val message: String,
        onAcknowledge: () -> Unit
    ) : PageAsks() {
        private val gate = OnceAnswer(defaultValue = Unit) { onAcknowledge() }
        override val isAnswered: Boolean get() = gate.isAnswered
        fun acknowledge(): Boolean = gate.answer(Unit)
        override fun dismiss() {
            gate.answerDefault()
        }
    }

    class ConfirmAsk(
        override val id: String,
        override val siteHost: String,
        val title: String,
        val message: String,
        onAnswer: (Boolean) -> Unit
    ) : PageAsks() {
        private val gate = OnceAnswer(defaultValue = false, onResult = onAnswer)
        override val isAnswered: Boolean get() = gate.isAnswered
        fun answer(yes: Boolean): Boolean = gate.answer(yes)
        override fun dismiss() {
            gate.answerDefault()
        }
    }

    class TextAsk(
        override val id: String,
        override val siteHost: String,
        val title: String,
        val message: String,
        val defaultText: String,
        onAnswer: (String?) -> Unit
    ) : PageAsks() {
        private val gate = OnceAnswer<String?>(defaultValue = null, onResult = onAnswer)
        override val isAnswered: Boolean get() = gate.isAnswered
        fun answer(text: String?): Boolean = gate.answer(text)
        override fun dismiss() {
            gate.answerDefault()
        }
    }

    data class ChoiceItem(
        val id: String,
        val label: String,
        val selected: Boolean = false,
        val disabled: Boolean = false
    )

    class ChoiceAsk(
        override val id: String,
        override val siteHost: String,
        val title: String,
        val items: List<ChoiceItem>,
        val multiple: Boolean,
        onAnswer: (List<String>?) -> Unit
    ) : PageAsks() {
        private val gate = OnceAnswer<List<String>?>(defaultValue = null, onResult = onAnswer)
        override val isAnswered: Boolean get() = gate.isAnswered
        fun answer(selectedIds: List<String>?): Boolean = gate.answer(selectedIds)
        override fun dismiss() {
            gate.answerDefault()
        }
    }

    class FileAsk(
        override val id: String,
        override val siteHost: String,
        val title: String,
        val mimeTypes: List<String>,
        val multiple: Boolean,
        onAnswer: (List<String>?) -> Unit
    ) : PageAsks() {
        private val gate = OnceAnswer<List<String>?>(defaultValue = null, onResult = onAnswer)
        override val isAnswered: Boolean get() = gate.isAnswered
        fun answer(fileUris: List<String>?): Boolean = gate.answer(fileUris)
        override fun dismiss() {
            gate.answerDefault()
        }
    }

    class DownloadAsk(
        override val id: String,
        override val siteHost: String,
        val url: String,
        val fileName: String,
        val mimeType: String,
        val contentLength: Long,
        onAnswer: (Boolean) -> Unit
    ) : PageAsks() {
        private val gate = OnceAnswer(defaultValue = false, onResult = onAnswer)
        override val isAnswered: Boolean get() = gate.isAnswered
        fun answer(save: Boolean): Boolean = gate.answer(save)
        override fun dismiss() {
            gate.answerDefault()
        }
    }

    class UnsupportedAsk(
        override val id: String,
        override val siteHost: String,
        val message: String,
        onAcknowledge: () -> Unit
    ) : PageAsks() {
        private val gate = OnceAnswer(defaultValue = Unit) { onAcknowledge() }
        override val isAnswered: Boolean get() = gate.isAnswered
        fun acknowledge(): Boolean = gate.answer(Unit)
        override fun dismiss() {
            gate.answerDefault()
        }
    }
}

interface EngineTab {
    val id: String
    val jar: Jar
    val state: StateFlow<TabState>
    val pendingAsk: StateFlow<PageAsks?>
    val grantedVisitPermissions: StateFlow<Map<String, Set<SitePermission>>>

    fun load(url: String)
    fun stop()
    fun reload()
    fun goBack()
    fun goForward()
    fun findInPage(query: String)
    fun findNext()
    fun findPrevious()
    fun clearFind()
    fun setDesktopMode(enabled: Boolean)
    fun clearVisitPermissions(siteHost: String)
    fun close()
}

interface BrowserEngine {
    val name: String
    val version: String
    val leaving: LeavingLog
    val applyReport: StateFlow<ApplyReport>

    /** A page opened a link in a new tab. The tab is already in the same cookie jar. */
    var onTabOpenedByPage: ((EngineTab) -> Unit)?

    fun apply(choices: Choices)
    fun open(jar: Jar): EngineTab
    suspend fun wipe(what: Set<Wipe>)
    suspend fun forgetSite(host: String): Boolean
    fun close()
}
