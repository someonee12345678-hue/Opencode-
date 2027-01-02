package local.universal.builder.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import local.universal.builder.core.Address
import local.universal.builder.core.Choices
import local.universal.builder.core.Jar
import local.universal.builder.core.SecurityState
import local.universal.builder.core.SiteLeavingSummary
import local.universal.builder.core.SitePermission

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SiteSheet(
    url: String,
    security: SecurityState,
    jar: Jar,
    choices: Choices,
    grantedForVisit: Set<SitePermission>,
    leavingSummary: SiteLeavingSummary,
    leavingNotice: String?,
    onForgetSite: (String) -> Unit,
    onOpenLeaving: () -> Unit,
    onDismiss: () -> Unit
) {
    val host = Address.extractHostOnly(url)

    ModalBottomSheet(onDismissRequest = onDismiss) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 20.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                text = host ?: "No site open",
                style = MaterialTheme.typography.titleLarge
            )

            Text(
                text = when (security) {
                    SecurityState.SECURE -> "Connection is encrypted (HTTPS)."
                    SecurityState.INSECURE -> "Connection is not encrypted. Avoid entering passwords here."
                    SecurityState.LOCAL -> "Local address on this phone or your local network."
                    SecurityState.NONE -> "No web page loaded."
                },
                style = MaterialTheme.typography.bodyMedium,
                color = if (security == SecurityState.INSECURE) {
                    MaterialTheme.colorScheme.error
                } else {
                    MaterialTheme.colorScheme.onSurfaceVariant
                }
            )

            Card(
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant),
                modifier = Modifier.fillMaxWidth()
            ) {
                Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(
                        text = "Cookie jar: ${jar.name}",
                        style = MaterialTheme.typography.titleSmall
                    )
                    Text(
                        text = if (jar.isPrivate) {
                            "Private tab. Nothing is written to What left the phone."
                        } else {
                            "Sign-ins stay inside this jar only."
                        },
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }

            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(
                    text = "What this site may do",
                    style = MaterialTheme.typography.titleSmall
                )
                if (grantedForVisit.isEmpty()) {
                    Text(
                        text = "No permissions granted for this visit.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                } else {
                    Text(
                        text = "Allowed for this visit only: ${grantedForVisit.joinToString(", ") { it.label }}",
                        style = MaterialTheme.typography.bodyMedium
                    )
                }
                Text(
                    text = "Camera: ${choices.camera?.let(ChoiceLabels::permissionLabel) ?: "Never"} · " +
                        "Mic: ${choices.microphone?.let(ChoiceLabels::permissionLabel) ?: "Never"} · " +
                        "Location: ${choices.location?.let(ChoiceLabels::permissionLabel) ?: "Never"} · " +
                        "Notifications: ${choices.notifications?.let(ChoiceLabels::permissionLabel) ?: "Never"}",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            HorizontalDivider()

            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(
                    text = "What left the phone on this site",
                    style = MaterialTheme.typography.titleSmall
                )
                if (jar.isPrivate) {
                    Text(
                        text = "Not recorded in private tabs.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                } else {
                    Text(
                        text = "Contacted: ${leavingSummary.totalContacted} (${leavingSummary.uniqueContactedHosts} computers) · " +
                            "Blocked: ${leavingSummary.totalBlocked}",
                        style = MaterialTheme.typography.bodyMedium
                    )
                    if (!leavingNotice.isNullOrBlank()) {
                        Text(
                            text = leavingNotice,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                OutlinedButton(
                    onClick = {
                        onDismiss()
                        onOpenLeaving()
                    },
                    modifier = Modifier
                        .weight(1f)
                        .heightIn(min = 48.dp)
                ) {
                    Text("See full list")
                }

                if (host != null) {
                    Button(
                        onClick = {
                            onForgetSite(host)
                            onDismiss()
                        },
                        colors = ButtonDefaults.buttonColors(
                            containerColor = MaterialTheme.colorScheme.error,
                            contentColor = MaterialTheme.colorScheme.onError
                        ),
                        modifier = Modifier
                            .weight(1f)
                            .heightIn(min = 48.dp)
                    ) {
                        Text("Forget this site")
                    }
                }
            }

            Spacer(modifier = Modifier.height(16.dp))
        }
    }
}
