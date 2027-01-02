package local.universal.builder.ui

import local.universal.builder.core.ChoiceQuestion
import local.universal.builder.core.Choices
import local.universal.builder.core.CookieChoice
import local.universal.builder.core.DnsChoice
import local.universal.builder.core.DnsProvider
import local.universal.builder.core.FingerprintingChoice
import local.universal.builder.core.GlobalPrivacyChoice
import local.universal.builder.core.OnCloseChoice
import local.universal.builder.core.PermissionPolicy
import local.universal.builder.core.SafeBrowsingChoice
import local.universal.builder.core.SearchChoice
import local.universal.builder.core.TrackerChoice

object ChoiceLabels {
    fun cookieLabel(choice: CookieChoice): String = when (choice) {
        CookieChoice.SITE_ONLY -> "Keep for the site I'm on only"
        CookieChoice.ISOLATED_JARS -> "Keep and give each site its own jar"
        CookieChoice.CLEAR_ON_CLOSE -> "Throw away when I close the app"
        CookieChoice.BLOCK_ALL -> "Block all cookies"
    }

    fun trackerLabel(choice: TrackerChoice): String = when (choice) {
        TrackerChoice.BLOCK_KNOWN -> "Block the known ones"
        TrackerChoice.BLOCK_STRICT -> "Block more, and some sites may break"
        TrackerChoice.DONT_BLOCK -> "Don't block trackers"
    }

    fun fingerprintingLabel(choice: FingerprintingChoice): String = when (choice) {
        FingerprintingChoice.PROTECT -> "Protect against fingerprinting"
        FingerprintingChoice.DONT_PROTECT -> "Don't protect"
    }

    fun gpcLabel(choice: GlobalPrivacyChoice): String = when (choice) {
        GlobalPrivacyChoice.SEND -> "Send the \"Don't sell or share\" signal"
        GlobalPrivacyChoice.DONT_SEND -> "Don't send it"
    }

    fun safeBrowsingLabel(choice: SafeBrowsingChoice): String = when (choice) {
        SafeBrowsingChoice.ON -> "On (uses Google Safe Browsing lists)"
        SafeBrowsingChoice.OFF -> "Off"
    }

    fun dnsLabel(choice: DnsChoice): String = when (choice) {
        DnsChoice.SYSTEM -> "Use the phone's own DNS"
        DnsChoice.ENCRYPTED_FALLBACK -> "Encrypted, with the provider I pick"
        DnsChoice.ENCRYPTED_ONLY -> "Encrypted only, never fall back"
    }

    fun searchLabel(choice: SearchChoice): String = choice.label

    fun onCloseLabel(choice: OnCloseChoice): String = when (choice) {
        OnCloseChoice.KEEP_TABS -> "Keep tabs"
        OnCloseChoice.CLOSE_TABS -> "Close tabs"
        OnCloseChoice.CLOSE_AND_WIPE -> "Close tabs and wipe history and cookies"
    }

    fun permissionLabel(policy: PermissionPolicy): String = when (policy) {
        PermissionPolicy.ASK_EACH_TIME -> "Ask each time (this visit only)"
        PermissionPolicy.NEVER -> "Never allow"
    }

    fun summaryFor(choices: Choices, question: ChoiceQuestion): String = when (question) {
        ChoiceQuestion.COOKIES -> choices.cookies?.let(::cookieLabel) ?: "Not answered"
        ChoiceQuestion.TRACKERS -> choices.trackers?.let(::trackerLabel) ?: "Not answered"
        ChoiceQuestion.FINGERPRINTING -> choices.fingerprinting?.let(::fingerprintingLabel) ?: "Not answered"
        ChoiceQuestion.GLOBAL_PRIVACY_CONTROL -> choices.globalPrivacyControl?.let(::gpcLabel) ?: "Not answered"
        ChoiceQuestion.DANGEROUS_SITES -> choices.dangerousSiteWarnings?.let(::safeBrowsingLabel) ?: "Not answered"
        ChoiceQuestion.DNS -> {
            val base = choices.dns?.let(::dnsLabel) ?: "Not answered"
            if (choices.dns == DnsChoice.ENCRYPTED_FALLBACK || choices.dns == DnsChoice.ENCRYPTED_ONLY) {
                val providerText = when (val provider = choices.dnsProvider) {
                    null -> "no provider picked"
                    DnsProvider.CUSTOM -> choices.customDnsUrl?.trim().orEmpty().ifEmpty { "custom" }
                    else -> provider.label
                }
                "$base ($providerText)"
            } else {
                base
            }
        }
        ChoiceQuestion.SEARCH -> {
            when (val search = choices.search) {
                null -> "Not answered"
                SearchChoice.CUSTOM -> choices.customSearchUrl?.trim().orEmpty().ifEmpty { "Custom" }
                else -> search.label
            }
        }
        ChoiceQuestion.ON_CLOSE -> choices.onClose?.let(::onCloseLabel) ?: "Not answered"
        ChoiceQuestion.CAMERA -> choices.camera?.let(::permissionLabel) ?: "Not answered"
        ChoiceQuestion.MICROPHONE -> choices.microphone?.let(::permissionLabel) ?: "Not answered"
        ChoiceQuestion.LOCATION -> choices.location?.let(::permissionLabel) ?: "Not answered"
        ChoiceQuestion.NOTIFICATIONS -> choices.notifications?.let(::permissionLabel) ?: "Not answered"
    }
}
