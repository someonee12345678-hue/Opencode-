package local.universal.builder.ui

import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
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
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Block
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.DeleteOutline
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import local.universal.builder.core.LeavingEvent
import local.universal.builder.core.LeavingKind
import local.universal.builder.core.SiteLeavingSummary

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun LeavingScreen(
    events: List<LeavingEvent>,
    totalsBySite: List<SiteLeavingSummary>,
    leavingNotice: String?,
    onBack: () -> Unit,
    onClear: () -> Unit
) {
    var blockedOnly by rememberSaveable { mutableStateOf(false) }
    var showTotals by rememberSaveable { mutableStateOf(false) }
    val timeFormatter = remember { SimpleDateFormat("HH:mm:ss", Locale.getDefault()) }

    val filteredEvents = remember(events, blockedOnly) {
        val base = if (blockedOnly) events.filter { !it.allowed } else events
        base.asReversed()
    }

    Scaffold(
        modifier = Modifier.safeDrawingPadding(),
        topBar = {
            TopAppBar(
                title = { Text("What left the phone") },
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
                        onClick = onClear,
                        enabled = events.isNotEmpty(),
                        modifier = Modifier.size(48.dp)
                    ) {
                        Icon(Icons.Filled.DeleteOutline, contentDescription = "Clear log")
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
            if (!leavingNotice.isNullOrBlank()) {
                Card(
                    colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.secondaryContainer),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        text = leavingNotice,
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSecondaryContainer,
                        modifier = Modifier.padding(12.dp)
                    )
                }
                Spacer(modifier = Modifier.height(10.dp))
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                FilterChip(
                    selected = !showTotals && !blockedOnly,
                    onClick = {
                        showTotals = false
                        blockedOnly = false
                    },
                    label = { Text("All (${events.size})") },
                    modifier = Modifier.heightIn(min = 48.dp)
                )
                FilterChip(
                    selected = !showTotals && blockedOnly,
                    onClick = {
                        showTotals = false
                        blockedOnly = true
                    },
                    label = { Text("Blocked (${events.count { !it.allowed }})") },
                    modifier = Modifier.heightIn(min = 48.dp)
                )
                FilterChip(
                    selected = showTotals,
                    onClick = { showTotals = true },
                    label = { Text("By site (${totalsBySite.size})") },
                    modifier = Modifier.heightIn(min = 48.dp)
                )
            }

            Spacer(modifier = Modifier.height(10.dp))
            Text(
                text = "Host names only. Private tabs are never written down.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Spacer(modifier = Modifier.height(10.dp))

            if (showTotals) {
                if (totalsBySite.isEmpty()) {
                    EmptyLeavingMessage("No sites recorded yet.")
                } else {
                    LazyColumn(
                        modifier = Modifier.weight(1f),
                        verticalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        items(totalsBySite, key = { it.siteHost }) { summary ->
                            Card(
                                modifier = Modifier.fillMaxWidth(),
                                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
                            ) {
                                Column(modifier = Modifier.padding(14.dp)) {
                                    Text(
                                        text = summary.siteHost,
                                        style = MaterialTheme.typography.titleSmall,
                                        maxLines = 1,
                                        overflow = TextOverflow.Ellipsis
                                    )
                                    Spacer(modifier = Modifier.height(4.dp))
                                    Text(
                                        text = "Contacted: ${summary.totalContacted} (${summary.uniqueContactedHosts} hosts) · " +
                                            "Blocked: ${summary.totalBlocked} (${summary.uniqueBlockedHosts} hosts)",
                                        style = MaterialTheme.typography.bodySmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                }
                            }
                        }
                    }
                }
            } else {
                if (filteredEvents.isEmpty()) {
                    EmptyLeavingMessage(
                        if (blockedOnly) "Nothing blocked yet." else "No network events recorded yet."
                    )
                } else {
                    LazyColumn(
                        modifier = Modifier.weight(1f),
                        verticalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        items(
                            items = filteredEvents,
                            key = { "${it.timestampMillis}-${it.siteHost}-${it.contactedHost}-${it.allowed}-${it.reason}" }
                        ) { event ->
                            LeavingEventRow(
                                event = event,
                                formattedTime = timeFormatter.format(Date(event.timestampMillis))
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun EmptyLeavingMessage(text: String) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 32.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Text(
            text = text,
            style = MaterialTheme.typography.bodyLarge,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

@Composable
private fun LeavingEventRow(
    event: LeavingEvent,
    formattedTime: String
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(12.dp),
            verticalAlignment = Alignment.Top
        ) {
            Icon(
                imageVector = if (event.allowed) Icons.Filled.CheckCircle else Icons.Filled.Block,
                contentDescription = if (event.allowed) "Allowed" else "Blocked",
                tint = if (event.allowed) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.error,
                modifier = Modifier.size(20.dp)
            )
            Spacer(modifier = Modifier.width(10.dp))
            Column(modifier = Modifier.weight(1f)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Text(
                        text = event.contactedHost,
                        style = MaterialTheme.typography.titleSmall,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f)
                    )
                    Spacer(modifier = Modifier.width(8.dp))
                    Text(
                        text = formattedTime,
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
                Spacer(modifier = Modifier.height(2.dp))
                Text(
                    text = "On ${event.siteHost} · ${kindLabel(event.kind)} · ${if (event.allowed) "Allowed" else "Blocked"}",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Spacer(modifier = Modifier.height(2.dp))
                HorizontalDivider(color = MaterialTheme.colorScheme.outline.copy(alpha = 0.2f))
                Spacer(modifier = Modifier.height(2.dp))
                Text(
                    text = event.reason,
                    style = MaterialTheme.typography.bodySmall
                )
            }
        }
    }
}

private fun kindLabel(kind: LeavingKind): String = when (kind) {
    LeavingKind.PAGE -> "Page"
    LeavingKind.PICTURE -> "Picture"
    LeavingKind.SCRIPT -> "Script"
    LeavingKind.OTHER -> "Other"
}
