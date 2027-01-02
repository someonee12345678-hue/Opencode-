package local.universal.builder

import android.app.Application

class BuilderApplication : Application() {
    lateinit var parts: AppParts
        private set

    override fun onCreate() {
        super.onCreate()
        // The engine runs pages in processes of their own, and those must not start a second app.
        if (getProcessName() != packageName) return
        parts = AppParts(this)
    }
}
