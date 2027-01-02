package local.universal.builder.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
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

@Composable
fun SetupScreen(
    initialChoices: Choices,
    damagedFileMessage: String?,
    onComplete: (Choices) -> Unit
) {
    val questions = ChoiceQuestion.entries
    var draft by rememberSaveable(stateSaver = ChoicesSaver) { mutableStateOf(initialChoices) }
    var stepIndex by rememberSaveable {
        val firstOpen = initialChoices.unanswered().firstOrNull()
        mutableIntStateOf(if (firstOpen != null) questions.indexOf(firstOpen) else questions.size)
    }
    var previewingStrict by rememberSaveable { mutableStateOf(false) }

    val onSummaryStep = stepIndex >= questions.size

    BackHandler(enabled = previewingStrict || stepIndex > 0) {
        when {
            previewingStrict -> previewingStrict = false
            stepIndex > 0 -> stepIndex -= 1
        }
    }

    Surface(
        modifier = Modifier
            .fillMaxSize()
            .safeDrawingPadding(),
        color = MaterialTheme.colorScheme.background
    ) {
        if (previewingStrict) {
            StrictPreviewView(
                strictChoices = Choices.strict(),
                onAgree = {
                    draft = Choices.strict()
                    previewingStrict = false
                    stepIndex = questions.size
                },
                onBack = { previewingStrict = false }
            )
        } else if (onSummaryStep) {
            SetupSummaryView(
                choices = draft,
                onChangeQuestion = { question ->
                    stepIndex = questions.indexOf(question)
                },
                onBack = { stepIndex = questions.lastIndex },
                onFinish = { onComplete(draft) }
            )
        } else {
            val question = questions[stepIndex]
            val progress = (stepIndex + 1).toFloat() / (questions.size + 1).toFloat()
            val answeredCurrent = isQuestionAnswered(draft, question)

            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(horizontal = 20.dp, vertical = 16.dp)
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = "Setup ${stepIndex + 1} of ${questions.size}",
                        style = MaterialTheme.typography.labelLarge,
                        color = MaterialTheme.colorScheme.primary
                    )
                    TextButton(
                        onClick = { previewingStrict = true },
                        modifier = Modifier.heightIn(min = 48.dp)
                    ) {
                        Text("Use the strict set")
                    }
                }

                Spacer(modifier = Modifier.height(6.dp))
                LinearProgressIndicator(
                    progress = { progress },
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(6.dp)
                )

                if (damagedFileMessage != null) {
                    Spacer(modifier = Modifier.height(12.dp))
                    Card(
                        colors = CardDefaults.cardColors(
                            containerColor = MaterialTheme.colorScheme.errorContainer
                        )
                    ) {
                        Text(
                            text = damagedFileMessage,
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onErrorContainer,
                            modifier = Modifier.padding(14.dp)
                        )
                    }
                }

                Spacer(modifier = Modifier.height(20.dp))

                Column(
                    modifier = Modifier
                        .weight(1f)
                        .verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    Text(
                        text = question.title,
                        style = MaterialTheme.typography.headlineSmall,
                        color = MaterialTheme.colorScheme.onBackground
                    )
                    Text(
                        text = question.helpText,
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )

                    Spacer(modifier = Modifier.height(4.dp))

                    QuestionOptions(
                        question = question,
                        choices = draft,
                        onUpdate = { draft = it }
                    )
                }

                Spacer(modifier = Modifier.height(12.dp))

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    OutlinedButton(
                        onClick = { if (stepIndex > 0) stepIndex -= 1 },
                        enabled = stepIndex > 0,
                        modifier = Modifier.heightIn(min = 48.dp)
                    ) {
                        Text("Back")
                    }

                    Button(
                        onClick = { stepIndex += 1 },
                        enabled = answeredCurrent,
                        modifier = Modifier.heightIn(min = 48.dp)
                    ) {
                        Text(if (stepIndex == questions.lastIndex) "Review" else "Next")
                    }
                }
            }
        }
    }
}

@Composable
private fun StrictPreviewView(
    strictChoices: Choices,
    onAgree: () -> Unit,
    onBack: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(horizontal = 20.dp, vertical = 16.dp)
    ) {
        Text(
            text = "Strict set",
            style = MaterialTheme.typography.headlineSmall
        )
        Spacer(modifier = Modifier.height(4.dp))
        Text(
            text = "Review every rule below before agreeing. Nothing goes online until you confirm.",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Spacer(modifier = Modifier.height(14.dp))

        Column(
            modifier = Modifier
                .weight(1f)
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            for (question in ChoiceQuestion.entries) {
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
                ) {
                    Column(modifier = Modifier.padding(14.dp)) {
                        Text(
                            text = question.title,
                            style = MaterialTheme.typography.titleSmall
                        )
                        Spacer(modifier = Modifier.height(2.dp))
                        Text(
                            text = ChoiceLabels.summaryFor(strictChoices, question),
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            }
        }

        Spacer(modifier = Modifier.height(12.dp))
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
            OutlinedButton(
                onClick = onBack,
                modifier = Modifier.heightIn(min = 48.dp)
            ) {
                Text("Back")
            }
            Button(
                onClick = onAgree,
                modifier = Modifier.heightIn(min = 48.dp)
            ) {
                Text("Use these rules")
            }
        }
    }
}

@Composable
private fun SetupSummaryView(
    choices: Choices,
    onChangeQuestion: (ChoiceQuestion) -> Unit,
    onBack: () -> Unit,
    onFinish: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(horizontal = 20.dp, vertical = 16.dp)
    ) {
        Text(
            text = "Review your choices",
            style = MaterialTheme.typography.headlineSmall
        )
        Spacer(modifier = Modifier.height(4.dp))
        Text(
            text = "Nothing is opened until you confirm below.",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Spacer(modifier = Modifier.height(12.dp))
        LinearProgressIndicator(
            progress = { 1f },
            modifier = Modifier
                .fillMaxWidth()
                .height(6.dp)
        )
        Spacer(modifier = Modifier.height(12.dp))

        Column(
            modifier = Modifier
                .weight(1f)
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            for (question in ChoiceQuestion.entries) {
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
                ) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 14.dp, vertical = 10.dp),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text(
                                text = question.title,
                                style = MaterialTheme.typography.titleSmall
                            )
                            Spacer(modifier = Modifier.height(2.dp))
                            Text(
                                text = ChoiceLabels.summaryFor(choices, question),
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                        Spacer(modifier = Modifier.width(8.dp))
                        TextButton(
                            onClick = { onChangeQuestion(question) },
                            modifier = Modifier
                                .heightIn(min = 48.dp)
                                .semantics {
                                    contentDescription = "Change ${question.title}"
                                }
                        ) {
                            Text("Change")
                        }
                    }
                }
            }
        }

        Spacer(modifier = Modifier.height(12.dp))
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
            OutlinedButton(
                onClick = onBack,
                modifier = Modifier.heightIn(min = 48.dp)
            ) {
                Text("Back")
            }
            Button(
                onClick = onFinish,
                enabled = choices.canGoOnline,
                modifier = Modifier.heightIn(min = 48.dp)
            ) {
                Text("Start browsing")
            }
        }
    }
}

@Composable
internal fun QuestionOptions(
    question: ChoiceQuestion,
    choices: Choices,
    onUpdate: (Choices) -> Unit
) {
    when (question) {
        ChoiceQuestion.COOKIES -> {
            CookieChoice.entries.forEach { option ->
                OptionCard(
                    label = ChoiceLabels.cookieLabel(option),
                    selected = choices.cookies == option,
                    onClick = { onUpdate(choices.copy(cookies = option)) }
                )
            }
        }

        ChoiceQuestion.TRACKERS -> {
            TrackerChoice.entries.forEach { option ->
                OptionCard(
                    label = ChoiceLabels.trackerLabel(option),
                    selected = choices.trackers == option,
                    onClick = { onUpdate(choices.copy(trackers = option)) }
                )
            }
        }

        ChoiceQuestion.FINGERPRINTING -> {
            FingerprintingChoice.entries.forEach { option ->
                OptionCard(
                    label = ChoiceLabels.fingerprintingLabel(option),
                    selected = choices.fingerprinting == option,
                    onClick = { onUpdate(choices.copy(fingerprinting = option)) }
                )
            }
        }

        ChoiceQuestion.GLOBAL_PRIVACY_CONTROL -> {
            GlobalPrivacyChoice.entries.forEach { option ->
                OptionCard(
                    label = ChoiceLabels.gpcLabel(option),
                    selected = choices.globalPrivacyControl == option,
                    onClick = { onUpdate(choices.copy(globalPrivacyControl = option)) }
                )
            }
        }

        ChoiceQuestion.DANGEROUS_SITES -> {
            SafeBrowsingChoice.entries.forEach { option ->
                OptionCard(
                    label = ChoiceLabels.safeBrowsingLabel(option),
                    selected = choices.dangerousSiteWarnings == option,
                    onClick = { onUpdate(choices.copy(dangerousSiteWarnings = option)) }
                )
            }
        }

        ChoiceQuestion.DNS -> {
            DnsChoice.entries.forEach { option ->
                OptionCard(
                    label = ChoiceLabels.dnsLabel(option),
                    selected = choices.dns == option,
                    onClick = {
                        val updated = if (option == DnsChoice.SYSTEM) {
                            choices.copy(dns = option, dnsProvider = null, customDnsUrl = null)
                        } else {
                            choices.copy(dns = option)
                        }
                        onUpdate(updated)
                    }
                )
            }
            if (choices.dns == DnsChoice.ENCRYPTED_FALLBACK || choices.dns == DnsChoice.ENCRYPTED_ONLY) {
                HorizontalDivider(modifier = Modifier.padding(vertical = 4.dp))
                Text(
                    text = "Choose an encrypted DNS provider",
                    style = MaterialTheme.typography.titleSmall
                )
                DnsProvider.entries.forEach { provider ->
                    OptionCard(
                        label = provider.label,
                        selected = choices.dnsProvider == provider,
                        onClick = {
                            onUpdate(
                                choices.copy(
                                    dnsProvider = provider,
                                    customDnsUrl = if (provider == DnsProvider.CUSTOM) choices.customDnsUrl else null
                                )
                            )
                        }
                    )
                }
                if (choices.dnsProvider == DnsProvider.CUSTOM) {
                    val value = choices.customDnsUrl.orEmpty()
                    val isError = value.isNotBlank() && !Choices.isValidDohUrl(value.trim())
                    OutlinedTextField(
                        value = value,
                        onValueChange = { onUpdate(choices.copy(customDnsUrl = it)) },
                        label = { Text("HTTPS DNS address") },
                        placeholder = { Text("https://dns.example.org/dns-query") },
                        singleLine = true,
                        isError = isError,
                        supportingText = {
                            Text(
                                if (isError) "Must start with https:// and have a valid host."
                                else "Example: https://dns.quad9.net/dns-query"
                            )
                        },
                        modifier = Modifier.fillMaxWidth()
                    )
                }
            }
        }

        ChoiceQuestion.SEARCH -> {
            SearchChoice.entries.forEach { option ->
                OptionCard(
                    label = ChoiceLabels.searchLabel(option),
                    selected = choices.search == option,
                    onClick = {
                        onUpdate(
                            choices.copy(
                                search = option,
                                customSearchUrl = if (option == SearchChoice.CUSTOM) choices.customSearchUrl else null
                            )
                        )
                    }
                )
            }
            if (choices.search == SearchChoice.CUSTOM) {
                val value = choices.customSearchUrl.orEmpty()
                val isError = value.isNotBlank() && !Choices.isValidSearchTemplate(value.trim())
                OutlinedTextField(
                    value = value,
                    onValueChange = { onUpdate(choices.copy(customSearchUrl = it)) },
                    label = { Text("Search address with %s") },
                    placeholder = { Text("https://example.org/search?q=%s") },
                    singleLine = true,
                    isError = isError,
                    supportingText = {
                        Text(
                            if (isError) "Must start with https:// or http:// and contain %s."
                            else "Use %s where your search words go."
                        )
                    },
                    modifier = Modifier.fillMaxWidth()
                )
            }
        }

        ChoiceQuestion.ON_CLOSE -> {
            OnCloseChoice.entries.forEach { option ->
                OptionCard(
                    label = ChoiceLabels.onCloseLabel(option),
                    selected = choices.onClose == option,
                    onClick = { onUpdate(choices.copy(onClose = option)) }
                )
            }
        }

        ChoiceQuestion.CAMERA -> {
            PermissionPolicy.entries.forEach { option ->
                OptionCard(
                    label = ChoiceLabels.permissionLabel(option),
                    selected = choices.camera == option,
                    onClick = { onUpdate(choices.copy(camera = option)) }
                )
            }
        }

        ChoiceQuestion.MICROPHONE -> {
            PermissionPolicy.entries.forEach { option ->
                OptionCard(
                    label = ChoiceLabels.permissionLabel(option),
                    selected = choices.microphone == option,
                    onClick = { onUpdate(choices.copy(microphone = option)) }
                )
            }
        }

        ChoiceQuestion.LOCATION -> {
            PermissionPolicy.entries.forEach { option ->
                OptionCard(
                    label = ChoiceLabels.permissionLabel(option),
                    selected = choices.location == option,
                    onClick = { onUpdate(choices.copy(location = option)) }
                )
            }
        }

        ChoiceQuestion.NOTIFICATIONS -> {
            PermissionPolicy.entries.forEach { option ->
                OptionCard(
                    label = ChoiceLabels.permissionLabel(option),
                    selected = choices.notifications == option,
                    onClick = { onUpdate(choices.copy(notifications = option)) }
                )
            }
        }
    }
}

@Composable
private fun OptionCard(
    label: String,
    selected: Boolean,
    onClick: () -> Unit
) {
    val border = if (selected) {
        BorderStroke(2.dp, MaterialTheme.colorScheme.primary)
    } else {
        BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.4f))
    }
    val container = if (selected) {
        MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.45f)
    } else {
        MaterialTheme.colorScheme.surface
    }

    Card(
        modifier = Modifier
            .fillMaxWidth()
            .heightIn(min = 54.dp)
            .clickable(role = Role.RadioButton, onClick = onClick),
        border = border,
        colors = CardDefaults.cardColors(containerColor = container)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 14.dp, vertical = 12.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            RadioButton(
                selected = selected,
                onClick = null
            )
            Spacer(modifier = Modifier.width(10.dp))
            Text(
                text = label,
                style = MaterialTheme.typography.bodyLarge,
                color = MaterialTheme.colorScheme.onSurface
            )
        }
    }
}

internal fun isQuestionAnswered(choices: Choices, question: ChoiceQuestion): Boolean {
    return question !in choices.unanswered()
}

private val ChoicesSaver = androidx.compose.runtime.saveable.listSaver<Choices, Any?>(
    save = { c ->
        listOf(
            c.schema,
            c.cookies?.name,
            c.trackers?.name,
            c.fingerprinting?.name,
            c.globalPrivacyControl?.name,
            c.dangerousSiteWarnings?.name,
            c.dns?.name,
            c.dnsProvider?.name,
            c.customDnsUrl,
            c.search?.name,
            c.customSearchUrl,
            c.onClose?.name,
            c.camera?.name,
            c.microphone?.name,
            c.location?.name,
            c.notifications?.name
        )
    },
    restore = { list ->
        Choices(
            schema = list[0] as String,
            cookies = (list[1] as String?)?.let { CookieChoice.valueOf(it) },
            trackers = (list[2] as String?)?.let { TrackerChoice.valueOf(it) },
            fingerprinting = (list[3] as String?)?.let { FingerprintingChoice.valueOf(it) },
            globalPrivacyControl = (list[4] as String?)?.let { GlobalPrivacyChoice.valueOf(it) },
            dangerousSiteWarnings = (list[5] as String?)?.let { SafeBrowsingChoice.valueOf(it) },
            dns = (list[6] as String?)?.let { DnsChoice.valueOf(it) },
            dnsProvider = (list[7] as String?)?.let { DnsProvider.valueOf(it) },
            customDnsUrl = list[8] as String?,
            search = (list[9] as String?)?.let { SearchChoice.valueOf(it) },
            customSearchUrl = list[10] as String?,
            onClose = (list[11] as String?)?.let { OnCloseChoice.valueOf(it) },
            camera = (list[12] as String?)?.let { PermissionPolicy.valueOf(it) },
            microphone = (list[13] as String?)?.let { PermissionPolicy.valueOf(it) },
            location = (list[14] as String?)?.let { PermissionPolicy.valueOf(it) },
            notifications = (list[15] as String?)?.let { PermissionPolicy.valueOf(it) }
        )
    }
)
