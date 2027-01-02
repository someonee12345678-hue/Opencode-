package local.universal.builder.core

enum class PiecePlace {
    MAIN,
    BAR,
    SHEET,
    SIDE,
    MENU
}

data class Piece(
    val id: String,
    val name: String,
    val iconName: String,
    val allowedPlaces: Set<PiecePlace>
)

data class PlacedPiece(
    val piece: Piece,
    val place: PiecePlace,
    val order: Int
)

interface ViewSpec {
    val id: String
    val name: String
    fun arrange(pieces: List<Piece>): List<PlacedPiece>
}

object Pieces {
    const val ID_BROWSER = "browser"
    const val ID_TABS = "tabs"
    const val ID_SITE = "site"
    const val ID_LEAVING = "leaving"
    const val ID_SETTINGS = "settings"
    const val ID_SIGN_IN = "sign_in"
    const val ID_STOP = "stop"
    const val ID_PRIVACY = "privacy"

    val PROTECTED_IDS: Set<String> = setOf(
        ID_SIGN_IN,
        ID_STOP,
        ID_PRIVACY
    )

    val all: List<Piece> = listOf(
        Piece(
            id = ID_BROWSER,
            name = "Browser",
            iconName = "public",
            allowedPlaces = setOf(PiecePlace.MAIN)
        ),
        Piece(
            id = ID_TABS,
            name = "Tabs",
            iconName = "tab",
            allowedPlaces = setOf(PiecePlace.SIDE, PiecePlace.SHEET, PiecePlace.BAR)
        ),
        Piece(
            id = ID_SITE,
            name = "Site controls",
            iconName = "lock",
            allowedPlaces = setOf(PiecePlace.SHEET, PiecePlace.BAR)
        ),
        Piece(
            id = ID_LEAVING,
            name = "What left the phone",
            iconName = "shield",
            allowedPlaces = setOf(PiecePlace.MAIN, PiecePlace.SHEET, PiecePlace.MENU)
        ),
        Piece(
            id = ID_SETTINGS,
            name = "Settings",
            iconName = "settings",
            allowedPlaces = setOf(PiecePlace.MAIN, PiecePlace.MENU)
        ),
        Piece(
            id = ID_SIGN_IN,
            name = "Sign-in jar",
            iconName = "person",
            allowedPlaces = setOf(PiecePlace.SHEET, PiecePlace.BAR, PiecePlace.MENU)
        ),
        Piece(
            id = ID_STOP,
            name = "Stop",
            iconName = "close",
            allowedPlaces = setOf(PiecePlace.BAR, PiecePlace.MENU)
        ),
        Piece(
            id = ID_PRIVACY,
            name = "Privacy",
            iconName = "verified_user",
            allowedPlaces = setOf(PiecePlace.BAR, PiecePlace.SHEET, PiecePlace.MENU)
        )
    )
}

object TabsViewSpec : ViewSpec {
    override val id: String = "tabs"
    override val name: String = "Tabs"

    override fun arrange(pieces: List<Piece>): List<PlacedPiece> {
        val preferredOrder = listOf(
            Pieces.ID_BROWSER to PiecePlace.MAIN,
            Pieces.ID_TABS to PiecePlace.SIDE,
            Pieces.ID_STOP to PiecePlace.BAR,
            Pieces.ID_PRIVACY to PiecePlace.BAR,
            Pieces.ID_SITE to PiecePlace.SHEET,
            Pieces.ID_SIGN_IN to PiecePlace.SHEET,
            Pieces.ID_LEAVING to PiecePlace.MENU,
            Pieces.ID_SETTINGS to PiecePlace.MENU
        )
        val byId = pieces.associateBy { it.id }
        val placed = mutableListOf<PlacedPiece>()
        var order = 0
        for ((id, desiredPlace) in preferredOrder) {
            val piece = byId[id] ?: continue
            val place = if (desiredPlace in piece.allowedPlaces) desiredPlace else piece.allowedPlaces.first()
            placed += PlacedPiece(piece = piece, place = place, order = order++)
        }
        return placed
    }
}

class ViewRegistry(
    initialViews: List<ViewSpec> = listOf(TabsViewSpec),
    val defaultViewId: String = TabsViewSpec.id
) {
    private val views = linkedMapOf<String, ViewSpec>()

    init {
        initialViews.forEach { views[it.id] = it }
    }

    fun register(view: ViewSpec) {
        views[view.id] = view
    }

    fun available(): List<ViewSpec> = views.values.toList()

    fun resolveView(viewId: String?): ViewSpec {
        if (viewId != null && views.containsKey(viewId)) {
            return views.getValue(viewId)
        }
        return views[defaultViewId] ?: TabsViewSpec
    }

    fun layout(viewId: String?, pieces: List<Piece> = Pieces.all): List<PlacedPiece> {
        val view = resolveView(viewId)
        val raw = view.arrange(pieces)
        val validById = pieces.associateBy { it.id }

        // Keep only registered pieces in allowed places, deduplicated by id.
        val kept = linkedMapOf<String, PlacedPiece>()
        for (item in raw.sortedBy { it.order }) {
            val registered = validById[item.piece.id] ?: continue
            if (kept.containsKey(registered.id)) continue
            val safePlace = if (item.place in registered.allowedPlaces) {
                item.place
            } else {
                registered.allowedPlaces.first()
            }
            kept[registered.id] = PlacedPiece(piece = registered, place = safePlace, order = kept.size)
        }

        // Protected pieces can never be hidden by any view.
        for (protectedId in Pieces.PROTECTED_IDS) {
            if (!kept.containsKey(protectedId)) {
                val registered = validById[protectedId] ?: continue
                kept[protectedId] = PlacedPiece(
                    piece = registered,
                    place = registered.allowedPlaces.first(),
                    order = kept.size
                )
            }
        }

        return kept.values.toList()
    }
}
