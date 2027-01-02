package local.universal.builder.core

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

const val CHOICES_SCHEMA = "choices/1"

@Serializable
enum class CookieChoice {
    @SerialName("site_only")
    SITE_ONLY,

    @SerialName("isolated_jars")
    ISOLATED_JARS,

    @SerialName("clear_on_close")
    CLEAR_ON_CLOSE,

    @SerialName("block_all")
    BLOCK_ALL
}

@Serializable
enum class TrackerChoice {
    @SerialName("block_known")
    BLOCK_KNOWN,

    @SerialName("block_strict")
    BLOCK_STRICT,

    @SerialName("dont_block")
    DONT_BLOCK
}

@Serializable
enum class FingerprintingChoice {
    @SerialName("protect")
    PROTECT,

    @SerialName("dont_protect")
    DONT_PROTECT
}

@Serializable
enum class GlobalPrivacyChoice {
    @SerialName("send")
    SEND,

    @SerialName("dont_send")
    DONT_SEND
}

@Serializable
enum class SafeBrowsingChoice {
    @SerialName("on")
    ON,

    @SerialName("off")
    OFF
}

@Serializable
enum class DnsChoice {
    @SerialName("system")
    SYSTEM,

    @SerialName("encrypted_fallback")
    ENCRYPTED_FALLBACK,

    @SerialName("encrypted_only")
    ENCRYPTED_ONLY
}

@Serializable
enum class DnsProvider(val label: String, val dohUrl: String?) {
    @SerialName("quad9")
    QUAD9("Quad9", "https://dns.quad9.net/dns-query"),

    @SerialName("mullvad")
    MULLVAD("Mullvad", "https://dns.mullvad.net/dns-query"),

    @SerialName("cloudflare")
    CLOUDFLARE("Cloudflare", "https://mozilla.cloudflare-dns.com/dns-query"),

    @SerialName("custom")
    CUSTOM("Custom address", null)
}

@Serializable
enum class SearchChoice(val label: String, val template: String?) {
    @SerialName("duckduckgo")
    DUCKDUCKGO("DuckDuckGo", "https://duckduckgo.com/?q=%s"),

    @SerialName("startpage")
    STARTPAGE("Startpage", "https://www.startpage.com/sp/search?query=%s"),

    @SerialName("brave")
    BRAVE("Brave Search", "https://search.brave.com/search?q=%s"),

    @SerialName("google")
    GOOGLE("Google", "https://www.google.com/search?q=%s"),

    @SerialName("custom")
    CUSTOM("Your own address", null)
}

@Serializable
enum class OnCloseChoice {
    @SerialName("keep_tabs")
    KEEP_TABS,

    @SerialName("close_tabs")
    CLOSE_TABS,

    @SerialName("close_and_wipe")
    CLOSE_AND_WIPE
}

@Serializable
enum class PermissionPolicy {
    @SerialName("ask_each_time")
    ASK_EACH_TIME,

    @SerialName("never")
    NEVER
}

enum class ChoiceQuestion(
    val title: String,
    val helpText: String
) {
    COOKIES(
        title = "Cookies",
        helpText = "Decides whether sites can remember your sign-in and whether trackers can follow you across sites."
    ),
    TRACKERS(
        title = "Trackers",
        helpText = "Blocks third-party scripts that watch what you read and buy."
    ),
    FINGERPRINTING(
        title = "Fingerprinting",
        helpText = "Makes it harder for sites to recognize your phone from its screen size, fonts, and settings."
    ),
    GLOBAL_PRIVACY_CONTROL(
        title = "\"Don't sell or share my data\" signal",
        helpText = "Sends a standard legal request telling sites not to sell or share your data."
    ),
    DANGEROUS_SITES(
        title = "Dangerous site warnings",
        helpText = "Warns before opening known scams or malware. The lists for this come from Google's Safe Browsing."
    ),
    DNS(
        title = "Address lookups (DNS)",
        helpText = "Controls who can see which site names your phone looks up."
    ),
    SEARCH(
        title = "Search",
        helpText = "Sets where searches go when you type words instead of a web address."
    ),
    ON_CLOSE(
        title = "When you close the app",
        helpText = "Chooses whether your open tabs, history, and cookies stay or get cleared when you leave."
    ),
    CAMERA(
        title = "Camera",
        helpText = "A site can never be always allowed. At most, it can ask for this visit only."
    ),
    MICROPHONE(
        title = "Microphone",
        helpText = "A site can never be always allowed. At most, it can ask for this visit only."
    ),
    LOCATION(
        title = "Location",
        helpText = "A site can never be always allowed. At most, it can ask for this visit only."
    ),
    NOTIFICATIONS(
        title = "Notifications",
        helpText = "Controls whether websites may ask to send alerts to your phone."
    )
}

@Serializable
data class Choices(
    val schema: String = CHOICES_SCHEMA,
    val cookies: CookieChoice? = null,
    val trackers: TrackerChoice? = null,
    val fingerprinting: FingerprintingChoice? = null,
    val globalPrivacyControl: GlobalPrivacyChoice? = null,
    val dangerousSiteWarnings: SafeBrowsingChoice? = null,
    val dns: DnsChoice? = null,
    val dnsProvider: DnsProvider? = null,
    val customDnsUrl: String? = null,
    val search: SearchChoice? = null,
    val customSearchUrl: String? = null,
    val onClose: OnCloseChoice? = null,
    val camera: PermissionPolicy? = null,
    val microphone: PermissionPolicy? = null,
    val location: PermissionPolicy? = null,
    val notifications: PermissionPolicy? = null
) {
    fun unanswered(): List<ChoiceQuestion> {
        val open = mutableListOf<ChoiceQuestion>()
        if (cookies == null) open += ChoiceQuestion.COOKIES
        if (trackers == null) open += ChoiceQuestion.TRACKERS
        if (fingerprinting == null) open += ChoiceQuestion.FINGERPRINTING
        if (globalPrivacyControl == null) open += ChoiceQuestion.GLOBAL_PRIVACY_CONTROL
        if (dangerousSiteWarnings == null) open += ChoiceQuestion.DANGEROUS_SITES
        if (!isDnsComplete()) open += ChoiceQuestion.DNS
        if (!isSearchComplete()) open += ChoiceQuestion.SEARCH
        if (onClose == null) open += ChoiceQuestion.ON_CLOSE
        if (camera == null) open += ChoiceQuestion.CAMERA
        if (microphone == null) open += ChoiceQuestion.MICROPHONE
        if (location == null) open += ChoiceQuestion.LOCATION
        if (notifications == null) open += ChoiceQuestion.NOTIFICATIONS
        return open
    }

    val canGoOnline: Boolean
        get() = schema == CHOICES_SCHEMA && unanswered().isEmpty() && validate().isEmpty()

    fun resolvedSearchTemplate(): String? {
        return when (search) {
            null -> null
            SearchChoice.CUSTOM -> customSearchUrl?.trim()?.takeIf { isValidSearchTemplate(it) }
            else -> search.template
        }
    }

    fun resolvedDnsUrl(): String? {
        if (dns == null || dns == DnsChoice.SYSTEM) return null
        return when (dnsProvider) {
            null -> null
            DnsProvider.CUSTOM -> customDnsUrl?.trim()?.takeIf { isValidDohUrl(it) }
            else -> dnsProvider.dohUrl
        }
    }

    fun validate(): List<String> {
        val errors = mutableListOf<String>()
        if (schema != CHOICES_SCHEMA) {
            errors += "Unknown choices schema: $schema"
        }
        if (search == SearchChoice.CUSTOM) {
            val template = customSearchUrl?.trim().orEmpty()
            if (template.isNotEmpty() && !isValidSearchTemplate(template)) {
                errors += "Custom search address must start with https:// or http:// and contain %s."
            }
        } else if (customSearchUrl != null && customSearchUrl.isNotBlank() && !isValidSearchTemplate(customSearchUrl.trim())) {
            errors += "Custom search address must start with https:// or http:// and contain %s."
        }
        if (dns == DnsChoice.ENCRYPTED_FALLBACK || dns == DnsChoice.ENCRYPTED_ONLY) {
            if (dnsProvider == DnsProvider.CUSTOM) {
                val doh = customDnsUrl?.trim().orEmpty()
                if (doh.isNotEmpty() && !isValidDohUrl(doh)) {
                    errors += "Custom encrypted DNS address must be a valid https:// address."
                }
            }
        }
        return errors
    }

    private fun isDnsComplete(): Boolean {
        return when (dns) {
            null -> false
            DnsChoice.SYSTEM -> true
            DnsChoice.ENCRYPTED_FALLBACK,
            DnsChoice.ENCRYPTED_ONLY -> when (dnsProvider) {
                null -> false
                DnsProvider.CUSTOM -> isValidDohUrl(customDnsUrl?.trim().orEmpty())
                else -> true
            }
        }
    }

    private fun isSearchComplete(): Boolean {
        return when (search) {
            null -> false
            SearchChoice.CUSTOM -> isValidSearchTemplate(customSearchUrl?.trim().orEmpty())
            else -> true
        }
    }

    companion object {
        fun strict(): Choices = Choices(
            schema = CHOICES_SCHEMA,
            cookies = CookieChoice.ISOLATED_JARS,
            trackers = TrackerChoice.BLOCK_STRICT,
            fingerprinting = FingerprintingChoice.PROTECT,
            globalPrivacyControl = GlobalPrivacyChoice.SEND,
            dangerousSiteWarnings = SafeBrowsingChoice.OFF,
            dns = DnsChoice.ENCRYPTED_ONLY,
            dnsProvider = DnsProvider.QUAD9,
            customDnsUrl = null,
            search = SearchChoice.DUCKDUCKGO,
            customSearchUrl = null,
            onClose = OnCloseChoice.CLOSE_AND_WIPE,
            camera = PermissionPolicy.NEVER,
            microphone = PermissionPolicy.NEVER,
            location = PermissionPolicy.NEVER,
            notifications = PermissionPolicy.NEVER
        )

        fun isValidSearchTemplate(value: String): Boolean {
            if (value.isBlank()) return false
            if (!value.contains("%s")) return false
            val lower = value.lowercase()
            if (!lower.startsWith("https://") && !lower.startsWith("http://")) return false
            if (value.any { it.isWhitespace() || it.isISOControl() }) return false
            val host = Address.extractHostOnly(value.replace("%s", "test"))
            return !host.isNullOrBlank()
        }

        fun isValidDohUrl(value: String): Boolean {
            if (value.isBlank()) return false
            val lower = value.lowercase()
            if (!lower.startsWith("https://")) return false
            if (value.any { it.isWhitespace() || it.isISOControl() }) return false
            val host = Address.extractHostOnly(value)
            return !host.isNullOrBlank()
        }
    }
}
