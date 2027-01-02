package local.universal.builder.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Computer
import androidx.compose.material.icons.filled.FindInPage
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.filled.KeyboardArrowUp
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.LockOpen
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material.icons.filled.Public
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.Shield
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.VerticalDivider
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import local.universal.builder.AppUiState
import local.universal.builder.TabSurfaceHost
import local.universal.builder.core.Address
import local.universal.builder.core.ApplyReport
import local.universal.builder.core.EngineTab
import local.universal.builder.core.Jar
import local.universal.builder.core.SecurityState
import local.universal.builder.core.SiteLeavingSummary
import local.universal.builder.core.TabState

@Composable
fun BrowserScreen(
    uiState: AppUiState,
    applyReport: ApplyReport,
    surfaceHost: TabSurfaceHost,
    leavingSummaryForUrl: (String) -> SiteLeavingSummary,
    onSubmitAddress: (String) -> Unit,
    onSelectTab: (String) -> Unit,
    onCloseTab: (String) -> Unit,
    onNewTab: (Jar) -> Unit,
    onCreateCustomJar: (String) -> Result<Jar>,
    onCloseAllTabs: () -> Unit,
    onUndoCloseAllTabs: () -> Unit,
    onDismissUndo: () -> Unit,
    onOpenTabsScreen: () -> Unit,
    onOpenLeavingScreen: () -> Unit,
    onOpenSettingsScreen: () -> Unit,
    onForgetSite: (String) -> Unit,
    onDismissBanner: () -> Unit
) {
    val activeTab = uiState.activeTab
    val tabState by activeTab?.state?.collectAsState() ?: remember { mutableStateOf(TabState()) }
    val grantedMap by activeTab?.grantedVisitPermissions?.collectAsState()
        ?: remember { mutableStateOf(emptyMap()) }

    var showSiteSheet by remember { mutableStateOf(false) }
    var showMenu by remember { mutableStateOf(false) }
    var showFindBar by rememberSaveable { mutableStateOf(false) }
    var findQuery by rememberSaveable { mutableStateOf("") }

    val focusManager = LocalFocusManager.current
    var addressText by remember { mutableStateOf(tabState.url) }
    var addressFocused by remember { mutableStateOf(false) }

    LaunchedEffect(tabState.url, activeTab?.id, addressFocused) {
        if (!addressFocused) {
            addressText = tabState.url
        }
    }

    LaunchedEffect(activeTab?.id) {
        if (showFindBar) {
            activeTab?.clearFind()
            findQuery = ""
            showFindBar = false
        }
    }

    BoxWithConstraints(
        modifier = Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background)
            .safeDrawingPadding()
            .imePadding()
    ) {
        val wideLayout = maxWidth >= 600.dp

        Row(modifier = Modifier.fillMaxSize()) {
            if (wideLayout) {
                TabsSidePanel(
                    tabs = uiState.tabs,
                    activeTabId = uiState.activeTabId,
                    jars = uiState.jars,
                    hasUndo = uiState.undoClosedTabs != null,
                    onSelectTab = onSelectTab,
                    onCloseTab = onCloseTab,
                    onNewTab = onNewTab,
                    onCreateCustomJar = onCreateCustomJar,
                    onCloseAll = onCloseAllTabs,
                    onUndoCloseAll = onUndoCloseAllTabs,
                    onDismissUndo = onDismissUndo,
                    modifier = Modifier.width(280.dp)
                )
                VerticalDivider()
            }

            Column(modifier = Modifier.weight(1f).fillMaxHeight()) {
                if (uiState.statusBanner != null) {
                    StatusBanner(
                        message = uiState.statusBanner,
                        onDismiss = onDismissBanner
                    )
                }

                if (showFindBar && activeTab != null) {
                    FindInPageBar(
                        query = findQuery,
                        currentMatch = tabState.findCurrentIndex,
                        totalMatches = tabState.findMatchCount,
                        onQueryChange = { newQuery ->
                            findQuery = newQuery
                            activeTab.findInPage(newQuery)
                        },
                        onPrevious = { activeTab.findPrevious() },
                        onNext = { activeTab.findNext() },
                        onClose = {
                            activeTab.clearFind()
                            findQuery = ""
                            showFindBar = false
                        }
                    )
                }

                Box(
                    modifier = Modifier
                        .weight(1f)
                        .fillMaxWidth()
                ) {
                    TabViewport(
                        tab = activeTab,
                        surfaceHost = surfaceHost,
                        modifier = Modifier.fillMaxSize()
                    )

                    if (activeTab == null || tabState.url.isBlank()) {
                        EmptyTabSurface(
                            jar = activeTab?.jar ?: Jar.EVERYDAY,
                            modifier = Modifier.fillMaxSize()
                        )
                    }

                    if (tabState.crashed && activeTab != null) {
                        CrashedPageOverlay(
                            onReload = { activeTab.reload() },
                            modifier = Modifier.fillMaxSize()
                        )
                    } else if (tabState.error != null && activeTab != null) {
                        PageErrorBanner(
                            message = tabState.error!!,
                            onReload = { activeTab.reload() },
                            modifier = Modifier
                                .align(Alignment.TopCenter)
                                .padding(12.dp)
                        )
                    }
                }

                if (tabState.isLoading) {
                    val reduceMotion = LocalReduceMotion.current
                    val fraction = (tabState.progress.coerceIn(5, 100)) / 100f
                    LinearProgressIndicator(
                        progress = { if (reduceMotion) 1f else fraction },
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(3.dp)
                    )
                } else {
                    HorizontalDivider()
                }

                BottomBrowserBar(
                    addressText = addressText,
                    onAddressChange = { addressText = it },
                    onAddressFocusChange = { focused -> addressFocused = focused },
                    onSubmit = {
                        focusManager.clearFocus()
                        onSubmitAddress(addressText)
                    },
                    tab = activeTab,
                    tabState = tabState,
                    tabCount = uiState.tabs.size,
                    showTabsButton = !wideLayout,
                    menuExpanded = showMenu,
                    onMenuExpandedChange = { showMenu = it },
                    onOpenSiteSheet = { showSiteSheet = true },
                    onOpenTabs = onOpenTabsScreen,
                    onOpenFind = {
                        showMenu = false
                        showFindBar = true
                    },
                    onToggleDesktop = {
                        showMenu = false
                        activeTab?.setDesktopMode(!tabState.desktopMode)
                    },
                    onOpenLeaving = {
                        showMenu = false
                        onOpenLeavingScreen()
                    },
                    onOpenSettings = {
                        showMenu = false
                        onOpenSettingsScreen()
                    },
                    onNewTab = {
                        showMenu = false
                        onNewTab(Jar.EVERYDAY)
                    },
                    onNewPrivateTab = {
                        showMenu = false
                        onNewTab(Jar.PRIVATE)
                    }
                )
            }
        }
    }

    if (showSiteSheet && activeTab != null) {
        val host = Address.extractHostOnly(tabState.url)
        val grantedForHost = if (host != null) grantedMap[host].orEmpty() else emptySet()
        SiteSheet(
            url = tabState.url,
            security = tabState.security,
            jar = activeTab.jar,
            choices = uiState.choices,
            grantedForVisit = grantedForHost,
            leavingSummary = leavingSummaryForUrl(tabState.url),
            leavingNotice = applyReport.leavingNotice,
            onForgetSite = onForgetSite,
            onOpenLeaving = onOpenLeavingScreen,
            onDismiss = { showSiteSheet = false }
        )
    }
}

@Composable
private fun TabViewport(
    tab: EngineTab?,
    surfaceHost: TabSurfaceHost,
    modifier: Modifier = Modifier
) {
    val hostViewRef = remember { mutableStateOf<android.view.View?>(null) }

    DisposableEffect(surfaceHost) {
        onDispose {
            hostViewRef.value?.let { surfaceHost.detach(it) }
            hostViewRef.value = null
        }
    }

    AndroidView(
        factory = { context ->
            surfaceHost.createView(context).also { view ->
                hostViewRef.value = view
                surfaceHost.attach(view, tab)
            }
        },
        update = { view ->
            hostViewRef.value = view
            surfaceHost.attach(view, tab)
        },
        modifier = modifier
    )
}

@Composable
private fun EmptyTabSurface(
    jar: Jar,
    modifier: Modifier = Modifier
) {
    Surface(
        modifier = modifier,
        color = MaterialTheme.colorScheme.background
    ) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(24.dp),
            verticalArrangement = Arrangement.Center,
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Icon(
                imageVector = if (jar.isPrivate) Icons.Filled.Shield else Icons.Filled.Public,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.primary,
                modifier = Modifier.size(44.dp)
            )
            Spacer(modifier = Modifier.height(14.dp))
            Text(
                text = if (jar.isPrivate) "Private tab" else "Ready to browse",
                style = MaterialTheme.typography.headlineSmall
            )
            Spacer(modifier = Modifier.height(6.dp))
            Text(
                text = if (jar.isPrivate) {
                    "Nothing from this tab is written to What left the phone."
                } else {
                    "Cookie jar: ${jar.name}. Type an address or search below."
                },
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

@Composable
private fun CrashedPageOverlay(
    onReload: () -> Unit,
    modifier: Modifier = Modifier
) {
    Surface(
        modifier = modifier,
        color = MaterialTheme.colorScheme.background
    ) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(24.dp),
            verticalArrangement = Arrangement.Center,
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Icon(
                imageVector = Icons.Filled.Warning,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.error,
                modifier = Modifier.size(40.dp)
            )
            Spacer(modifier = Modifier.height(12.dp))
            Text(
                text = "This page stopped. Open it again?",
                style = MaterialTheme.typography.titleMedium
            )
            Spacer(modifier = Modifier.height(16.dp))
            Button(
                onClick = onReload,
                modifier = Modifier.heightIn(min = 48.dp)
            ) {
                Text("Open it again")
            }
        }
    }
}

@Composable
private fun PageErrorBanner(
    message: String,
    onReload: () -> Unit,
    modifier: Modifier = Modifier
) {
    Card(
        modifier = modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 14.dp, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
            Text(
                text = message,
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onErrorContainer,
                modifier = Modifier.weight(1f)
            )
            Spacer(modifier = Modifier.width(8.dp))
            TextButton(
                onClick = onReload,
                modifier = Modifier.heightIn(min = 48.dp)
            ) {
                Text("Try again")
            }
        }
    }
}

@Composable
private fun StatusBanner(
    message: String,
    onDismiss: () -> Unit
) {
    Surface(
        color = MaterialTheme.colorScheme.secondaryContainer,
        modifier = Modifier.fillMaxWidth()
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 14.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
            Text(
                text = message,
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSecondaryContainer,
                modifier = Modifier.weight(1f)
            )
            IconButton(
                onClick = onDismiss,
                modifier = Modifier.size(48.dp)
            ) {
                Icon(Icons.Filled.Close, contentDescription = "Dismiss notice")
            }
        }
    }
}

@Composable
private fun FindInPageBar(
    query: String,
    currentMatch: Int,
    totalMatches: Int,
    onQueryChange: (String) -> Unit,
    onPrevious: () -> Unit,
    onNext: () -> Unit,
    onClose: () -> Unit
) {
    Surface(
        color = MaterialTheme.colorScheme.surface,
        tonalElevation = 2.dp,
        modifier = Modifier.fillMaxWidth()
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 8.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            OutlinedTextField(
                value = query,
                onValueChange = onQueryChange,
                placeholder = { Text("Find in page") },
                singleLine = true,
                modifier = Modifier.weight(1f)
            )
            Spacer(modifier = Modifier.width(6.dp))
            Text(
                text = if (totalMatches > 0) "$currentMatch/$totalMatches" else "0/0",
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            IconButton(
                onClick = onPrevious,
                modifier = Modifier.size(48.dp)
            ) {
                Icon(Icons.Filled.KeyboardArrowUp, contentDescription = "Previous match")
            }
            IconButton(
                onClick = onNext,
                modifier = Modifier.size(48.dp)
            ) {
                Icon(Icons.Filled.KeyboardArrowDown, contentDescription = "Next match")
            }
            IconButton(
                onClick = onClose,
                modifier = Modifier.size(48.dp)
            ) {
                Icon(Icons.Filled.Close, contentDescription = "Close find in page")
            }
        }
    }
}

@Composable
private fun BottomBrowserBar(
    addressText: String,
    onAddressChange: (String) -> Unit,
    onAddressFocusChange: (Boolean) -> Unit,
    onSubmit: () -> Unit,
    tab: EngineTab?,
    tabState: TabState,
    tabCount: Int,
    showTabsButton: Boolean,
    menuExpanded: Boolean,
    onMenuExpandedChange: (Boolean) -> Unit,
    onOpenSiteSheet: () -> Unit,
    onOpenTabs: () -> Unit,
    onOpenFind: () -> Unit,
    onToggleDesktop: () -> Unit,
    onOpenLeaving: () -> Unit,
    onOpenSettings: () -> Unit,
    onNewTab: () -> Unit,
    onNewPrivateTab: () -> Unit
) {
    Surface(
        color = MaterialTheme.colorScheme.surface,
        tonalElevation = 3.dp,
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 8.dp, vertical = 6.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                val (lockIcon, lockDesc, lockTint) = when (tabState.security) {
                    SecurityState.SECURE -> Triple(
                        Icons.Filled.Lock,
                        "Site controls. Connection is encrypted.",
                        MaterialTheme.colorScheme.primary
                    )
                    SecurityState.INSECURE -> Triple(
                        Icons.Filled.LockOpen,
                        "Site controls. Connection is not encrypted.",
                        MaterialTheme.colorScheme.error
                    )
                    SecurityState.LOCAL -> Triple(
                        Icons.Filled.Public,
                        "Site controls. Local address.",
                        MaterialTheme.colorScheme.secondary
                    )
                    SecurityState.NONE -> Triple(
                        Icons.Filled.Shield,
                        "Site controls. No page loaded.",
                        MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }

                IconButton(
                    onClick = onOpenSiteSheet,
                    modifier = Modifier.size(48.dp)
                ) {
                    Icon(
                        imageVector = lockIcon,
                        contentDescription = lockDesc,
                        tint = lockTint
                    )
                }

                OutlinedTextField(
                    value = addressText,
                    onValueChange = onAddressChange,
                    placeholder = { Text("Search or enter address", maxLines = 1, overflow = TextOverflow.Ellipsis) },
                    singleLine = true,
                    shape = RoundedCornerShape(24.dp),
                    keyboardOptions = KeyboardOptions(
                        keyboardType = KeyboardType.Uri,
                        imeAction = ImeAction.Go
                    ),
                    keyboardActions = KeyboardActions(
                        onGo = { onSubmit() }
                    ),
                    modifier = Modifier
                        .weight(1f)
                        .heightIn(min = 52.dp)
                        .onFocusChanged { onAddressFocusChange(it.isFocused) }
                )

                IconButton(
                    onClick = {
                        if (tabState.isLoading) tab?.stop() else tab?.reload()
                    },
                    modifier = Modifier.size(48.dp)
                ) {
                    Icon(
                        imageVector = if (tabState.isLoading) Icons.Filled.Close else Icons.Filled.Refresh,
                        contentDescription = if (tabState.isLoading) "Stop loading" else "Reload page"
                    )
                }
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                IconButton(
                    onClick = { tab?.goBack() },
                    enabled = tabState.canGoBack,
                    modifier = Modifier.size(48.dp)
                ) {
                    Icon(
                        imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                        contentDescription = "Go back"
                    )
                }

                IconButton(
                    onClick = { tab?.goForward() },
                    enabled = tabState.canGoForward,
                    modifier = Modifier.size(48.dp)
                ) {
                    Icon(
                        imageVector = Icons.AutoMirrored.Filled.ArrowForward,
                        contentDescription = "Go forward"
                    )
                }

                if (tab != null) {
                    Text(
                        text = tab.jar.name,
                        style = MaterialTheme.typography.labelMedium,
                        color = if (tab.jar.isPrivate) {
                            MaterialTheme.colorScheme.primary
                        } else {
                            MaterialTheme.colorScheme.onSurfaceVariant
                        },
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier
                            .clip(RoundedCornerShape(12.dp))
                            .clickable(onClick = onOpenSiteSheet)
                            .padding(horizontal = 10.dp, vertical = 12.dp)
                            .semantics {
                                contentDescription = "Current cookie jar: ${tab.jar.name}"
                            }
                    )
                }

                if (showTabsButton) {
                    OutlinedButton(
                        onClick = onOpenTabs,
                        modifier = Modifier
                            .heightIn(min = 48.dp)
                            .semantics { contentDescription = "Tabs, $tabCount open" }
                    ) {
                        Text("$tabCount")
                    }
                }

                Box {
                    IconButton(
                        onClick = { onMenuExpandedChange(true) },
                        modifier = Modifier.size(48.dp)
                    ) {
                        Icon(
                            imageVector = Icons.Filled.MoreVert,
                            contentDescription = "Browser menu"
                        )
                    }

                    DropdownMenu(
                        expanded = menuExpanded,
                        onDismissRequest = { onMenuExpandedChange(false) }
                    ) {
                        DropdownMenuItem(
                            text = { Text("New tab") },
                            onClick = onNewTab
                        )
                        DropdownMenuItem(
                            text = { Text("New private tab") },
                            onClick = onNewPrivateTab
                        )
                        HorizontalDivider()
                        DropdownMenuItem(
                            text = { Text("Find in page") },
                            leadingIcon = { Icon(Icons.Filled.FindInPage, contentDescription = null) },
                            onClick = onOpenFind
                        )
                        DropdownMenuItem(
                            text = {
                                Text(if (tabState.desktopMode) "Use mobile version" else "Use desktop version")
                            },
                            leadingIcon = { Icon(Icons.Filled.Computer, contentDescription = null) },
                            onClick = onToggleDesktop
                        )
                        HorizontalDivider()
                        DropdownMenuItem(
                            text = { Text("What left the phone") },
                            leadingIcon = { Icon(Icons.Filled.Shield, contentDescription = null) },
                            onClick = onOpenLeaving
                        )
                        DropdownMenuItem(
                            text = { Text("Settings") },
                            leadingIcon = { Icon(Icons.Filled.Settings, contentDescription = null) },
                            onClick = onOpenSettings
                        )
                    }
                }
            }
        }
    }
}
