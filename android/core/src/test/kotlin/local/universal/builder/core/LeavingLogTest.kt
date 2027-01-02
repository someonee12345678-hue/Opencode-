package local.universal.builder.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Test

class LeavingLogTest {

    @Test
    fun stripsPathsQueriesAndSearchWords() {
        val log = LeavingLog(clock = { 1000L })

        val event = log.record(
            siteUrlOrHost = "https://news.example.com/articles/private-story?token=secret123#top",
            contactedUrlOrHost = "https://tracker.adnet.test/pixel.gif?q=my+secret+search&uid=42",
            kind = LeavingKind.SCRIPT,
            allowed = false,
            reason = "Blocked tracker from https://tracker.adnet.test/pixel.gif?q=secret",
            isPrivate = false
        )

        requireNotNull(event)
        assertEquals("news.example.com", event.siteHost)
        assertEquals("tracker.adnet.test", event.contactedHost)
        assertFalse(event.siteHost.contains("/"))
        assertFalse(event.siteHost.contains("?"))
        assertFalse(event.siteHost.contains("secret"))
        assertFalse(event.contactedHost.contains("/"))
        assertFalse(event.contactedHost.contains("?"))
        assertFalse(event.contactedHost.contains("secret"))
        assertFalse(event.reason.contains("?"))
        assertFalse(event.reason.contains("secret"))
    }

    @Test
    fun capsAtTwoThousandRowsWithOldestOutFirst() {
        var now = 1L
        val log = LeavingLog(maxRows = LeavingLog.MAX_ROWS, clock = { now++ })

        for (i in 1..2050) {
            log.record(
                siteUrlOrHost = "https://site$i.example.com/page",
                contactedUrlOrHost = "https://host$i.example.net/script.js",
                kind = LeavingKind.PAGE,
                allowed = true,
                reason = "Page load",
                isPrivate = false
            )
        }

        val rows = log.snapshot()
        assertEquals(2000, rows.size)
        assertEquals("site51.example.com", rows.first().siteHost)
        assertEquals("site2050.example.com", rows.last().siteHost)
    }

    @Test
    fun writesNothingForPrivateTabs() {
        val log = LeavingLog()
        val recorded = log.record(
            siteUrlOrHost = "https://private.example.com/secret",
            contactedUrlOrHost = "https://tracker.example.net/t.js",
            kind = LeavingKind.SCRIPT,
            allowed = false,
            reason = "Tracker blocked",
            isPrivate = true
        )

        assertNull(recorded)
        assertEquals(0, log.snapshot().size)
    }

    @Test
    fun aggregatesTotalsPerSite() {
        val log = LeavingLog()
        log.record("https://shop.example.com/a", "https://shop.example.com/a", LeavingKind.PAGE, true, "Page", false)
        log.record("https://shop.example.com/a", "https://ads.example.net/x", LeavingKind.SCRIPT, false, "Tracker", false)
        log.record("https://shop.example.com/a", "https://ads.example.net/y", LeavingKind.SCRIPT, false, "Tracker", false)

        val summary = log.summaryForSite("shop.example.com")
        assertEquals(1, summary.totalContacted)
        assertEquals(2, summary.totalBlocked)
        assertEquals(1, summary.uniqueContactedHosts)
        assertEquals(1, summary.uniqueBlockedHosts)
    }
}
