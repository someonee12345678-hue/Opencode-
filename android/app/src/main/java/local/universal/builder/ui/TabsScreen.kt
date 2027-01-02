package local.universal.builder.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.DeleteSweep
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.Shield
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import local.universal.builder.core.EngineTab
import local.universal.builder.core.Jar

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TabsScreen(
    tabs: List<EngineTab>,
    activeTabId: String?,
    jars: List<Jar>,
    hasUndo: Boolean,
    onBack: () -> Unit,
    onSelectTab: (String) -> Unit,
    onCloseTab: (String) -> Unit,
    onNewTab: (Jar) -> Unit,
    onCreateCustomJar: (String) -> Result<Jar>,
    onCloseAll: () -> Unit,
    onUndoCloseAll: () -> Unit,
    onDismissUndo: () -> Unit
) {
    var showJarPicker by remember { mutableStateOf(false) }

    Scaffold(
        modifier = Modifier.safeDrawingPadding(),
        topBar = {
            TopAppBar(
                title = { Text("Tabs (${tabs.size})") },
                navigationIcon = {
                    IconButton(
                        onClick = onBack,
                        modifier = Modifier.size(48.dp)
                    ) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back to browser")
                    }
                },
                actions = {
                    IconButton(
                        onClick = onCloseAll,
                        modifier = Modifier.size(48.dp)
                    ) {
                        Icon(Icons.Filled.DeleteSweep, contentDescription = "Close all tabs")
                    }
                }
            )
        }
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .padding(horizontal = 16.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Button(
                    onClick = { onNewTab(Jar.EVERYDAY) },
                    modifier = Modifier
                        .weight(1f)
                        .heightIn(min = 48.dp)
                ) {
                    Icon(Icons.Filled.Add, contentDescription = null)
                    Spacer(modifier = Modifier.width(6.dp))
                    Text("New tab")
                }
                OutlinedButton(
                    onClick = { onNewTab(Jar.PRIVATE) },
                    modifier = Modifier
                        .weight(1f)
                        .heightIn(min = 48.dp)
                ) {
                    Icon(Icons.Filled.Shield, contentDescription = null)
                    Spacer(modifier = Modifier.width(6.dp))
                    Text("Private")
                }
            }

            Spacer(modifier = Modifier.height(8.dp))

            OutlinedButton(
                onClick = { showJarPicker = true },
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(min = 48.dp)
            ) {
                Text("New tab in another jar")
            }

            if (hasUndo) {
                Spacer(modifier = Modifier.height(10.dp))
                UndoClosedTabsBar(
                    onUndo = onUndoCloseAll,
                    onDismiss = onDismissUndo
                )
            }

            Spacer(modifier = Modifier.height(12.dp))

            LazyColumn(
                modifier = Modifier.weight(1f),
                verticalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                items(tabs, key = { it.id }) { tab ->
                    TabCard(
                        tab = tab,
                        isActive = tab.id == activeTabId,
                        onSelect = { onSelectTab(tab.id) },
                        onClose = { onCloseTab(tab.id) }
                    )
                }
            }
        }
    }

    if (showJarPicker) {
        JarPickerDialog(
            jars = jars,
            onPick = { jar ->
                showJarPicker = false
                onNewTab(jar)
            },
            onCreateAndPick = { name ->
                val created = onCreateCustomJar(name)
                if (created.isSuccess) {
                    showJarPicker = false
                    onNewTab(created.getOrThrow())
                }
                created
            },
            onDismiss = { showJarPicker = false }
        )
    }
}

@Composable
fun TabsSidePanel(
    tabs: List<EngineTab>,
    activeTabId: String?,
    jars: List<Jar>,
    hasUndo: Boolean,
    onSelectTab: (String) -> Unit,
    onCloseTab: (String) -> Unit,
    onNewTab: (Jar) -> Unit,
    onCreateCustomJar: (String) -> Result<Jar>,
    onCloseAll: () -> Unit,
    onUndoCloseAll: () -> Unit,
    onDismissUndo: () -> Unit,
    modifier: Modifier = Modifier
) {
    var showJarPicker by remember { mutableStateOf(false) }

    Surface(
        modifier = modifier.fillMaxHeight(),
        color = MaterialTheme.colorScheme.surface,
        tonalElevation = 1.dp
    ) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(12.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = "Tabs (${tabs.size})",
                    style = MaterialTheme.typography.titleMedium
                )
                IconButton(
                    onClick = onCloseAll,
                    modifier = Modifier.size(48.dp)
                ) {
                    Icon(Icons.Filled.DeleteSweep, contentDescription = "Close all tabs")
                }
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                Button(
                    onClick = { onNewTab(Jar.EVERYDAY) },
                    modifier = Modifier
                        .weight(1f)
                        .heightIn(min = 48.dp)
                ) {
                    Text("New")
                }
                OutlinedButton(
                    onClick = { onNewTab(Jar.PRIVATE) },
                    modifier = Modifier
                        .weight(1f)
                        .heightIn(min = 48.dp)
                ) {
                    Text("Private")
                }
            }

            Spacer(modifier = Modifier.height(6.dp))
            OutlinedButton(
                onClick = { showJarPicker = true },
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(min = 48.dp)
            ) {
                Text("Other jar")
            }

            if (hasUndo) {
                Spacer(modifier = Modifier.height(8.dp))
                UndoClosedTabsBar(
                    onUndo = onUndoCloseAll,
                    onDismiss = onDismissUndo
                )
            }

            Spacer(modifier = Modifier.height(10.dp))
            HorizontalDivider()
            Spacer(modifier = Modifier.height(10.dp))

            LazyColumn(
                modifier = Modifier.weight(1f),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                items(tabs, key = { it.id }) { tab ->
                    TabCard(
                        tab = tab,
                        isActive = tab.id == activeTabId,
                        onSelect = { onSelectTab(tab.id) },
                        onClose = { onCloseTab(tab.id) }
                    )
                }
            }
        }
    }

    if (showJarPicker) {
        JarPickerDialog(
            jars = jars,
            onPick = { jar ->
                showJarPicker = false
                onNewTab(jar)
            },
            onCreateAndPick = { name ->
                val created = onCreateCustomJar(name)
                if (created.isSuccess) {
                    showJarPicker = false
                    onNewTab(created.getOrThrow())
                }
                created
            },
            onDismiss = { showJarPicker = false }
        )
    }
}

@Composable
private fun UndoClosedTabsBar(
    onUndo: () -> Unit,
    onDismiss: () -> Unit
) {
    Card(
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.secondaryContainer),
        modifier = Modifier.fillMaxWidth()
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 12.dp, vertical = 6.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = "Tabs closed",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSecondaryContainer
            )
            Row(verticalAlignment = Alignment.CenterVertically) {
                TextButton(
                    onClick = onUndo,
                    modifier = Modifier.heightIn(min = 48.dp)
                ) {
                    Text("Undo")
                }
                IconButton(
                    onClick = onDismiss,
                    modifier = Modifier.size(48.dp)
                ) {
                    Icon(Icons.Filled.Close, contentDescription = "Dismiss undo")
                }
            }
        }
    }
}

@Composable
private fun TabCard(
    tab: EngineTab,
    isActive: Boolean,
    onSelect: () -> Unit,
    onClose: () -> Unit
) {
    val tabState by tab.state.collectAsState()
    val displayTitle = tabState.title.ifBlank {
        if (tabState.url.isBlank()) "New tab" else tabState.url
    }
    val displayAddress = tabState.url.ifBlank { "No page open" }

    val border = if (isActive) {
        BorderStroke(2.dp, MaterialTheme.colorScheme.primary)
    } else {
        BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.35f))
    }

    Card(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onSelect)
            .semantics {
                contentDescription = "Tab $displayTitle in ${tab.jar.name} jar"
            },
        border = border,
        colors = CardDefaults.cardColors(
            containerColor = if (isActive) {
                MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.35f)
            } else {
                MaterialTheme.colorScheme.surface
            }
        )
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(start = 14.dp, top = 10.dp, bottom = 10.dp, end = 6.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = displayTitle,
                    style = MaterialTheme.typography.titleSmall,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
                Spacer(modifier = Modifier.height(2.dp))
                Text(
                    text = displayAddress,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
                Spacer(modifier = Modifier.height(6.dp))
                AssistChip(
                    onClick = onSelect,
                    label = { Text(tab.jar.name) },
                    leadingIcon = if (tab.jar.isPrivate) {
                        { Icon(Icons.Filled.Lock, contentDescription = null, modifier = Modifier.size(16.dp)) }
                    } else {
                        null
                    }
                )
            }
            IconButton(
                onClick = onClose,
                modifier = Modifier.size(48.dp)
            ) {
                Icon(Icons.Filled.Close, contentDescription = "Close tab $displayTitle")
            }
        }
    }
}

@Composable
private fun JarPickerDialog(
    jars: List<Jar>,
    onPick: (Jar) -> Unit,
    onCreateAndPick: (String) -> Result<Jar>,
    onDismiss: () -> Unit
) {
    var newJarName by remember { mutableStateOf("") }
    var errorText by remember { mutableStateOf<String?>(null) }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Choose a cookie jar") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(
                    text = "Two jars never share sign-ins or cookies.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )

                jars.forEach { jar ->
                    OutlinedButton(
                        onClick = { onPick(jar) },
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(min = 48.dp)
                    ) {
                        Text(jar.name)
                    }
                }

                HorizontalDivider(modifier = Modifier.padding(vertical = 4.dp))

                OutlinedTextField(
                    value = newJarName,
                    onValueChange = {
                        newJarName = it
                        errorText = null
                    },
                    label = { Text("New jar name") },
                    placeholder = { Text("Work, Banking, Shopping") },
                    singleLine = true,
                    isError = errorText != null,
                    supportingText = errorText?.let { err -> { Text(err) } },
                    modifier = Modifier.fillMaxWidth()
                )
            }
        },
        confirmButton = {
            Button(
                onClick = {
                    val result = onCreateAndPick(newJarName)
                    if (result.isFailure) {
                        errorText = result.exceptionOrNull()?.message ?: "Could not create jar."
                    }
                },
                enabled = newJarName.isNotBlank(),
                modifier = Modifier.heightIn(min = 48.dp)
            ) {
                Text("Create & open")
            }
        },
        dismissButton = {
            TextButton(
                onClick = onDismiss,
                modifier = Modifier.heightIn(min = 48.dp)
            ) {
                Text("Cancel")
            }
        }
    )
}
