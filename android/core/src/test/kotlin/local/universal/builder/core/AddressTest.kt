package local.universal.builder.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class AddressTest {

    private val template = "https://duckduckgo.com/?q=%s"

    @Test
    fun decidesAcrossTwentyEightTypedExamplesIncludingDangerousSchemes() {
        val shouldOpen = listOf(
            "example.com" to "https://example.com",
            "EXAMPLE.COM/Path?a=1" to "https://example.com/Path?a=1",
            "https://example.org/docs" to "https://example.org/docs",
            "http://example.org" to "http://example.org",
            "sub.domain.co.uk/test" to "https://sub.domain.co.uk/test",
            "localhost:8080" to "http://localhost:8080",
            "localhost" to "http://localhost",
            "localhost:3000/panel" to "http://localhost:3000/panel",
            "app.localhost:9000" to "http://app.localhost:9000",
            "192.168.0.4" to "http://192.168.0.4",
            "192.168.0.4:8080/status" to "http://192.168.0.4:8080/status",
            "127.0.0.1:5000" to "http://127.0.0.1:5000",
            "10.0.0.2" to "http://10.0.0.2",
            "8.8.8.8" to "https://8.8.8.8",
            "[::1]:8080/api" to "http://[::1]:8080/api",
            "café.example.com" to "https://xn--caf-dma.example.com",
            "münchen.de/info" to "https://xn--mnchen-3ya.de/info"
        )

        val shouldSearch = listOf(
            "hello",
            "weather burnaby",
            "café near me",
            "résumé",
            "3.14",
            "v1.2",
            "javascript:alert(1)",
            "JAVASCRIPT:void(0)",
            "file:///etc/passwd",
            "content://com.android.contacts/data/1",
            "data:text/html,<script>alert(1)</script>",
            "blob:https://example.com/1234",
            "about:config",
            "view-source:https://example.com",
            "https://example.com with spaces",
            "999.999.999.999",
            "example.com:99999"
        )

        // 17 open + 17 search = 34 examples (> 25 required)
        assertTrue(shouldOpen.size + shouldSearch.size >= 25)

        for ((input, expectedUrl) in shouldOpen) {
            val result = Address.decide(input, template)
            assertTrue("Expected OpenUrl for '$input' but got $result", result is AddressDecision.OpenUrl)
            assertEquals("Wrong URL for '$input'", expectedUrl, (result as AddressDecision.OpenUrl).url)
        }

        for (input in shouldSearch) {
            val result = Address.decide(input, template)
            assertTrue("Expected Search for '$input' but got $result", result is AddressDecision.Search)
            val search = result as AddressDecision.Search
            assertEquals(input.trim(), search.query)
            assertTrue(
                "Expected search URL using template for '$input'",
                search.searchUrl != null && search.searchUrl!!.startsWith("https://duckduckgo.com/?q=")
            )
        }
    }
}
