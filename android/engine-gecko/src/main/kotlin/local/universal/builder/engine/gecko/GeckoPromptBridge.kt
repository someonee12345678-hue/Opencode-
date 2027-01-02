package local.universal.builder.engine.gecko

import android.content.Context
import android.net.Uri
import java.util.UUID
import local.universal.builder.core.Address
import local.universal.builder.core.PageAsks
import org.mozilla.geckoview.AllowOrDeny
import org.mozilla.geckoview.GeckoResult
import org.mozilla.geckoview.GeckoSession
import org.mozilla.geckoview.GeckoSession.PromptDelegate

internal class GeckoPromptBridge(
    private val context: Context,
    private val currentUrlProvider: () -> String,
    private val presentAsk: (PageAsks) -> Unit,
    private val clearAsk: (String) -> Unit
) : PromptDelegate {

    private fun currentHost(): String =
        Address.extractHostOnly(currentUrlProvider()) ?: "this site"

    private fun nextId(prefix: String): String = "$prefix-${UUID.randomUUID()}"

    override fun onAlertPrompt(
        session: GeckoSession,
        prompt: PromptDelegate.AlertPrompt
    ): GeckoResult<PromptDelegate.PromptResponse> {
        val result = GeckoResult<PromptDelegate.PromptResponse>()
        val id = nextId("alert")
        val ask = PageAsks.AlertAsk(
            id = id,
            siteHost = currentHost(),
            title = prompt.title.orEmpty(),
            message = prompt.message.orEmpty()
        ) {
            clearAsk(id)
            result.complete(prompt.dismiss())
        }
        presentAsk(ask)
        return result
    }

    override fun onButtonPrompt(
        session: GeckoSession,
        prompt: PromptDelegate.ButtonPrompt
    ): GeckoResult<PromptDelegate.PromptResponse> {
        val result = GeckoResult<PromptDelegate.PromptResponse>()
        val id = nextId("confirm")
        val ask = PageAsks.ConfirmAsk(
            id = id,
            siteHost = currentHost(),
            title = prompt.title.orEmpty(),
            message = prompt.message.orEmpty()
        ) { yes ->
            clearAsk(id)
            val buttonType = if (yes) {
                PromptDelegate.ButtonPrompt.Type.POSITIVE
            } else {
                PromptDelegate.ButtonPrompt.Type.NEGATIVE
            }
            result.complete(prompt.confirm(buttonType))
        }
        presentAsk(ask)
        return result
    }

    override fun onTextPrompt(
        session: GeckoSession,
        prompt: PromptDelegate.TextPrompt
    ): GeckoResult<PromptDelegate.PromptResponse> {
        val result = GeckoResult<PromptDelegate.PromptResponse>()
        val id = nextId("text")
        val ask = PageAsks.TextAsk(
            id = id,
            siteHost = currentHost(),
            title = prompt.title.orEmpty(),
            message = prompt.message.orEmpty(),
            defaultText = prompt.defaultValue.orEmpty()
        ) { entered ->
            clearAsk(id)
            if (entered != null) {
                result.complete(prompt.confirm(entered))
            } else {
                result.complete(prompt.dismiss())
            }
        }
        presentAsk(ask)
        return result
    }

    override fun onChoicePrompt(
        session: GeckoSession,
        prompt: PromptDelegate.ChoicePrompt
    ): GeckoResult<PromptDelegate.PromptResponse> {
        val result = GeckoResult<PromptDelegate.PromptResponse>()
        val id = nextId("choice")
        val flatChoices = mutableListOf<PromptDelegate.ChoicePrompt.Choice>()
        val items = mutableListOf<PageAsks.ChoiceItem>()

        fun collect(choices: Array<PromptDelegate.ChoicePrompt.Choice>?) {
            if (choices == null) return
            for (choice in choices) {
                val inner = choice.items
                if (!inner.isNullOrEmpty()) {
                    collect(inner)
                } else if (!choice.separator) {
                    flatChoices += choice
                    items += PageAsks.ChoiceItem(
                        id = choice.id,
                        label = choice.label.orEmpty(),
                        selected = choice.selected,
                        disabled = choice.disabled
                    )
                }
            }
        }
        collect(prompt.choices)

        val multiple = prompt.type == PromptDelegate.ChoicePrompt.Type.MULTIPLE
        val ask = PageAsks.ChoiceAsk(
            id = id,
            siteHost = currentHost(),
            title = prompt.title.orEmpty().ifBlank { "Choose an option" },
            items = items,
            multiple = multiple
        ) { selectedIds ->
            clearAsk(id)
            if (selectedIds == null) {
                result.complete(prompt.dismiss())
            } else if (multiple) {
                result.complete(prompt.confirm(selectedIds.toTypedArray()))
            } else {
                val single = selectedIds.firstOrNull()
                if (single != null) {
                    result.complete(prompt.confirm(single))
                } else {
                    result.complete(prompt.dismiss())
                }
            }
        }
        presentAsk(ask)
        return result
    }

    override fun onFilePrompt(
        session: GeckoSession,
        prompt: PromptDelegate.FilePrompt
    ): GeckoResult<PromptDelegate.PromptResponse> {
        val result = GeckoResult<PromptDelegate.PromptResponse>()
        val id = nextId("file")
        val multiple = prompt.type == PromptDelegate.FilePrompt.Type.MULTIPLE
        val mimeTypes = prompt.mimeTypes?.toList().orEmpty()
        val ask = PageAsks.FileAsk(
            id = id,
            siteHost = currentHost(),
            title = prompt.title.orEmpty().ifBlank { "Choose a file" },
            mimeTypes = mimeTypes,
            multiple = multiple
        ) { uriStrings ->
            clearAsk(id)
            if (uriStrings.isNullOrEmpty()) {
                result.complete(prompt.dismiss())
            } else {
                val uris = uriStrings.mapNotNull { runCatching { Uri.parse(it) }.getOrNull() }
                if (uris.isEmpty()) {
                    result.complete(prompt.dismiss())
                } else if (multiple) {
                    result.complete(prompt.confirm(context, uris.toTypedArray()))
                } else {
                    result.complete(prompt.confirm(context, uris.first()))
                }
            }
        }
        presentAsk(ask)
        return result
    }

    override fun onAuthPrompt(
        session: GeckoSession,
        prompt: PromptDelegate.AuthPrompt
    ): GeckoResult<PromptDelegate.PromptResponse> {
        return refuseUnsupported(
            prompt = prompt,
            message = "This site asked for a browser sign-in prompt, which is not supported yet and was refused."
        )
    }

    override fun onColorPrompt(
        session: GeckoSession,
        prompt: PromptDelegate.ColorPrompt
    ): GeckoResult<PromptDelegate.PromptResponse> {
        return refuseUnsupported(
            prompt = prompt,
            message = "This site opened a color picker, which is not supported yet and was closed."
        )
    }

    override fun onDateTimePrompt(
        session: GeckoSession,
        prompt: PromptDelegate.DateTimePrompt
    ): GeckoResult<PromptDelegate.PromptResponse> {
        return refuseUnsupported(
            prompt = prompt,
            message = "This site opened a date or time picker, which is not supported yet and was closed."
        )
    }

    override fun onPopupPrompt(
        session: GeckoSession,
        prompt: PromptDelegate.PopupPrompt
    ): GeckoResult<PromptDelegate.PromptResponse> {
        return refuseUnsupported(
            prompt = prompt,
            message = "This site tried to open a pop-up window, which was blocked."
        )
    }

    override fun onBeforeUnloadPrompt(
        session: GeckoSession,
        prompt: PromptDelegate.BeforeUnloadPrompt
    ): GeckoResult<PromptDelegate.PromptResponse> {
        val result = GeckoResult<PromptDelegate.PromptResponse>()
        val id = nextId("unload")
        val ask = PageAsks.ConfirmAsk(
            id = id,
            siteHost = currentHost(),
            title = "Leave this page?",
            message = "Changes you made on this page may not be saved."
        ) { leave ->
            clearAsk(id)
            if (leave) {
                result.complete(prompt.confirm(AllowOrDeny.ALLOW))
            } else {
                result.complete(prompt.confirm(AllowOrDeny.DENY))
            }
        }
        presentAsk(ask)
        return result
    }

    override fun onRepostConfirmPrompt(
        session: GeckoSession,
        prompt: PromptDelegate.RepostConfirmPrompt
    ): GeckoResult<PromptDelegate.PromptResponse> {
        val result = GeckoResult<PromptDelegate.PromptResponse>()
        val id = nextId("repost")
        val ask = PageAsks.ConfirmAsk(
            id = id,
            siteHost = currentHost(),
            title = "Send form again?",
            message = "Reloading this page will send the information you entered again."
        ) { resend ->
            clearAsk(id)
            if (resend) {
                result.complete(prompt.confirm(AllowOrDeny.ALLOW))
            } else {
                result.complete(prompt.confirm(AllowOrDeny.DENY))
            }
        }
        presentAsk(ask)
        return result
    }

    override fun onSharePrompt(
        session: GeckoSession,
        prompt: PromptDelegate.SharePrompt
    ): GeckoResult<PromptDelegate.PromptResponse> {
        return refuseUnsupported(
            prompt = prompt,
            message = "This site tried to open Android sharing, which is not supported yet and was refused."
        )
    }

    override fun onFolderUploadPrompt(
        session: GeckoSession,
        prompt: PromptDelegate.FolderUploadPrompt
    ): GeckoResult<PromptDelegate.PromptResponse> {
        return refuseUnsupported(
            prompt = prompt,
            message = "This site asked to upload an entire folder, which was refused."
        )
    }

    private fun refuseUnsupported(
        prompt: PromptDelegate.BasePrompt,
        message: String
    ): GeckoResult<PromptDelegate.PromptResponse> {
        val id = nextId("unsupported")
        val ask = PageAsks.UnsupportedAsk(
            id = id,
            siteHost = currentHost(),
            message = message
        ) {
            clearAsk(id)
        }
        presentAsk(ask)
        return GeckoResult.fromValue(prompt.dismiss())
    }
}
