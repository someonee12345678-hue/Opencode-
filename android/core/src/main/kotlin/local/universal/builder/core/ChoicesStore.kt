package local.universal.builder.core

import java.nio.charset.StandardCharsets
import java.nio.file.AtomicMoveNotSupportedException
import java.nio.file.Files
import java.nio.file.Path
import java.nio.file.StandardCopyOption
import java.time.Instant
import kotlinx.serialization.SerializationException
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json

sealed class LoadResult {
    data class Loaded(val choices: Choices) : LoadResult()
    data object Missing : LoadResult()
    data class Damaged(val backupPath: Path, val reason: String) : LoadResult()
}

sealed class ImportResult {
    data class Success(val choices: Choices) : ImportResult()
    data class Rejected(val reason: String) : ImportResult()
}

class ChoicesStore(
    private val filePath: Path,
    private val clock: () -> Long = { Instant.now().toEpochMilli() }
) {
    private val json = Json {
        prettyPrint = true
        encodeDefaults = true
        ignoreUnknownKeys = false
        explicitNulls = true
    }

    fun load(): LoadResult {
        if (!Files.exists(filePath)) {
            return LoadResult.Missing
        }
        val raw = try {
            Files.readString(filePath, StandardCharsets.UTF_8)
        } catch (e: Exception) {
            val backup = quarantineFile()
            return LoadResult.Damaged(backup, "Could not read saved choices.")
        }

        return when (val parsed = parseAndValidate(raw, requireComplete = false)) {
            is ImportResult.Success -> LoadResult.Loaded(parsed.choices)
            is ImportResult.Rejected -> {
                val backup = quarantineFile()
                LoadResult.Damaged(backup, parsed.reason)
            }
        }
    }

    fun save(choices: Choices) {
        val errors = choices.validate()
        require(errors.isEmpty()) { errors.joinToString(" ") }
        if (choices.search == SearchChoice.CUSTOM && !Choices.isValidSearchTemplate(choices.customSearchUrl.orEmpty())) {
            throw IllegalArgumentException("Custom search address must contain %s and use http:// or https://.")
        }
        if ((choices.dns == DnsChoice.ENCRYPTED_FALLBACK || choices.dns == DnsChoice.ENCRYPTED_ONLY) &&
            choices.dnsProvider == DnsProvider.CUSTOM &&
            !Choices.isValidDohUrl(choices.customDnsUrl.orEmpty())
        ) {
            throw IllegalArgumentException("Custom DNS address must use https://.")
        }

        val parent = filePath.parent
        if (parent != null && !Files.exists(parent)) {
            Files.createDirectories(parent)
        }

        val encoded = json.encodeToString(choices)
        val tempFile = filePath.resolveSibling("${filePath.fileName}.tmp.${clock()}")
        try {
            Files.writeString(tempFile, encoded, StandardCharsets.UTF_8)
            try {
                Files.move(
                    tempFile,
                    filePath,
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING
                )
            } catch (_: AtomicMoveNotSupportedException) {
                Files.move(
                    tempFile,
                    filePath,
                    StandardCopyOption.REPLACE_EXISTING
                )
            }
        } catch (e: Exception) {
            Files.deleteIfExists(tempFile)
            throw e
        }
    }

    fun exportJson(choices: Choices): String {
        val errors = choices.validate()
        require(errors.isEmpty()) { errors.joinToString(" ") }
        return json.encodeToString(choices)
    }

    fun importJson(rawJson: String): ImportResult {
        return parseAndValidate(rawJson, requireComplete = false)
    }

    fun importAndSave(rawJson: String): ImportResult {
        val result = importJson(rawJson)
        if (result is ImportResult.Success) {
            save(result.choices)
        }
        return result
    }

    private fun parseAndValidate(rawJson: String, requireComplete: Boolean): ImportResult {
        if (rawJson.isBlank()) {
            return ImportResult.Rejected("The choices file is empty.")
        }
        val decoded = try {
            json.decodeFromString<Choices>(rawJson)
        } catch (e: SerializationException) {
            return ImportResult.Rejected("The choices file has unknown or damaged fields.")
        } catch (e: IllegalArgumentException) {
            return ImportResult.Rejected("The choices file could not be read.")
        }

        if (decoded.schema != CHOICES_SCHEMA) {
            return ImportResult.Rejected("Unknown choices schema: ${decoded.schema}.")
        }

        val errors = decoded.validate().toMutableList()
        if (decoded.search == SearchChoice.CUSTOM) {
            val template = decoded.customSearchUrl?.trim().orEmpty()
            if (!Choices.isValidSearchTemplate(template)) {
                errors += "Custom search address must start with https:// or http:// and contain %s."
            }
        }
        if (decoded.dns == DnsChoice.ENCRYPTED_FALLBACK || decoded.dns == DnsChoice.ENCRYPTED_ONLY) {
            if (decoded.dnsProvider == DnsProvider.CUSTOM && !Choices.isValidDohUrl(decoded.customDnsUrl?.trim().orEmpty())) {
                errors += "Custom DNS address must be a valid https:// address."
            }
        }
        if (requireComplete && !decoded.canGoOnline) {
            errors += "Some setup questions are still unanswered."
        }

        if (errors.isNotEmpty()) {
            return ImportResult.Rejected(errors.distinct().joinToString(" "))
        }
        return ImportResult.Success(decoded)
    }

    private fun quarantineFile(): Path {
        val backupName = "${filePath.fileName}.damaged.${clock()}"
        val backupPath = filePath.resolveSibling(backupName)
        if (Files.exists(filePath)) {
            Files.move(filePath, backupPath, StandardCopyOption.REPLACE_EXISTING)
        }
        return backupPath
    }
}
