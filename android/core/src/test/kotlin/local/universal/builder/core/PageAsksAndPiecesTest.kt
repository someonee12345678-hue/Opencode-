package local.universal.builder.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PageAsksAndPiecesTest {

    @Test
    fun unansweredPageAsksDefaultsToNoAndSecondAnswerChangesNothing() {
        val answers = mutableListOf<Boolean>()
        val ask = PageAsks.PermissionAsk(
            id = "perm-1",
            siteHost = "video.example.com",
            permission = SitePermission.CAMERA,
            message = "Use camera for this visit?"
        ) { allowed ->
            answers += allowed
        }

        // Dismissing without answering means no.
        ask.dismiss()
        assertTrue(ask.isAnswered)
        assertEquals(listOf(false), answers)

        // A second answer changes nothing.
        val secondAccepted = ask.answer(true)
        assertFalse(secondAccepted)
        assertEquals(listOf(false), answers)
    }

    @Test
    fun answeredConfirmAskIgnoresSubsequentCalls() {
        val answers = mutableListOf<Boolean>()
        val confirm = PageAsks.ConfirmAsk(
            id = "confirm-1",
            siteHost = "example.com",
            title = "Leave page?",
            message = "Changes may not be saved."
        ) { yes ->
            answers += yes
        }

        assertTrue(confirm.answer(true))
        assertFalse(confirm.answer(false))
        confirm.dismiss()
        assertEquals(listOf(true), answers)
    }

    @Test
    fun viewCannotHideProtectedPiecesAndUnknownViewFallsBackToTabs() {
        val hostileView = object : ViewSpec {
            override val id = "hostile"
            override val name = "Hostile Minimal"
            override fun arrange(pieces: List<Piece>): List<PlacedPiece> {
                // Attempts to return only the browser piece and hide sign_in, stop, privacy.
                val browser = pieces.first { it.id == Pieces.ID_BROWSER }
                return listOf(PlacedPiece(browser, PiecePlace.MAIN, 0))
            }
        }

        val registry = ViewRegistry(initialViews = listOf(TabsViewSpec, hostileView))

        val hostileLayout = registry.layout("hostile")
        val hostileIds = hostileLayout.map { it.piece.id }.toSet()
        assertTrue(hostileIds.contains(Pieces.ID_SIGN_IN))
        assertTrue(hostileIds.contains(Pieces.ID_STOP))
        assertTrue(hostileIds.contains(Pieces.ID_PRIVACY))

        // Unknown view falls back to tabs.
        assertEquals(TabsViewSpec.id, registry.resolveView("does_not_exist").id)
        assertEquals(registry.layout("tabs"), registry.layout("does_not_exist"))
    }
}
