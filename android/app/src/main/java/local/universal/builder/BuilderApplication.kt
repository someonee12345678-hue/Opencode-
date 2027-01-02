package local.universal.builder

import android.app.Application

class BuilderApplication : Application() {
    lateinit var parts: AppParts
        private set

    override fun onCreate() {
        super.onCreate()
        parts = AppParts(this)
    }
}
