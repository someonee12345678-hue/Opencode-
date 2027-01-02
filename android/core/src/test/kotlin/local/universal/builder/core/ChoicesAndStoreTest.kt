package local.universal.builder.core

import java.nio.charset.StandardCharsets
import java.nio.file.Files
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class ChoicesAndStoreTest {

    @get:Rule
    val tempFolder = TemporaryFolder()

    @Test
    fun newChoicesHasEveryQuestionOpenAndCannotGoOnlineUntilAllAnswered() {
        val fresh = Choices()
        val expectedQuestions = ChoiceQuestion.entries
        assertEquals(expectedQuestions, fresh.unanswered())
        assertFalse(fresh.canGoOnline)

        var step = fresh.copy(cookies = CookieChoice.SITE_ONLY)
        assertEquals(expectedQuestions.size - 1, step.unanswered().size)
        assertFalse(step.canGoOnline)

        step = step.copy(
            trackers = TrackerChoice.BLOCK_KNOWN,
            fingerprinting = FingerprintingChoice.PROTECT,
            globalPrivacyControl = GlobalPrivacyChoice.SEND,
            dangerousSiteWarnings = SafeBrowsingChoice.ON,
            dns = DnsChoice.ENCRYPTED_FALLBACK,
            dnsProvider = DnsProvider.QUAD9,
            search = SearchChoice.DUCKDUCKGO,
            onClose = OnCloseChoice.KEEP_TABS,
            camera = PermissionPolicy.ASK_EACH_TIME,
            microphone = PermissionPolicy.NEVER,
            location = PermissionPolicy.ASK_EACH_TIME
        )
        // Notifications is still unanswered
        assertEquals(listOf(ChoiceQuestion.NOTIFICATIONS), step.unanswered())
        assertFalse(step.canGoOnline)

        val complete = step.copy(notifications = PermissionPolicy.NEVER)
        assertTrue(complete.unanswered().isEmpty())
        assertTrue(complete.canGoOnline)
    }

    @Test
    fun strictPresetIsCompleteAndCanGoOnline() {
        val strict = Choices.strict()
        assertTrue(strict.unanswered().isEmpty())
        assertTrue(strict.canGoOnline)
        assertEquals(PermissionPolicy.NEVER, strict.camera)
        assertEquals(PermissionPolicy.NEVER, strict.microphone)
        assertEquals(PermissionPolicy.NEVER, strict.location)
        assertEquals(PermissionPolicy.NEVER, strict.notifications)
        assertEquals(OnCloseChoice.CLOSE_AND_WIPE, strict.onClose)
    }

    @Test
    fun saveLoadExportAndImportGiveTheSameAnswers() {
        val file = tempFolder.newFolder("cfg").toPath().resolve("choices.json")
        val store = ChoicesStore(file)

        val original = Choices(
            cookies = CookieChoice.ISOLATED_JARS,
            trackers = TrackerChoice.BLOCK_STRICT,
            fingerprinting = FingerprintingChoice.PROTECT,
            globalPrivacyControl = GlobalPrivacyChoice.SEND,
            dangerousSiteWarnings = SafeBrowsingChoice.OFF,
            dns = DnsChoice.ENCRYPTED_ONLY,
            dnsProvider = DnsProvider.CUSTOM,
            customDnsUrl = "https://dns.example.org/dns-query",
            search = SearchChoice.CUSTOM,
            customSearchUrl = "https://search.example.org/?q=%s",
            onClose = OnCloseChoice.CLOSE_TABS,
            camera = PermissionPolicy.ASK_EACH_TIME,
            microphone = PermissionPolicy.NEVER,
            location = PermissionPolicy.NEVER,
            notifications = PermissionPolicy.ASK_EACH_TIME
        )

        store.save(original)
        val loaded = store.load()
        assertTrue(loaded is LoadResult.Loaded)
        assertEquals(original, (loaded as LoadResult.Loaded).choices)

        val exported = store.exportJson(original)
        val imported = store.importJson(exported)
        assertTrue(imported is ImportResult.Success)
        assertEquals(original, (imported as ImportResult.Success).choices)
    }

    @Test
    fun damagedOrHalfWrittenFileIsQuarantinedAndAsksAgain() {
        val dir = tempFolder.newFolder("damaged").toPath()
        val file = dir.resolve("choices.json")
        Files.writeString(file, "{\"schema\":\"choices/1\",\"cookies\":\"site_on", StandardCharsets.UTF_8)

        val store = ChoicesStore(file, clock = { 123456789L })
        val result = store.load()

        assertTrue(result is LoadResult.Damaged)
        val damaged = result as LoadResult.Damaged
        assertTrue(Files.exists(damaged.backupPath))
        assertFalse(Files.exists(file))

        // Loading again now reports Missing, forcing setup with nothing allowed.
        val afterQuarantine = store.load()
        assertEquals(LoadResult.Missing, afterQuarantine)
        assertFalse(Choices().canGoOnline)
    }

    @Test
    fun importRefusesUnknownSchemaUnknownAnswerAndBadSearchTemplate() {
        val file = tempFolder.newFolder("import").toPath().resolve("choices.json")
        val store = ChoicesStore(file)
        val validJson = store.exportJson(Choices.strict())

        val badSchema = validJson.replace("\"choices/1\"", "\"choices/99\"")
        assertTrue(store.importJson(badSchema) is ImportResult.Rejected)

        val badAnswer = validJson.replace("\"block_strict\"", "\"allow_trackers_secretly\"")
        assertTrue(store.importJson(badAnswer) is ImportResult.Rejected)

        val unknownKey = validJson.replace(
            "\"schema\": \"choices/1\",",
            "\"schema\": \"choices/1\", \"extraField\": true,"
        )
        assertTrue(store.importJson(unknownKey) is ImportResult.Rejected)

        val missingPercentS = """
            {
              "schema": "choices/1",
              "cookies": "site_only",
              "trackers": "block_known",
              "fingerprinting": "protect",
              "globalPrivacyControl": "send",
              "dangerousSiteWarnings": "on",
              "dns": "system",
              "dnsProvider": null,
              "customDnsUrl": null,
              "search": "custom",
              "customSearchUrl": "https://search.example.org/?q=missing",
              "onClose": "keep_tabs",
              "camera": "never",
              "microphone": "never",
              "location": "never",
              "notifications": "never"
            }
        """.trimIndent()
        assertTrue(store.importJson(missingPercentS) is ImportResult.Rejected)
    }
}
