"""Comprueba el código generado antes de descargar el núcleo de Android."""
from pathlib import Path
import argparse


def verify(mp, feed):
    src = mp / "common/src"
    common = src / "commonMain/kotlin/chat/simplex/common"
    android = src / "androidMain/kotlin/chat/simplex/common"
    errors = []
    def check(path, *snippets):
        if not path.is_file():
            errors.append(f"Falta {path}")
            return
        body = path.read_text(encoding="utf-8")
        for snippet in snippets:
            if snippet not in body:
                errors.append(f"{path.name} no contiene {snippet!r}")

    check(mp / "android/build.gradle.kts", 'include("arm64-v8a")', "app.zetaria.chat")
    check(common / "model/SimpleXAPI.kt", "const val UNTIL_PRELOAD_COUNT = 30")
    check(common / "views/chat/ComposeView.kt",
          *(f"Zetaria{feature}Host(chatsCtx, chat, attachmentOption)" for feature in ("Poll", "Sticker", "Gif", "Stego")))
    for feature in ("Audio", "Stickers", "Gifs", "Stego", "Update", "Welcome", "Cedula", "Files", "Call"):
        if not any(android.rglob(f"Zetaria{feature}.android.kt")):
            errors.append(f"Falta la implementación Android de {feature}")
    feed_file = common / "views/chat/item/ZetariaFeed.kt"
    if feed:
        check(feed_file, "fun zetariaIsFeedItem(", "fun ZetariaFeedScreen(")
        check(common / "views/chat/ChatView.kt", "if (!zetariaIsFeedItem(cItem)) {",
              "if (zetariaIsFeedItem(item)) return@itemsIndexed", "val prev = newer", "val isLastItem = older == null")
        check(common / "views/chat/group/GroupChatInfoView.kt", "ZetariaGroupFeedOption(chat, currentUser.userId)")
        check(feed_file, "zfOriginalTargets(p)", "withLongRunningApi { zfRefreshAll(force = true) }",
              "zfRefresh(full = force)", "ChatPagination.Before(oldest, count)", "zfMissingPosts(", 'it.mine && !it.chatId.startsWith("#")',
              "if (cInfo !is ChatInfo.Direct) return", "zfBuildScope", "zfAudience()")
        check(android / "views/chat/item/ZetariaFeed.android.kt", "RESIZE_MODE_FIT")
        check(common / "views/chatlist/ChatPreviewView.kt", "val chat = zetariaPreviewChat(chat)")
        check(common / "model/ChatModel.kt",
              "if (zetariaIsFeedItem(cItem)) return",
              "if (zetariaIsFeedItem(cItem)) return false",
              "val newChats = zetariaOrderChats(newChats)")
        check(common / "model/SimpleXAPI.kt", "zetariaFeedOnNewItem(rhId, r.user, cInfo, cItem)")
        check(common / "platform/NtfManager.kt", "!zetariaIsFeedItem(cItem) &&")
    elif feed_file.exists():
        errors.append("Se generó el Feed con ZETARIA_FEED=off")
    if errors:
        raise SystemExit("\n".join(errors))
    print("Integración Android verificada. Feed", "activo" if feed else "desactivado")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mp", type=Path)
    parser.add_argument("--feed", default="on")
    args = parser.parse_args()
    verify(args.mp, args.feed.lower() != "off")
