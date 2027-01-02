package local.universal.builder.core

import java.nio.charset.StandardCharsets
import java.nio.file.Files
import java.nio.file.Path
import java.nio.file.StandardCopyOption
import kotlinx.serialization.Serializable
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json

@Serializable
data class SavedTab(val url: String, val jarId: String)

@Serializable
data class SavedSession(
    val schema: String = SCHEMA,
    val tabs: List<SavedTab> = emptyList(),
    val active: Int = 0,
    val customJars: List<Jar> = emptyList()
) {
    companion object {
        const val SCHEMA = "session/1"
    }
}

/** Remembers jars, and open tabs when the person chose to keep them. Private tabs are never written. */
class SessionStore(private val filePath: Path) {
    private val json = Json { encodeDefaults = true }

    fun load(): SavedSession = try {
        json.decodeFromString<SavedSession>(Files.readString(filePath, StandardCharsets.UTF_8))
            .takeIf { it.schema == SavedSession.SCHEMA } ?: SavedSession()
    } catch (_: Exception) {
        SavedSession()
    }

    fun save(session: SavedSession) {
        val clean = session.copy(
            tabs = session.tabs.filter { it.jarId != Jar.PRIVATE.id && it.url.startsWith("http") },
            customJars = session.customJars.filterNot { it.isPrivate }
        )
        filePath.parent?.let { Files.createDirectories(it) }
        val temp = filePath.resolveSibling("${filePath.fileName}.tmp")
        Files.writeString(temp, json.encodeToString(clean), StandardCharsets.UTF_8)
        Files.move(temp, filePath, StandardCopyOption.REPLACE_EXISTING)
    }
}

/** What has to go when the app closes. Run again at the next start, in case the phone stopped the app first. */
fun Choices.wipeWhenClosing(): Set<Wipe> = buildSet {
    if (cookies == CookieChoice.CLEAR_ON_CLOSE || onClose == OnCloseChoice.CLOSE_AND_WIPE) add(Wipe.COOKIES)
    if (onClose == OnCloseChoice.CLOSE_AND_WIPE) {
        add(Wipe.HISTORY)
        add(Wipe.CACHE)
    }
}
