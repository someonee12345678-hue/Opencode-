package local.universal.builder.core

import kotlinx.serialization.Serializable

@Serializable
data class Jar(
    val id: String,
    val name: String,
    val isPrivate: Boolean = false
) {
    val contextId: String?
        get() = if (isPrivate) null else id

    companion object {
        val EVERYDAY = Jar(
            id = "jar_everyday",
            name = "Everyday",
            isPrivate = false
        )

        val PRIVATE = Jar(
            id = "jar_private",
            name = "Private",
            isPrivate = true
        )

        fun custom(rawName: String): Jar {
            val cleanName = rawName.trim().replace(Regex("\\s+"), " ").take(40)
            require(cleanName.isNotEmpty()) { "Jar name cannot be empty." }
            require(!cleanName.equals(EVERYDAY.name, ignoreCase = true)) { "Everyday is already a built-in jar." }
            require(!cleanName.equals(PRIVATE.name, ignoreCase = true)) { "Private is already a built-in jar." }

            val slug = cleanName
                .lowercase()
                .replace(Regex("[^a-z0-9]+"), "_")
                .trim('_')
                .ifEmpty { "jar" }
            val hash = cleanName.lowercase().hashCode().toUInt().toString(16)
            return Jar(
                id = "jar_custom_${slug}_$hash",
                name = cleanName,
                isPrivate = false
            )
        }
    }
}

class JarCatalog(initialCustomJars: List<Jar> = emptyList()) {
    private val customJars = linkedMapOf<String, Jar>()

    init {
        initialCustomJars
            .filter { !it.isPrivate && it.id != Jar.EVERYDAY.id }
            .forEach { customJars[it.id] = it }
    }

    fun all(): List<Jar> = listOf(Jar.EVERYDAY, Jar.PRIVATE) + customJars.values.toList()

    fun addCustom(name: String): Jar {
        val jar = Jar.custom(name)
        customJars[jar.id] = jar
        return jar
    }

    fun findById(id: String): Jar? {
        return when (id) {
            Jar.EVERYDAY.id -> Jar.EVERYDAY
            Jar.PRIVATE.id -> Jar.PRIVATE
            else -> customJars[id]
        }
    }

    fun removeCustom(id: String): Boolean {
        if (id == Jar.EVERYDAY.id || id == Jar.PRIVATE.id) return false
        return customJars.remove(id) != null
    }
}
