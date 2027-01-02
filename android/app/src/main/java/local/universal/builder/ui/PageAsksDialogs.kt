package local.universal.builder.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import local.universal.builder.core.Jar
import local.universal.builder.core.PageAsks

@Composable
fun PageAsksHost(
    ask: PageAsks?,
    onLaunchFileChooser: (PageAsks.FileAsk) -> Unit
) {
    if (ask == null) return

    when (ask) {
        is PageAsks.PermissionAsk -> {
            AlertDialog(
                onDismissRequest = { ask.dismiss() },
                title = { Text("${ask.permission.label} request") },
                text = { Text(ask.message) },
                confirmButton = {
                    Button(
                        onClick = { ask.answer(true) },
                        modifier = Modifier.heightIn(min = 48.dp)
                    ) {
                        Text("Allow for this visit")
                    }
                },
                dismissButton = {
                    TextButton(
                        onClick = { ask.answer(false) },
                        modifier = Modifier.heightIn(min = 48.dp)
                    ) {
                        Text("Deny")
                    }
                }
            )
        }

        is PageAsks.AlertAsk -> {
            AlertDialog(
                onDismissRequest = { ask.dismiss() },
                title = { Text(ask.title.ifBlank { ask.siteHost }) },
                text = { Text(ask.message) },
                confirmButton = {
                    Button(
                        onClick = { ask.acknowledge() },
                        modifier = Modifier.heightIn(min = 48.dp)
                    ) {
                        Text("OK")
                    }
                }
            )
        }

        is PageAsks.ConfirmAsk -> {
            AlertDialog(
                onDismissRequest = { ask.dismiss() },
                title = { Text(ask.title.ifBlank { ask.siteHost }) },
                text = { Text(ask.message) },
                confirmButton = {
                    Button(
                        onClick = { ask.answer(true) },
                        modifier = Modifier.heightIn(min = 48.dp)
                    ) {
                        Text("Yes")
                    }
                },
                dismissButton = {
                    TextButton(
                        onClick = { ask.answer(false) },
                        modifier = Modifier.heightIn(min = 48.dp)
                    ) {
                        Text("No")
                    }
                }
            )
        }

        is PageAsks.TextAsk -> {
            var input by remember(ask.id) { mutableStateOf(ask.defaultText) }
            AlertDialog(
                onDismissRequest = { ask.dismiss() },
                title = { Text(ask.title.ifBlank { ask.siteHost }) },
                text = {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        if (ask.message.isNotBlank()) {
                            Text(ask.message)
                        }
                        OutlinedTextField(
                            value = input,
                            onValueChange = { input = it },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth()
                        )
                    }
                },
                confirmButton = {
                    Button(
                        onClick = { ask.answer(input) },
                        modifier = Modifier.heightIn(min = 48.dp)
                    ) {
                        Text("OK")
                    }
                },
                dismissButton = {
                    TextButton(
                        onClick = { ask.answer(null) },
                        modifier = Modifier.heightIn(min = 48.dp)
                    ) {
                        Text("Cancel")
                    }
                }
            )
        }

        is PageAsks.ChoiceAsk -> {
            val selected = remember(ask.id) {
                mutableStateListOf<String>().apply {
                    addAll(ask.items.filter { it.selected }.map { it.id })
                }
            }
            AlertDialog(
                onDismissRequest = { ask.dismiss() },
                title = { Text(ask.title) },
                text = {
                    Column(
                        modifier = Modifier.verticalScroll(rememberScrollState()),
                        verticalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        ask.items.forEach { item ->
                            val isChecked = item.id in selected
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .heightIn(min = 48.dp)
                                    .clickable(enabled = !item.disabled) {
                                        if (ask.multiple) {
                                            if (isChecked) selected.remove(item.id) else selected.add(item.id)
                                        } else {
                                            selected.clear()
                                            selected.add(item.id)
                                        }
                                    }
                                    .padding(vertical = 4.dp),
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                if (ask.multiple) {
                                    Checkbox(
                                        checked = isChecked,
                                        onCheckedChange = null,
                                        enabled = !item.disabled
                                    )
                                } else {
                                    RadioButton(
                                        selected = isChecked,
                                        onClick = null,
                                        enabled = !item.disabled
                                    )
                                }
                                Spacer(modifier = Modifier.width(8.dp))
                                Text(
                                    text = item.label,
                                    color = if (item.disabled) {
                                        MaterialTheme.colorScheme.onSurfaceVariant
                                    } else {
                                        MaterialTheme.colorScheme.onSurface
                                    }
                                )
                            }
                        }
                    }
                },
                confirmButton = {
                    Button(
                        onClick = { ask.answer(selected.toList()) },
                        modifier = Modifier.heightIn(min = 48.dp)
                    ) {
                        Text("Confirm")
                    }
                },
                dismissButton = {
                    TextButton(
                        onClick = { ask.answer(null) },
                        modifier = Modifier.heightIn(min = 48.dp)
                    ) {
                        Text("Cancel")
                    }
                }
            )
        }

        is PageAsks.FileAsk -> {
            AlertDialog(
                onDismissRequest = { ask.dismiss() },
                title = { Text(ask.title) },
                text = { Text("${ask.siteHost} asks to choose a file from your phone.") },
                confirmButton = {
                    Button(
                        onClick = { onLaunchFileChooser(ask) },
                        modifier = Modifier.heightIn(min = 48.dp)
                    ) {
                        Text("Choose file")
                    }
                },
                dismissButton = {
                    TextButton(
                        onClick = { ask.answer(null) },
                        modifier = Modifier.heightIn(min = 48.dp)
                    ) {
                        Text("Cancel")
                    }
                }
            )
        }

        is PageAsks.DownloadAsk -> {
            val sizeText = if (ask.contentLength > 0L) {
                " (${formatByteSize(ask.contentLength)})"
            } else {
                ""
            }
            AlertDialog(
                onDismissRequest = { ask.dismiss() },
                title = { Text("Save file?") },
                text = {
                    Text(
                        "${ask.siteHost} wants to download ${ask.fileName}$sizeText. " +
                            "You will pick where to save it, and nothing will open or install on its own."
                    )
                },
                confirmButton = {
                    Button(
                        onClick = { ask.answer(true) },
                        modifier = Modifier.heightIn(min = 48.dp)
                    ) {
                        Text("Choose where to save")
                    }
                },
                dismissButton = {
                    TextButton(
                        onClick = { ask.answer(false) },
                        modifier = Modifier.heightIn(min = 48.dp)
                    ) {
                        Text("Cancel")
                    }
                }
            )
        }

        is PageAsks.UnsupportedAsk -> {
            AlertDialog(
                onDismissRequest = { ask.dismiss() },
                title = { Text("Prompt refused") },
                text = { Text(ask.message) },
                confirmButton = {
                    Button(
                        onClick = { ask.acknowledge() },
                        modifier = Modifier.heightIn(min = 48.dp)
                    ) {
                        Text("OK")
                    }
                }
            )
        }
    }
}

@Composable
fun ExternalLinkDialog(
    url: String,
    canGoOnline: Boolean,
    onOpenInJar: (Jar) -> Unit,
    onDismiss: () -> Unit
) {
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Link from another app") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(
                    text = if (canGoOnline) {
                        "Check the address before opening it:"
                    } else {
                        "Finish setup first before opening links. The link was:"
                    },
                    style = MaterialTheme.typography.bodyMedium
                )
                Text(
                    text = url,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.primary
                )
            }
        },
        confirmButton = {
            if (canGoOnline) {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(
                        onClick = { onOpenInJar(Jar.PRIVATE) },
                        modifier = Modifier.heightIn(min = 48.dp)
                    ) {
                        Text("Private")
                    }
                    Button(
                        onClick = { onOpenInJar(Jar.EVERYDAY) },
                        modifier = Modifier.heightIn(min = 48.dp)
                    ) {
                        Text("Open")
                    }
                }
            } else {
                Button(
                    onClick = onDismiss,
                    modifier = Modifier.heightIn(min = 48.dp)
                ) {
                    Text("OK")
                }
            }
        },
        dismissButton = {
            if (canGoOnline) {
                TextButton(
                    onClick = onDismiss,
                    modifier = Modifier.heightIn(min = 48.dp)
                ) {
                    Text("Cancel")
                }
            }
        }
    )
}

private fun formatByteSize(bytes: Long): String {
    if (bytes < 1024L) return "$bytes B"
    val kb = bytes / 1024.0
    if (kb < 1024.0) return String.format("%.1f KB", kb)
    val mb = kb / 1024.0
    if (mb < 1024.0) return String.format("%.1f MB", mb)
    val gb = mb / 1024.0
    return String.format("%.2f GB", gb)
}
