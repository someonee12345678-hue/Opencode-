package local.universal.builder.core

import java.nio.file.Files
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SessionStoreTest {
    private val file = Files.createTempDirectory("session").resolve("session.json")

    @Test
    fun keepsTabsAndJarsButNeverPrivateOnes() {
        val work = Jar.custom("Work")
        SessionStore(file).save(
            SavedSession(
                tabs = listOf(
                    SavedTab("https://a.example/x", work.id),
                    SavedTab("https://secret.example/", Jar.PRIVATE.id),
                    SavedTab("about:blank", Jar.EVERYDAY.id)
                ),
                customJars = listOf(work)
            )
        )
        val loaded = SessionStore(file).load()
        assertEquals(listOf(SavedTab("https://a.example/x", work.id)), loaded.tabs)
        assertEquals(listOf(work), loaded.customJars)
        assertFalse(Files.readString(file).contains("secret"))
    }

    @Test
    fun damagedOrMissingFileGivesAnEmptySession() {
        assertEquals(SavedSession(), SessionStore(file).load())
        Files.writeString(file, "{broken")
        assertEquals(SavedSession(), SessionStore(file).load())
    }

    @Test
    fun closingWipesOnlyWhatWasChosen() {
        val keep = Choices.strict().copy(onClose = OnCloseChoice.KEEP_TABS)
        assertTrue(keep.wipeWhenClosing().isEmpty())
        assertEquals(setOf(Wipe.COOKIES), keep.copy(cookies = CookieChoice.CLEAR_ON_CLOSE).wipeWhenClosing())
        assertEquals(setOf(Wipe.COOKIES, Wipe.HISTORY, Wipe.CACHE), Choices.strict().wipeWhenClosing())
    }

    @Test
    fun localMeansTheWholeAddressNotTheStartOfAName() {
        for (local in listOf("http://localhost:8080/", "http://192.168.1.4/", "http://172.20.0.1", "http://100.100.1.1", "http://[::1]/"))
            assertTrue(local, Address.isLocalAddress(local))
        for (far in listOf("http://10.evil.example/", "http://192.168.evil.example/", "https://example.com", "http://172.50.0.1"))
            assertFalse(far, Address.isLocalAddress(far))
    }
}
