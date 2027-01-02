package local.universal.builder

import android.content.Context
import android.view.View
import java.io.File
import local.universal.builder.core.BrowserEngine
import local.universal.builder.core.ChoicesStore
import local.universal.builder.core.EngineTab
import local.universal.builder.core.JarCatalog
import local.universal.builder.core.ViewRegistry
import local.universal.builder.engine.gecko.GeckoEngine
import local.universal.builder.engine.gecko.GeckoSurfaceAdapter

data class PendingDownload(
    val url: String,
    val fileName: String,
    val mimeType: String
)

interface TabSurfaceHost {
    fun createView(context: Context): View
    fun attach(view: View, tab: EngineTab?)
    fun detach(view: View)
}

class AppParts(context: Context) {
    private val appContext = context.applicationContext

    @Volatile
    private var permissionBridge: ((Array<String>, (Boolean) -> Unit) -> Unit)? = null

    @Volatile
    private var downloadBridge: ((PendingDownload) -> Unit)? = null

    val choicesStore: ChoicesStore = ChoicesStore(
        File(appContext.filesDir, "choices.json").toPath()
    )

    val jarCatalog: JarCatalog = JarCatalog()

    val viewRegistry: ViewRegistry = ViewRegistry()

    val engine: BrowserEngine = GeckoEngine(
        context = appContext,
        androidPermissionRequester = { permissions, callback ->
            val handler = permissionBridge
            if (handler != null) {
                handler(permissions, callback)
            } else {
                callback(false)
            }
        },
        onDownloadApproved = { url, fileName, mimeType ->
            downloadBridge?.invoke(PendingDownload(url, fileName, mimeType))
        }
    )

    private val geckoSurfaceAdapter = GeckoSurfaceAdapter()

    val surfaceHost: TabSurfaceHost = object : TabSurfaceHost {
        override fun createView(context: Context): View = geckoSurfaceAdapter.createView(context)
        override fun attach(view: View, tab: EngineTab?) = geckoSurfaceAdapter.attach(view, tab)
        override fun detach(view: View) = geckoSurfaceAdapter.detach(view)
    }

    val controller: BrowserController = BrowserController(
        engine = engine,
        choicesStore = choicesStore,
        jarCatalog = jarCatalog,
        viewRegistry = viewRegistry
    )

    fun attachActivityBridges(
        requestPermissions: (Array<String>, (Boolean) -> Unit) -> Unit,
        requestDownloadSave: (PendingDownload) -> Unit
    ) {
        permissionBridge = requestPermissions
        downloadBridge = requestDownloadSave
    }

    fun detachActivityBridges() {
        permissionBridge = null
        downloadBridge = null
    }
}
