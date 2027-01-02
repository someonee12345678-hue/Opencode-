package local.universal.builder.engine.gecko

import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException
import kotlinx.coroutines.suspendCancellableCoroutine
import org.mozilla.geckoview.GeckoResult

internal suspend fun <T> GeckoResult<T>.await(): T? = suspendCancellableCoroutine { cont ->
    this.accept(
        { value ->
            if (cont.isActive) {
                cont.resume(value)
            }
        },
        { error ->
            if (cont.isActive) {
                cont.resumeWithException(error ?: RuntimeException("GeckoView operation failed."))
            }
        }
    )
}
