package local.universal.builder.engine.gecko

import android.content.Context
import android.view.View
import local.universal.builder.core.EngineTab
import org.mozilla.geckoview.GeckoView

class GeckoSurfaceAdapter {

    fun createView(context: Context): View {
        return GeckoView(context)
    }

    fun attach(view: View, tab: EngineTab?) {
        val geckoView = view as? GeckoView ?: return
        val geckoTab = tab as? GeckoTab
        val targetSession = geckoTab?.session
        if (geckoView.session !== targetSession) {
            geckoView.releaseSession()
            if (targetSession != null) {
                geckoView.setSession(targetSession)
            }
        }
    }

    fun detach(view: View) {
        val geckoView = view as? GeckoView ?: return
        geckoView.releaseSession()
    }
}
