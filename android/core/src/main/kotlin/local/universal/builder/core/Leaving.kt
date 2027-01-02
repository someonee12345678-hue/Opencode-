package local.universal.builder.core

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.serialization.Serializable

@Serializable
enum class LeavingKind {
    PAGE,
    PICTURE,
    SCRIPT,
    OTHER
}

@Serializable
data class LeavingEvent(
    val timestampMillis: Long,
    val siteHost: String,
    val contactedHost: String,
    val kind: LeavingKind,
    val allowed: Boolean,
    val reason: String
)

data class SiteLeavingSummary(
    val siteHost: String,
    val totalContacted: Int,
    val totalBlocked: Int,
    val uniqueContactedHosts: Int,
    val uniqueBlockedHosts: Int
)

class LeavingLog(
    private val maxRows: Int = MAX_ROWS,
    private val clock: () -> Long = { System.currentTimeMillis() }
) {
    private val lock = Any()
    private val buffer = ArrayDeque<LeavingEvent>(maxRows)
    private val _events = MutableStateFlow<List<LeavingEvent>>(emptyList())
    val events: StateFlow<List<LeavingEvent>> = _events.asStateFlow()

    fun record(
        siteUrlOrHost: String,
        contactedUrlOrHost: String,
        kind: LeavingKind,
        allowed: Boolean,
        reason: String,
        isPrivate: Boolean,
        timestampMillis: Long = clock()
    ): LeavingEvent? {
        if (isPrivate) return null

        val cleanContacted = Address.extractHostOnly(contactedUrlOrHost) ?: return null
        val cleanSite = Address.extractHostOnly(siteUrlOrHost) ?: cleanContacted
        val cleanReason = sanitizeReason(reason)

        val event = LeavingEvent(
            timestampMillis = timestampMillis,
            siteHost = cleanSite,
            contactedHost = cleanContacted,
            kind = kind,
            allowed = allowed,
            reason = cleanReason
        )

        synchronized(lock) {
            while (buffer.size >= maxRows) {
                buffer.removeFirst()
            }
            buffer.addLast(event)
            _events.value = buffer.toList()
        }
        return event
    }

    fun snapshot(): List<LeavingEvent> = synchronized(lock) { buffer.toList() }

    fun blockedOnly(): List<LeavingEvent> = snapshot().filter { !it.allowed }

    fun forSite(siteUrlOrHost: String): List<LeavingEvent> {
        val host = Address.extractHostOnly(siteUrlOrHost) ?: return emptyList()
        return snapshot().filter { it.siteHost.equals(host, ignoreCase = true) }
    }

    fun summaryForSite(siteUrlOrHost: String): SiteLeavingSummary {
        val host = Address.extractHostOnly(siteUrlOrHost) ?: ""
        val siteEvents = if (host.isEmpty()) emptyList() else forSite(host)
        return buildSummary(host, siteEvents)
    }

    fun totalsBySite(): List<SiteLeavingSummary> {
        val grouped = snapshot().groupBy { it.siteHost }
        return grouped.entries
            .map { (siteHost, list) -> buildSummary(siteHost, list) }
            .sortedByDescending { it.totalContacted }
    }

    fun clear() {
        synchronized(lock) {
            buffer.clear()
            _events.value = emptyList()
        }
    }

    fun clearSite(siteUrlOrHost: String) {
        val host = Address.extractHostOnly(siteUrlOrHost) ?: return
        synchronized(lock) {
            val remaining = buffer.filterNot { it.siteHost.equals(host, ignoreCase = true) }
            buffer.clear()
            buffer.addAll(remaining)
            _events.value = buffer.toList()
        }
    }

    private fun buildSummary(siteHost: String, events: List<LeavingEvent>): SiteLeavingSummary {
        val (contacted, blocked) = events.partition { it.allowed }
        return SiteLeavingSummary(
            siteHost = siteHost,
            totalContacted = contacted.size,
            totalBlocked = blocked.size,
            uniqueContactedHosts = contacted.map { it.contactedHost }.toSet().size,
            uniqueBlockedHosts = blocked.map { it.contactedHost }.toSet().size
        )
    }

    private fun sanitizeReason(raw: String): String {
        val trimmed = raw.trim()
        if (trimmed.isEmpty()) return "unspecified"
        val stripped = trimmed
            .replace(Regex("https?://\\S+", RegexOption.IGNORE_CASE), "")
            .replace(Regex("[?#]\\S+"), "")
            .replace(Regex("\\s+"), " ")
            .trim()
        return if (stripped.isEmpty()) "unspecified" else stripped.take(80)
    }

    companion object {
        const val MAX_ROWS = 2000
    }
}
