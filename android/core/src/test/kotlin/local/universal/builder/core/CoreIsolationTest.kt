package local.universal.builder.core

import java.nio.charset.StandardCharsets
import java.nio.file.Files
import java.nio.file.Path
import java.nio.file.Paths
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test

class CoreIsolationTest {

    @Test
    fun noCoreMainFileImportsAndroidOrMentionsGeckoView() {
        val candidates = listOf(
            Paths.get("src", "main"),
            Paths.get("core", "src", "main")
        )
        val mainDir: Path = candidates.firstOrNull { Files.isDirectory(it) }
            ?: error("Could not find core/src/main from working directory ${Paths.get("").toAbsolutePath()}")

        val forbiddenImport = "import " + "android"
        val forbiddenEngine = "gecko" + "view"

        val ktFiles = Files.walk(mainDir).use { stream ->
            stream
                .filter { Files.isRegularFile(it) && it.toString().endsWith(".kt") }
                .toList()
        }
        assertTrue("Expected Kotlin source files in $mainDir", ktFiles.isNotEmpty())

        for (file in ktFiles) {
            val text = Files.readString(file, StandardCharsets.UTF_8)
            val lower = text.lowercase()
            if (lower.contains(forbiddenImport)) {
                fail("Core file $file contains forbidden Android import.")
            }
            if (lower.contains(forbiddenEngine)) {
                fail("Core file $file contains forbidden engine reference.")
            }
        }
    }
}
