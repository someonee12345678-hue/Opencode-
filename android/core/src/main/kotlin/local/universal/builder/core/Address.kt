package local.universal.builder.core

import java.net.IDN
import java.net.URI
import java.net.URLEncoder
import java.nio.charset.StandardCharsets

sealed class AddressDecision {
    data class OpenUrl(val url: String) : AddressDecision()
    data class Search(val query: String, val searchUrl: String?) : AddressDecision()
}

object Address {
    private val BLOCKED_SCHEMES = setOf(
        "javascript",
        "file",
        "content",
        "data",
        "blob",
        "vbscript",
        "about",
        "view-source"
    )

    private val SCHEME_REGEX = Regex("^([a-zA-Z][a-zA-Z0-9+.-]*):(.*)$", RegexOption.DOT_MATCHES_ALL)
    private val IPV4_REGEX = Regex("^(\\d{1,3})\\.(\\d{1,3})\\.(\\d{1,3})\\.(\\d{1,3})$")
    private val IPV6_BRACKET_REGEX = Regex("^\\[([0-9a-fA-F:]+)](:\\d{1,5})?(/.*)?$")
    private val HOST_PORT_PATH_REGEX = Regex("^([^/?#:\\s]+)(:(\\d{1,5}))?([/?#].*)?$")

    fun decide(rawInput: String, searchTemplate: String? = null): AddressDecision {
        val trimmed = rawInput.trim()
        if (trimmed.isEmpty()) {
            return AddressDecision.Search("", null)
        }

        // Any control characters or internal whitespace -> search, unless explicit http/https with trimmed edges.
        if (trimmed.any { it.isISOControl() }) {
            return searchDecision(trimmed, searchTemplate)
        }

        // Check for an explicit scheme first (e.g. javascript:, file:, content:, data:, http:, https:)
        val schemeMatch = SCHEME_REGEX.matchEntire(trimmed)
        if (schemeMatch != null) {
            val scheme = schemeMatch.groupValues[1].lowercase()
            val rest = schemeMatch.groupValues[2]

            if (scheme in BLOCKED_SCHEMES) {
                return searchDecision(trimmed, searchTemplate)
            }

            if (scheme == "http" || scheme == "https") {
                if (trimmed.any { it.isWhitespace() }) {
                    return searchDecision(trimmed, searchTemplate)
                }
                val normalized = normalizeExplicitHttpUrl(scheme, rest)
                return if (normalized != null) {
                    AddressDecision.OpenUrl(normalized)
                } else {
                    searchDecision(trimmed, searchTemplate)
                }
            }

            // Distinguish host:port (like localhost:8080 or example.com:8443/path) from unknown schemes (like mailto: or foo:bar).
            if (isHostPortCandidate(trimmed)) {
                val url = normalizeHostInput(trimmed)
                if (url != null) {
                    return AddressDecision.OpenUrl(url)
                }
            }

            return searchDecision(trimmed, searchTemplate)
        }

        // Spaces mean search query.
        if (trimmed.any { it.isWhitespace() }) {
            return searchDecision(trimmed, searchTemplate)
        }

        val normalized = normalizeHostInput(trimmed)
        return if (normalized != null) {
            AddressDecision.OpenUrl(normalized)
        } else {
            searchDecision(trimmed, searchTemplate)
        }
    }

    fun buildSearchUrl(query: String, template: String): String {
        val encoded = URLEncoder.encode(query, StandardCharsets.UTF_8.name())
        return template.replace("%s", encoded)
    }

    fun extractHostOnly(rawUrlOrHost: String): String? {
        val trimmed = rawUrlOrHost.trim()
        if (trimmed.isEmpty() || trimmed.any { it.isISOControl() }) return null

        val candidate = when {
            trimmed.startsWith("http://", ignoreCase = true) ||
                trimmed.startsWith("https://", ignoreCase = true) -> trimmed
            trimmed.contains("://") -> {
                val scheme = trimmed.substringBefore("://").lowercase()
                if (scheme in BLOCKED_SCHEMES) return null
                trimmed
            }
            else -> "https://$trimmed"
        }

        return try {
            val uri = URI(candidate)
            val rawHost = uri.host ?: parseHostFallback(candidate) ?: return null
            val cleaned = rawHost.trim().trimEnd('.').lowercase()
            if (cleaned.isEmpty()) null else cleaned
        } catch (_: Exception) {
            parseHostFallback(candidate)?.trim()?.trimEnd('.')?.lowercase()?.takeIf { it.isNotEmpty() }
        }
    }

    private fun parseHostFallback(url: String): String? {
        val afterScheme = url.substringAfter("://", url)
        val authority = afterScheme.substringBefore('/').substringBefore('?').substringBefore('#')
        val withoutUserInfo = authority.substringAfterLast('@')
        if (withoutUserInfo.isEmpty()) return null
        if (withoutUserInfo.startsWith("[")) {
            val end = withoutUserInfo.indexOf(']')
            return if (end > 1) withoutUserInfo.substring(0, end + 1) else null
        }
        return withoutUserInfo.substringBefore(':')
    }

    private fun searchDecision(query: String, searchTemplate: String?): AddressDecision.Search {
        val url = searchTemplate?.takeIf { Choices.isValidSearchTemplate(it) }?.let {
            buildSearchUrl(query, it)
        }
        return AddressDecision.Search(query = query, searchUrl = url)
    }

    private fun normalizeExplicitHttpUrl(scheme: String, rest: String): String? {
        if (!rest.startsWith("//")) return null
        val afterSlashes = rest.substring(2)
        if (afterSlashes.isEmpty()) return null

        val ipv6Match = IPV6_BRACKET_REGEX.matchEntire(afterSlashes)
        if (ipv6Match != null) {
            val hostBracket = "[${ipv6Match.groupValues[1]}]"
            val portPart = ipv6Match.groupValues[2]
            if (portPart.isNotEmpty() && !isValidPort(portPart.substring(1))) return null
            val tail = ipv6Match.groupValues[3]
            return "$scheme://$hostBracket$portPart$tail"
        }

        val match = HOST_PORT_PATH_REGEX.matchEntire(afterSlashes) ?: return null
        val rawHost = match.groupValues[1]
        val portStr = match.groupValues[3]
        val tail = match.groupValues[4]

        if (portStr.isNotEmpty() && !isValidPort(portStr)) return null
        val asciiHost = toValidAsciiHost(rawHost, allowSingleLabel = isLocalHostName(rawHost)) ?: return null
        val portPart = if (portStr.isNotEmpty()) ":$portStr" else ""
        return "$scheme://$asciiHost$portPart$tail"
    }

    private fun isHostPortCandidate(input: String): Boolean {
        if (input.startsWith("[")) return IPV6_BRACKET_REGEX.matches(input)
        val match = HOST_PORT_PATH_REGEX.matchEntire(input) ?: return false
        val portStr = match.groupValues[3]
        return portStr.isNotEmpty() && isValidPort(portStr)
    }

    private fun normalizeHostInput(input: String): String? {
        val ipv6Match = IPV6_BRACKET_REGEX.matchEntire(input)
        if (ipv6Match != null) {
            val hostBracket = "[${ipv6Match.groupValues[1]}]"
            val portPart = ipv6Match.groupValues[2]
            if (portPart.isNotEmpty() && !isValidPort(portPart.substring(1))) return null
            val tail = ipv6Match.groupValues[3]
            return "http://$hostBracket$portPart$tail"
        }

        val match = HOST_PORT_PATH_REGEX.matchEntire(input) ?: return null
        val rawHost = match.groupValues[1]
        val portStr = match.groupValues[3]
        val tail = match.groupValues[4]

        if (portStr.isNotEmpty() && !isValidPort(portStr)) return null

        val isIp = isValidIpv4(rawHost)
        val isLocal = isLocalHostName(rawHost)

        if (isIp) {
            val portPart = if (portStr.isNotEmpty()) ":$portStr" else ""
            val scheme = if (isPrivateOrLoopbackIpv4(rawHost)) "http" else "https"
            return "$scheme://$rawHost$portPart$tail"
        }

        if (isLocal) {
            val portPart = if (portStr.isNotEmpty()) ":$portStr" else ""
            return "http://${rawHost.lowercase()}$portPart$tail"
        }

        // Must contain a dot to be treated as a domain rather than a single search word.
        if (!rawHost.contains('.')) return null

        val asciiHost = toValidAsciiHost(rawHost, allowSingleLabel = false) ?: return null
        val portPart = if (portStr.isNotEmpty()) ":$portStr" else ""
        return "https://$asciiHost$portPart$tail"
    }

    private fun toValidAsciiHost(rawHost: String, allowSingleLabel: Boolean): String? {
        if (rawHost.isEmpty() || rawHost.startsWith('.') || rawHost.endsWith('.')) return null
        if (rawHost.contains("..")) return null

        if (isValidIpv4(rawHost)) return rawHost

        val ascii = try {
            IDN.toASCII(rawHost, IDN.ALLOW_UNASSIGNED).lowercase()
        } catch (_: Exception) {
            return null
        }

        val labels = ascii.split('.')
        if (!allowSingleLabel && labels.size < 2) return null

        for (label in labels) {
            if (label.isEmpty() || label.length > 63) return null
            if (label.startsWith('-') || label.endsWith('-')) return null
            if (!label.all { it in 'a'..'z' || it in '0'..'9' || it == '-' }) return null
        }

        val tld = labels.last()
        if (!allowSingleLabel) {
            // TLD must be at least 2 characters and not purely numeric (rejects decimals like "3.14" or "v1.2").
            if (tld.length < 2) return null
            if (tld.all { it.isDigit() }) return null
        }

        return ascii
    }

    /** True for this phone and for private networks, by whole address and never by how a name begins. */
    fun isLocalAddress(urlOrHost: String): Boolean {
        val host = extractHostOnly(urlOrHost) ?: return false
        return isLocalHostName(host) || host == "[::1]" || (isValidIpv4(host) && isPrivateOrLoopbackIpv4(host))
    }

    private fun isLocalHostName(host: String): Boolean {
        val lower = host.lowercase()
        return lower == "localhost" || lower.endsWith(".localhost")
    }

    private fun isValidIpv4(host: String): Boolean {
        val m = IPV4_REGEX.matchEntire(host) ?: return false
        for (i in 1..4) {
            val octet = m.groupValues[i].toIntOrNull() ?: return false
            if (octet !in 0..255) return false
        }
        return true
    }

    private fun isPrivateOrLoopbackIpv4(host: String): Boolean {
        val parts = host.split('.').mapNotNull { it.toIntOrNull() }
        if (parts.size != 4) return false
        return parts[0] == 127 ||
            parts[0] == 10 ||
            (parts[0] == 192 && parts[1] == 168) ||
            (parts[0] == 172 && parts[1] in 16..31) ||
            (parts[0] == 169 && parts[1] == 254) ||
            (parts[0] == 100 && parts[1] in 64..127)
    }

    private fun isValidPort(portStr: String): Boolean {
        val port = portStr.toIntOrNull() ?: return false
        return port in 1..65535
    }
}
