package local.universal.builder.engine.gecko

import android.Manifest
import android.content.Context
import java.io.InputStream
import java.util.UUID
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import local.universal.builder.core.Address
import local.universal.builder.core.Choices
import local.universal.builder.core.EngineTab
import local.universal.builder.core.Jar
import local.universal.builder.core.LeavingKind
import local.universal.builder.core.LeavingLog
import local.universal.builder.core.PageAsks
import local.universal.builder.core.PermissionPolicy
import local.universal.builder.core.SecurityState
import local.universal.builder.core.SitePermission
import local.universal.builder.core.TabState
import org.mozilla.geckoview.AllowOrDeny
import org.mozilla.geckoview.ContentBlocking
import org.mozilla.geckoview.GeckoResult
import org.mozilla.geckoview.GeckoRuntime
import org.mozilla.geckoview.GeckoSession
import org.mozilla.geckoview.GeckoSessionSettings
import org.mozilla.geckoview.WebRequestError
import org.mozilla.geckoview.WebResponse

class GeckoTab internal constructor(
    private val context: Context,
    override val id: String,
    override val jar: Jar,
    private val runtime: GeckoRuntime,
    private val leaving: LeavingLog,
    private val choicesProvider: () -> Choices?,
    private val androidPermissionRequester: (Array<String>, (Boolean) -> Unit) -> Unit,
    private val onDownloadApproved: (fileName: String, mimeType: String, body: InputStream) -> Unit,
    private val onPageWantsTab: (Jar) -> GeckoTab,
    private val onClosed: (GeckoTab) -> Unit,
    openNow: Boolean
) : EngineTab {

    internal val session: GeckoSession

    private val _state = MutableStateFlow(TabState())
    override val state: StateFlow<TabState> = _state.asStateFlow()

    private val _pendingAsk = MutableStateFlow<PageAsks?>(null)
    override val pendingAsk: StateFlow<PageAsks?> = _pendingAsk.asStateFlow()

    private val _grantedVisitPermissions =
        MutableStateFlow<Map<String, Set<SitePermission>>>(emptyMap())
    override val grantedVisitPermissions: StateFlow<Map<String, Set<SitePermission>>> =
        _grantedVisitPermissions.asStateFlow()

    private var lastFindQuery: String = ""
    private var lastHost: String? = null
    private var closed: Boolean = false
    private var failedUrl: String? = null
    private val answeredPermissions =
        mutableListOf<Pair<String, GeckoSession.PermissionDelegate.ContentPermission>>()

    init {
        val settingsBuilder = GeckoSessionSettings.Builder()
            .usePrivateMode(jar.isPrivate)
            .useTrackingProtection(true)
            .allowJavascript(true)

        jar.contextId?.let { ctxId ->
            settingsBuilder.contextId(ctxId)
        }

        session = GeckoSession(settingsBuilder.build())
        wireDelegates()
        // A tab that a page asked for is opened by the engine itself.
        if (openNow) session.open(runtime)
    }

    override fun load(url: String) {
        if (closed) return
        val choices = choicesProvider()
        if (choices == null || !choices.canGoOnline) {
            _state.update {
                it.copy(error = "Finish setup before opening any web page.")
            }
            return
        }
        _state.update { it.copy(crashed = false, error = null) }
        if (!session.isOpen) session.open(runtime)
        session.loadUri(url)
    }

    override fun stop() {
        if (closed) return
        session.stop()
        _state.update { it.copy(isLoading = false) }
    }

    override fun reload() {
        if (closed) return
        val currentUrl = _state.value.url
        val failed = failedUrl
        if (failed != null) {
            load(failed)
        } else if (_state.value.crashed && currentUrl.isNotEmpty()) {
            if (!session.isOpen) session.open(runtime)
            _state.update { it.copy(crashed = false, error = null) }
            session.loadUri(currentUrl)
        } else {
            _state.update { it.copy(crashed = false, error = null) }
            session.reload()
        }
    }

    override fun goBack() {
        if (closed) return
        session.goBack()
    }

    override fun goForward() {
        if (closed) return
        session.goForward()
    }

    override fun findInPage(query: String) {
        if (closed) return
        lastFindQuery = query
        if (query.isEmpty()) {
            clearFind()
            return
        }
        session.finder.find(query, 0).accept { result ->
            _state.update {
                it.copy(
                    findMatchCount = result?.total ?: 0,
                    findCurrentIndex = result?.current ?: 0
                )
            }
        }
    }

    override fun findNext() {
        if (closed || lastFindQuery.isEmpty()) return
        session.finder.find(lastFindQuery, 0).accept { result ->
            _state.update {
                it.copy(
                    findMatchCount = result?.total ?: 0,
                    findCurrentIndex = result?.current ?: 0
                )
            }
        }
    }

    override fun findPrevious() {
        if (closed || lastFindQuery.isEmpty()) return
        session.finder.find(lastFindQuery, GeckoSession.FINDER_FIND_BACKWARDS).accept { result ->
            _state.update {
                it.copy(
                    findMatchCount = result?.total ?: 0,
                    findCurrentIndex = result?.current ?: 0
                )
            }
        }
    }

    override fun clearFind() {
        if (closed) return
        lastFindQuery = ""
        session.finder.clear()
        _state.update { it.copy(findMatchCount = 0, findCurrentIndex = 0) }
    }

    override fun setDesktopMode(enabled: Boolean) {
        if (closed) return
        session.settings.userAgentMode = if (enabled) {
            GeckoSessionSettings.USER_AGENT_MODE_DESKTOP
        } else {
            GeckoSessionSettings.USER_AGENT_MODE_MOBILE
        }
        session.settings.viewportMode = if (enabled) {
            GeckoSessionSettings.VIEWPORT_MODE_DESKTOP
        } else {
            GeckoSessionSettings.VIEWPORT_MODE_MOBILE
        }
        _state.update { it.copy(desktopMode = enabled) }
        if (_state.value.url.isNotEmpty()) {
            session.reload()
        }
    }

    override fun clearVisitPermissions(siteHost: String) {
        val cleanHost = Address.extractHostOnly(siteHost) ?: siteHost
        _grantedVisitPermissions.update { current ->
            current - cleanHost
        }
        resetEngineAnswers { it == cleanHost }
    }

    /** The engine remembers an answer for good unless told otherwise, and ours are for one visit only. */
    private fun resetEngineAnswers(which: (String) -> Boolean) {
        val done = answeredPermissions.filter { which(it.first) }
        answeredPermissions.removeAll(done)
        done.forEach { (_, perm) ->
            runtime.storageController.setPermission(
                perm,
                GeckoSession.PermissionDelegate.ContentPermission.VALUE_PROMPT
            )
        }
    }

    override fun close() {
        if (closed) return
        closed = true
        resetEngineAnswers { true }
        _pendingAsk.value?.dismiss()
        _pendingAsk.value = null
        _grantedVisitPermissions.value = emptyMap()
        session.close()
        onClosed(this)
    }

    private fun presentAsk(ask: PageAsks) {
        _pendingAsk.value?.dismiss()
        _pendingAsk.value = ask
    }

    private fun clearAsk(id: String) {
        _pendingAsk.update { current ->
            if (current?.id == id) null else current
        }
    }

    private fun wireDelegates() {
        session.promptDelegate = GeckoPromptBridge(
            context = context,
            currentUrlProvider = { _state.value.url },
            presentAsk = ::presentAsk,
            clearAsk = ::clearAsk
        )

        session.navigationDelegate = object : GeckoSession.NavigationDelegate {
            override fun onLocationChange(
                session: GeckoSession,
                url: String?,
                perms: MutableList<GeckoSession.PermissionDelegate.ContentPermission>,
                hasUserGesture: Boolean
            ) {
                val safeUrl = url.orEmpty().takeUnless { it == "about:blank" }.orEmpty()
                val newHost = Address.extractHostOnly(safeUrl)
                if (lastHost != null && newHost != null && !lastHost.equals(newHost, ignoreCase = true)) {
                    clearVisitPermissions(lastHost!!)
                }
                lastHost = newHost

                val security = computeFallbackSecurity(safeUrl)
                _state.update { current ->
                    current.copy(
                        url = safeUrl,
                        security = if (current.security == SecurityState.NONE) security else current.security
                    )
                }

                if (safeUrl.startsWith("http://") || safeUrl.startsWith("https://")) {
                    leaving.record(
                        siteUrlOrHost = safeUrl,
                        contactedUrlOrHost = safeUrl,
                        kind = LeavingKind.PAGE,
                        allowed = true,
                        reason = "Page opened",
                        isPrivate = jar.isPrivate
                    )
                }
            }

            override fun onNewSession(session: GeckoSession, uri: String): GeckoResult<GeckoSession>? {
                if (closed || choicesProvider()?.canGoOnline != true) return null
                return GeckoResult.fromValue(onPageWantsTab(jar).session)
            }

            override fun onCanGoBack(session: GeckoSession, canGoBack: Boolean) {
                _state.update { it.copy(canGoBack = canGoBack) }
            }

            override fun onCanGoForward(session: GeckoSession, canGoForward: Boolean) {
                _state.update { it.copy(canGoForward = canGoForward) }
            }

            override fun onLoadRequest(
                session: GeckoSession,
                request: GeckoSession.NavigationDelegate.LoadRequest
            ): GeckoResult<AllowOrDeny> {
                val choices = choicesProvider()
                if (choices == null || !choices.canGoOnline) {
                    return GeckoResult.fromValue(AllowOrDeny.DENY)
                }
                val uri = request.uri.lowercase()
                val allowedScheme = uri.startsWith("https://") ||
                    uri.startsWith("http://") ||
                    uri == "about:blank"
                return if (allowedScheme) {
                    GeckoResult.fromValue(AllowOrDeny.ALLOW)
                } else {
                    GeckoResult.fromValue(AllowOrDeny.DENY)
                }
            }

            override fun onLoadError(
                session: GeckoSession,
                uri: String?,
                error: WebRequestError
            ): GeckoResult<String>? {
                val plainMessage = plainErrorMessage(error)
                failedUrl = uri
                _state.update {
                    it.copy(
                        url = uri ?: it.url,
                        security = SecurityState.NONE,
                        isLoading = false,
                        progress = 0,
                        error = plainMessage
                    )
                }
                return null
            }
        }

        session.progressDelegate = object : GeckoSession.ProgressDelegate {
            override fun onPageStart(session: GeckoSession, url: String) {
                failedUrl = null
                _state.update {
                    it.copy(
                        url = if (url == "about:blank") it.url else url,
                        security = SecurityState.NONE,
                        isLoading = true,
                        progress = 5,
                        crashed = false,
                        error = null
                    )
                }
            }

            override fun onPageStop(session: GeckoSession, success: Boolean) {
                _state.update {
                    it.copy(
                        isLoading = false,
                        progress = if (success) 100 else 0
                    )
                }
            }

            override fun onProgressChange(session: GeckoSession, progress: Int) {
                _state.update {
                    it.copy(
                        progress = progress.coerceIn(0, 100),
                        isLoading = progress in 1..99
                    )
                }
            }

            override fun onSecurityChange(
                session: GeckoSession,
                securityInfo: GeckoSession.ProgressDelegate.SecurityInformation
            ) {
                val url = _state.value.url
                val mapped = when {
                    url.isBlank() -> SecurityState.NONE
                    Address.isLocalAddress(url) && !securityInfo.isSecure -> SecurityState.LOCAL
                    securityInfo.isSecure && !securityInfo.isException -> SecurityState.SECURE
                    else -> SecurityState.INSECURE
                }
                _state.update { it.copy(security = mapped) }
            }
        }

        session.contentDelegate = object : GeckoSession.ContentDelegate {
            override fun onTitleChange(session: GeckoSession, title: String?) {
                _state.update { it.copy(title = title.orEmpty()) }
            }

            override fun onCrash(session: GeckoSession) {
                _pendingAsk.value?.dismiss()
                _pendingAsk.value = null
                _state.update {
                    it.copy(
                        isLoading = false,
                        crashed = true,
                        error = "This page stopped. Open it again?"
                    )
                }
            }

            override fun onKill(session: GeckoSession) {
                _pendingAsk.value?.dismiss()
                _pendingAsk.value = null
                _state.update {
                    it.copy(
                        isLoading = false,
                        crashed = true,
                        error = "This page stopped. Open it again?"
                    )
                }
            }

            override fun onExternalResponse(session: GeckoSession, response: WebResponse) {
                val url = response.uri
                val host = Address.extractHostOnly(url) ?: Address.extractHostOnly(_state.value.url) ?: "this site"
                fun header(name: String) =
                    response.headers.entries.firstOrNull { it.key.equals(name, ignoreCase = true) }?.value
                val contentDisposition = header("Content-Disposition")
                val mimeType = header("Content-Type") ?: "application/octet-stream"
                val contentLength = header("Content-Length")?.toLongOrNull() ?: -1L
                val fileName = guessFileName(url, contentDisposition)

                val id = "download-${UUID.randomUUID()}"
                val ask = PageAsks.DownloadAsk(
                    id = id,
                    siteHost = host,
                    url = url,
                    fileName = fileName,
                    mimeType = mimeType.substringBefore(';').trim(),
                    contentLength = contentLength
                ) { save ->
                    clearAsk(id)
                    // The engine's own stream keeps the sign-in, the jar and the DNS choice.
                    val body = response.body
                    if (save && body != null) {
                        onDownloadApproved(fileName, mimeType.substringBefore(';').trim(), body)
                    } else {
                        body?.close()
                        if (save) _state.update { it.copy(error = "That file could not be read.") }
                    }
                }
                presentAsk(ask)
            }
        }

        session.contentBlockingDelegate = object : ContentBlocking.Delegate {
            override fun onContentLoaded(session: GeckoSession, event: ContentBlocking.BlockEvent) {
                if (event.antiTrackingCategory == 0) return
                leaving.record(
                    siteUrlOrHost = _state.value.url,
                    contactedUrlOrHost = event.uri,
                    kind = LeavingKind.SCRIPT,
                    allowed = true,
                    reason = "Tracker allowed",
                    isPrivate = jar.isPrivate
                )
            }

            override fun onContentBlocked(
                session: GeckoSession,
                event: ContentBlocking.BlockEvent
            ) {
                val siteUrl = _state.value.url
                val reason = describeBlockingReason(event)
                leaving.record(
                    siteUrlOrHost = siteUrl,
                    contactedUrlOrHost = event.uri,
                    kind = LeavingKind.SCRIPT,
                    allowed = false,
                    reason = reason,
                    isPrivate = jar.isPrivate
                )
            }
        }

        session.permissionDelegate = object : GeckoSession.PermissionDelegate {
            override fun onAndroidPermissionsRequest(
                session: GeckoSession,
                permissions: Array<out String>?,
                callback: GeckoSession.PermissionDelegate.Callback
            ) {
                val requested = permissions?.map { it }?.toTypedArray() ?: emptyArray()
                if (requested.isEmpty()) {
                    callback.reject()
                    return
                }

                val mapped = requested.map(::mapAndroidPermission).distinct()
                for (perm in mapped) {
                    if (policyFor(perm) == PermissionPolicy.NEVER) {
                        callback.reject()
                        return
                    }
                }

                val host = Address.extractHostOnly(_state.value.url) ?: "this site"
                val alreadyGranted = _grantedVisitPermissions.value[host].orEmpty()
                val needsPrompt = mapped.filter { it !in alreadyGranted }

                if (needsPrompt.isEmpty()) {
                    androidPermissionRequester(requested) { osGranted ->
                        if (osGranted) callback.grant() else callback.reject()
                    }
                    return
                }

                val primary = needsPrompt.first()
                val labelList = needsPrompt.joinToString(" and ") { it.label.lowercase() }
                val id = "perm-os-${UUID.randomUUID()}"
                val ask = PageAsks.PermissionAsk(
                    id = id,
                    siteHost = host,
                    permission = primary,
                    message = "$host wants to use your $labelList for this visit only."
                ) { allowedInApp ->
                    clearAsk(id)
                    if (!allowedInApp) {
                        callback.reject()
                    } else {
                        recordVisitGrants(host, needsPrompt)
                        androidPermissionRequester(requested) { osGranted ->
                            if (osGranted) callback.grant() else callback.reject()
                        }
                    }
                }
                presentAsk(ask)
            }

            override fun onContentPermissionRequest(
                session: GeckoSession,
                perm: GeckoSession.PermissionDelegate.ContentPermission
            ): GeckoResult<Int> {
                when (perm.permission) {
                    GeckoSession.PermissionDelegate.PERMISSION_AUTOPLAY_INAUDIBLE ->
                        return GeckoResult.fromValue(GeckoSession.PermissionDelegate.ContentPermission.VALUE_ALLOW)
                    GeckoSession.PermissionDelegate.PERMISSION_AUTOPLAY_AUDIBLE,
                    GeckoSession.PermissionDelegate.PERMISSION_TRACKING,
                    GeckoSession.PermissionDelegate.PERMISSION_XR,
                    // This version can't show a site's notifications, so it doesn't pretend to allow them.
                    GeckoSession.PermissionDelegate.PERMISSION_DESKTOP_NOTIFICATION ->
                        return GeckoResult.fromValue(GeckoSession.PermissionDelegate.ContentPermission.VALUE_DENY)
                }
                val sitePerm = mapContentPermission(perm.permission)
                if (policyFor(sitePerm) == PermissionPolicy.NEVER) {
                    return GeckoResult.fromValue(GeckoSession.PermissionDelegate.ContentPermission.VALUE_DENY)
                }

                val host = Address.extractHostOnly(perm.uri)
                    ?: Address.extractHostOnly(_state.value.url)
                    ?: "this site"

                val alreadyGranted = _grantedVisitPermissions.value[host].orEmpty()
                if (sitePerm in alreadyGranted) {
                    return GeckoResult.fromValue(GeckoSession.PermissionDelegate.ContentPermission.VALUE_ALLOW)
                }

                val result = GeckoResult<Int>()
                val id = "perm-content-${UUID.randomUUID()}"
                val ask = PageAsks.PermissionAsk(
                    id = id,
                    siteHost = host,
                    permission = sitePerm,
                    message = "$host wants ${sitePerm.label.lowercase()} access for this visit only."
                ) { allow ->
                    clearAsk(id)
                    answeredPermissions += host to perm
                    if (allow) {
                        recordVisitGrants(host, listOf(sitePerm))
                        result.complete(GeckoSession.PermissionDelegate.ContentPermission.VALUE_ALLOW)
                    } else {
                        result.complete(GeckoSession.PermissionDelegate.ContentPermission.VALUE_DENY)
                    }
                }
                presentAsk(ask)
                return result
            }

            override fun onMediaPermissionRequest(
                session: GeckoSession,
                uri: String,
                video: Array<out GeckoSession.PermissionDelegate.MediaSource>?,
                audio: Array<out GeckoSession.PermissionDelegate.MediaSource>?,
                callback: GeckoSession.PermissionDelegate.MediaCallback
            ) {
                val wantsCamera = !video.isNullOrEmpty()
                val wantsMic = !audio.isNullOrEmpty()
                if (!wantsCamera && !wantsMic) {
                    callback.reject()
                    return
                }
                if (wantsCamera && policyFor(SitePermission.CAMERA) == PermissionPolicy.NEVER) {
                    callback.reject()
                    return
                }
                if (wantsMic && policyFor(SitePermission.MICROPHONE) == PermissionPolicy.NEVER) {
                    callback.reject()
                    return
                }

                val host = Address.extractHostOnly(uri)
                    ?: Address.extractHostOnly(_state.value.url)
                    ?: "this site"
                val requestedPerms = buildList {
                    if (wantsCamera) add(SitePermission.CAMERA)
                    if (wantsMic) add(SitePermission.MICROPHONE)
                }
                val alreadyGranted = _grantedVisitPermissions.value[host].orEmpty()
                if (requestedPerms.all { it in alreadyGranted }) {
                    callback.grant(video?.firstOrNull(), audio?.firstOrNull())
                    return
                }

                val label = requestedPerms.joinToString(" and ") { it.label.lowercase() }
                val id = "perm-media-${UUID.randomUUID()}"
                val ask = PageAsks.PermissionAsk(
                    id = id,
                    siteHost = host,
                    permission = requestedPerms.first(),
                    message = "$host wants to use your $label for this visit only."
                ) { allow ->
                    clearAsk(id)
                    if (allow) {
                        recordVisitGrants(host, requestedPerms)
                        callback.grant(video?.firstOrNull(), audio?.firstOrNull())
                    } else {
                        callback.reject()
                    }
                }
                presentAsk(ask)
            }
        }
    }

    private fun recordVisitGrants(host: String, permissions: List<SitePermission>) {
        _grantedVisitPermissions.update { current ->
            val updated = current[host].orEmpty() + permissions
            current + (host to updated)
        }
    }

    private fun policyFor(permission: SitePermission): PermissionPolicy {
        val choices = choicesProvider() ?: return PermissionPolicy.NEVER
        return when (permission) {
            SitePermission.CAMERA -> choices.camera ?: PermissionPolicy.NEVER
            SitePermission.MICROPHONE -> choices.microphone ?: PermissionPolicy.NEVER
            SitePermission.LOCATION -> choices.location ?: PermissionPolicy.NEVER
            SitePermission.NOTIFICATIONS -> choices.notifications ?: PermissionPolicy.NEVER
            SitePermission.MEDIA_PLAYBACK,
            SitePermission.STORAGE_ACCESS,
            SitePermission.LOCAL_NETWORK,
            SitePermission.OTHER -> PermissionPolicy.ASK_EACH_TIME
        }
    }

    private fun mapAndroidPermission(androidPerm: String): SitePermission {
        return when (androidPerm) {
            Manifest.permission.CAMERA -> SitePermission.CAMERA
            Manifest.permission.RECORD_AUDIO -> SitePermission.MICROPHONE
            Manifest.permission.ACCESS_FINE_LOCATION,
            Manifest.permission.ACCESS_COARSE_LOCATION -> SitePermission.LOCATION
            Manifest.permission.POST_NOTIFICATIONS -> SitePermission.NOTIFICATIONS
            else -> SitePermission.OTHER
        }
    }

    private fun mapContentPermission(permission: Int): SitePermission {
        return when (permission) {
            GeckoSession.PermissionDelegate.PERMISSION_GEOLOCATION -> SitePermission.LOCATION
            GeckoSession.PermissionDelegate.PERMISSION_DESKTOP_NOTIFICATION -> SitePermission.NOTIFICATIONS
            GeckoSession.PermissionDelegate.PERMISSION_MEDIA_KEY_SYSTEM_ACCESS -> SitePermission.MEDIA_PLAYBACK
            GeckoSession.PermissionDelegate.PERMISSION_STORAGE_ACCESS -> SitePermission.STORAGE_ACCESS
            GeckoSession.PermissionDelegate.PERMISSION_LOCAL_DEVICE_ACCESS,
            GeckoSession.PermissionDelegate.PERMISSION_LOCAL_NETWORK_ACCESS -> SitePermission.LOCAL_NETWORK
            else -> SitePermission.OTHER
        }
    }

    private fun describeBlockingReason(event: ContentBlocking.BlockEvent): String {
        val anti = event.antiTrackingCategory
        val sb = event.safeBrowsingCategory
        return when {
            sb != 0 -> "Dangerous site blocked"
            (anti and ContentBlocking.AntiTracking.FINGERPRINTING) != 0 -> "Fingerprinter blocked"
            (anti and ContentBlocking.AntiTracking.CRYPTOMINING) != 0 -> "Cryptominer blocked"
            (anti and ContentBlocking.AntiTracking.SOCIAL) != 0 -> "Social tracker blocked"
            (anti and ContentBlocking.AntiTracking.AD) != 0 -> "Ad tracker blocked"
            (anti and ContentBlocking.AntiTracking.ANALYTIC) != 0 -> "Analytics tracker blocked"
            event.cookieBehaviorCategory != 0 -> "Cross-site cookie blocked"
            else -> "Tracker blocked"
        }
    }

    private fun computeFallbackSecurity(url: String): SecurityState {
        return when {
            url.isBlank() -> SecurityState.NONE
            Address.isLocalAddress(url) && url.startsWith("http://") -> SecurityState.LOCAL
            // https is not called safe until the engine has checked the certificate.
            url.startsWith("http://") -> SecurityState.INSECURE
            else -> SecurityState.NONE
        }
    }

    private fun plainErrorMessage(error: WebRequestError): String {
        return when (error.category) {
            WebRequestError.ERROR_CATEGORY_SECURITY ->
                "This connection is not safe. The site's security check failed."
            WebRequestError.ERROR_CATEGORY_NETWORK ->
                "Could not reach this site. Check your connection or the address."
            WebRequestError.ERROR_CATEGORY_SAFEBROWSING ->
                "This site was flagged as dangerous and was blocked."
            WebRequestError.ERROR_CATEGORY_URI ->
                "This web address could not be opened."
            else ->
                "This page could not be loaded."
        }
    }

    private fun guessFileName(url: String, contentDisposition: String?): String {
        if (!contentDisposition.isNullOrBlank()) {
            val match = Regex("filename\\*?=(?:UTF-8''|\"?)([^\";\\r\\n]+)", RegexOption.IGNORE_CASE)
                .find(contentDisposition)
            val extracted = match?.groupValues?.getOrNull(1)?.trim()?.trim('"')
            if (!extracted.isNullOrBlank()) {
                return extracted.replace(Regex("[/\\\\]"), "_")
            }
        }
        val pathSegment = url.substringBefore('?').substringBefore('#').substringAfterLast('/')
        return if (pathSegment.isNotBlank() && pathSegment.contains('.')) {
            pathSegment.replace(Regex("[/\\\\]"), "_")
        } else {
            "download.bin"
        }
    }
}
