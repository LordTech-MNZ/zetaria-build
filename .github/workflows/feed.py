#!/usr/bin/env python3
"""Zetaria: Feed de publicaciones (pestaña «Feed» al lado de «Chats»).

- Publicaciones con texto, imágenes y videos de la gente que tienes agregada, de más nueva a más antigua.
- Imágenes y videos del Feed se pueden guardar en la galería (Movies/Zetaria Feed); las fotos que recibes en cualquier
  chat se guardan solas en Pictures/Zetaria Chat Images, sin duplicarse.
- Reproductor de video propio dentro del Feed, con ±10 s y barra para moverse.
- Las publicaciones y los comentarios propios se pueden eliminar; se puede reaccionar a los comentarios.
- Encuestas en las publicaciones y audios (MP3) con reproductor propio.
- Reacciones estilo Facebook: botones «Reaccionar» (con la bandeja de emojis) y «Comentar».
- La lista de chats se ordena por el último mensaje real, no por la actividad del feed.
- Comentarios con foto de perfil, respuestas a comentarios, e imágenes o videos adjuntos; se ve quién reaccionó.
- A un contacto nuevo se le reenvían tus publicaciones anteriores (con sus comentarios y reacciones); las
  primeras 20 si se comparte con contactos. «Actualizar» reenvía el historial disponible que le falta a cada contacto.
- Editar publicaciones y comentarios propios (lápiz): texto y también imagen, video o audio (cambiar o quitar;
  las encuestas no se editan). Se ve «editado» y se puede abrir el original.
- Compartir una publicación (📤): en tu propio Feed o hacia otra app del teléfono, con su imagen, video o audio.
- Descarga de videos y audios en el Feed con indicador, reintento y reproducción automática al terminar; opción
  de descarga automática (apagada / audios / audios y videos pequeños, máx. 2 a la vez).
- La descarga lee el estado real del archivo en el núcleo (ruta, porcentaje, errores): ya no hace falta reiniciar la app
  para ver un video o audio descargado. Los videos tienen botón de pantalla completa (cuadro).
- Botón para guardar audios (Música/Zetaria Feed) y publicación de archivos de cualquier formato (hasta 50 MB),
  que los demás pueden descargar, abrir y guardar (Descargas/Zetaria Feed).
- Aviso (globito con número) en la pestaña «Feed» cuando hay publicaciones nuevas.
- Reacciones (👍 ❤️ 😂 😮 😢 😡, y «＋» para cualquier otro emoji) y comentarios, visibles para todos los que recibieron la publicación
  (el autor reenvía lo que recibe al resto de sus contactos).
- Sin cambios de protocolo: todo son mensajes normales con una cabecera (ver ZetariaFeed.kt).
- Los mensajes del feed no se ven en el chat, no mueven ni cambian la fila de la lista de chats, no cuentan como
  «sin leer» y no generan notificaciones.

Transaccional (todo o nada). Uso: feed.py <ruta a apps/multiplatform>
"""
import sys, pathlib

mp = pathlib.Path(sys.argv[1]).resolve()
here = pathlib.Path(__file__).resolve().parent
tpl = here / "templates" / "feed"
K = "kotlin/chat/simplex/common"
base = mp / "common/src/commonMain"
abase = mp / "common/src/androidMain"


def die(msg):
    sys.exit(f"ERROR [feed] {msg}")


orig, edits = {}, {}


def load(rel, root=None):
    p = (root or base) / rel
    if not p.exists():
        die(f"no existe {p}")
    if p not in orig:
        orig[p] = p.read_text(encoding="utf-8")
        edits[p] = orig[p]
    return p


def once(p, old, new, what):
    n = edits[p].count(old)
    if n != 1:
        die(f"{what}: el texto esperado aparece {n} veces (debía ser 1)")
    edits[p] = edits[p].replace(old, new, 1)


def add_import(p, line):
    t = edits[p]
    pkg = line.rsplit(".", 1)[0] + ".*"
    if line in t or pkg in t:
        return
    m = __import__("re").search(r"^import .*$", t, __import__("re").M)
    if not m:
        die(f"{p.name} no tiene imports")
    edits[p] = t[:m.start()] + line + "\n" + t[m.start():]


IMP_FN = "import chat.simplex.common.views.chat.item."

# 1) Lista de chats: pestañas «Chats | Feed», pantalla del feed y botón de chat nuevo oculto en el feed
p = load(f"{K}/views/chatlist/ChatListView.kt")
once(p,
     "          Text(\n"
     "            stringResource(MR.strings.your_chats),\n"
     "            color = MaterialTheme.colors.onBackground,\n"
     "            fontWeight = FontWeight.SemiBold,\n"
     "          )\n",
     "          ZetariaFeedTabs(stringResource(MR.strings.your_chats))\n",
     "título «Chats» de la barra")
old = "      ChatListWithLoadingScreen(searchText, listState)\n"
if edits[p].count(old) != 2:
    die(f"ChatListWithLoadingScreen aparece {edits[p].count(old)} veces (debían ser 2)")
edits[p] = edits[p].replace(
    old,
    "      if (zetariaFeedOpen.value) {\n"
    "        ZetariaFeedScreen()\n"
    "      } else {\n"
    "        ChatListWithLoadingScreen(searchText, listState)\n"
    "      }\n")
once(p,
     "      if (searchText.value.text.isEmpty() && !chatModel.desktopNoUserNoRemote && chatModel.chatRunning.value == true) {\n"
     "        NewChatSheetFloatingButton(oneHandUI, stopped)\n",
     "      if (searchText.value.text.isEmpty() && !zetariaFeedOpen.value && !chatModel.desktopNoUserNoRemote && chatModel.chatRunning.value == true) {\n"
     "        NewChatSheetFloatingButton(oneHandUI, stopped)\n",
     "botón de chat nuevo")
add_import(p, IMP_FN + "*")

# 2) Lista de chats: la fila muestra el último mensaje real, no la publicación enviada
p = load(f"{K}/views/chatlist/ChatPreviewView.kt")
once(p,
     "  defaultClickAction: () -> Unit\n) {\n  val cInfo = chat.chatInfo\n",
     "  defaultClickAction: () -> Unit\n) {\n  val hadFeedPreview = chat.chatItems.lastOrNull()?.let { zetariaIsFeedItem(it) } == true\n  val chat = zetariaPreviewChat(chat)\n  val cInfo = chat.chatInfo\n",
     "inicio de ChatPreviewView")
add_import(p, IMP_FN + "*")

once(p, "          ChatListTimestampView(ts)",
     "          if (!hadFeedPreview || chat.chatItems.isNotEmpty()) ChatListTimestampView(ts)",
     "sin hora de entrega del Feed en la lista")

# 2b) Los mensajes del feed no entran al modelo de la lista (ni suben el chat, ni cuentan como sin leer)
p = load(f"{K}/model/ChatModel.kt")
once(p,
     "    suspend fun addChatItem(rhId: Long?, chatInfo: ChatInfo, cItem: ChatItem) {\n",
     "    suspend fun addChatItem(rhId: Long?, chatInfo: ChatInfo, cItem: ChatItem) {\n"
     "      if (zetariaIsFeedItem(cItem)) return\n",
     "addChatItem")
once(p,
     "    suspend fun upsertChatItem(rhId: Long?, cInfo: ChatInfo, cItem: ChatItem): Boolean {\n",
     "    suspend fun upsertChatItem(rhId: Long?, cInfo: ChatInfo, cItem: ChatItem): Boolean {\n"
     "      if (zetariaIsFeedItem(cItem)) return false\n",
     "upsertChatItem")
once(p,
     "    fun updateChats(newChats: List<Chat>, keepingChatId: String? = null) {\n",
     "    fun updateChats(newChats: List<Chat>, keepingChatId: String? = null) {\n"
     "      val newChats = zetariaOrderChats(newChats)\n",
     "updateChats")
add_import(p, IMP_FN + "zetariaIsFeedItem")
add_import(p, IMP_FN + "zetariaOrderChats")

# 2c) El botón «Guardar» de un chat guarda en la misma carpeta que el guardado automático (no en «Pictures» a secas)
p = load(f"{K}/platform/Share.android.kt", abase)
once(p,
     "fun saveImage(ciFile: CIFile?) {\n  val filePath = getLoadedFilePath(ciFile)\n",
     "fun saveImage(ciFile: CIFile?) {\n  zetariaSaveChatImageManual(ciFile)\n}\n\n"
     "@Suppress(\"unused\")\nprivate fun saveImageOriginal(ciFile: CIFile?) {\n  val filePath = getLoadedFilePath(ciFile)\n",
     "saveImage original")
add_import(p, IMP_FN + "zetariaSaveChatImageManual")

# 3) Dentro del chat los mensajes del feed no se dibujan
p = load(f"{K}/views/chat/ChatView.kt")
once(p,
     "      if (itemSeparation.date != null) {\n"
     "        DateSeparator(itemSeparation.date)\n"
     "      }\n"
     "      ChatItemView(cItem, range, itemSeparation, previousItemSeparationLargeGap)\n",
     "      if (!zetariaIsFeedItem(cItem)) {\n"
     "        if (itemSeparation.date != null) {\n"
     "          DateSeparator(itemSeparation.date)\n"
     "        }\n"
     "        ChatItemView(cItem, range, itemSeparation, previousItemSeparationLargeGap)\n"
     "      }\n",
     "dibujo de cada mensaje en ChatView")
add_import(p, IMP_FN + "*")

# Conservar los índices del núcleo para la paginación y calcular vecinos solo entre mensajes visibles.
once(p, "      val item = listItem.item", """      val item = listItem.item
      if (zetariaIsFeedItem(item)) return@itemsIndexed
      fun visibleNeighbor(step: Int): ChatItem? {
        var i = index + step
        while (i in mergedItemsValue.items.indices) {
          val row = mergedItemsValue.items[i]
          val candidate = if (step < 0) row.oldest().item else row.newest().item
          if (!zetariaIsFeedItem(candidate)) return candidate
          i += step
        }
        return null
      }
      val newer = visibleNeighbor(-1)
      val older = visibleNeighbor(1)""", "vecinos visibles del historial")
once(p, "val prevItem = listItem.prevItem", "val prevItem = newer", "fecha tras el encabezado")
once(p, "val prev = listItem.prevItem", "val prev = newer", "fecha entre mensajes reales")
once(p, "val isLastItem = index == mergedItemsValue.items.lastIndex", "val isLastItem = older == null", "primera fila visible")
once(p, "val last = if (isLastItem) reversedChatItems.value.lastOrNull() else null",
     "val last = if (isLastItem) merged.oldest().item else null", "fecha inicial")
once(p, "shouldShowAvatar(item, merged.oldest().nextItem)", "shouldShowAvatar(item, older)", "avatar de grupo")
once(p, "|| isLastItem) null else listItem.nextItem", "|| isLastItem) null else older", "espacio entre mensajes")
once(p, "ChatViewListItem(index == 0, rememberUpdatedState(range)", "ChatViewListItem(newer == null, rememberUpdatedState(range)", "última burbuja visible")
once(p, "val itemTs = lastVisibleChatItem?.meta?.itemTs",
     "val itemTs = lastVisibleChatItem?.takeUnless { zetariaIsFeedItem(it) }?.meta?.itemTs", "fecha flotante")

p = load(f"{K}/views/chat/group/GroupChatInfoView.kt")
anchor = "          if (activeSortedMembers.filter { it.memberCurrent }.size <= SMALL_GROUPS_RCPS_MEM_LIMIT) {"
once(p, anchor, "          ZetariaGroupFeedOption(chat, currentUser.userId)\n" + anchor, "audiencia personal del Feed")

add_import(p, IMP_FN + "ZetariaGroupFeedOption")

p = load("android/src/main/AndroidManifest.xml", mp)
once(p, 'android:configChanges="uiMode"', 'android:configChanges="uiMode|orientation|screenSize|smallestScreenSize|screenLayout"', "mantener el reproductor al girar")

# 4) Sin notificaciones por mensajes del feed
p = load(f"{K}/platform/NtfManager.kt")
once(p,
     "      cItem.showNotification &&\n",
     "      cItem.showNotification &&\n"
     "      !zetariaIsFeedItem(cItem) &&\n",
     "condición de notificación")
add_import(p, IMP_FN + "zetariaIsFeedItem")

# 5) Mensajes que llegan: leídos al instante, al feed y reenvío del autor
p = load(f"{K}/model/SimpleXAPI.kt")
once(p,
     "          ntfManager.notifyMessageReceived(rhId, r.user, cInfo, cItem)\n",
     "          zetariaFeedOnNewItem(rhId, r.user, cInfo, cItem)\n"
     "          ntfManager.notifyMessageReceived(rhId, r.user, cInfo, cItem)\n",
     "llegada de mensajes nuevos")
once(p,
     "      is CR.ContactConnected -> {\n        if (active(r.user) && r.contact.directOrUsed) {\n",
     "      is CR.ContactConnected -> {\n        zetariaFeedOnContactReady(rhId, r.user, r.contact)\n        if (active(r.user) && r.contact.directOrUsed) {\n",
     "contacto conectado")
once(p,
     "      is CR.ContactSndReady -> {\n        if (active(r.user) && r.contact.directOrUsed) {\n",
     "      is CR.ContactSndReady -> {\n        zetariaFeedOnContactReady(rhId, r.user, r.contact)\n        if (active(r.user) && r.contact.directOrUsed) {\n",
     "contacto listo para enviar")
once(p,
     "      is CR.RcvFileComplete ->\n        chatItemSimpleUpdate(rhId, r.user, r.chatItem)\n",
     "      is CR.RcvFileComplete -> {\n        zetariaFeedOnFileComplete(rhId, r.user, r.chatItem.chatInfo, r.chatItem.chatItem)\n        chatItemSimpleUpdate(rhId, r.user, r.chatItem)\n      }\n",
     "archivo recibido completo")
add_import(p, IMP_FN + "zetariaFeedOnNewItem")
add_import(p, IMP_FN + "zetariaFeedOnContactReady")
add_import(p, IMP_FN + "zetariaFeedOnFileComplete")

once(p, "          } else if (cItem.isRcvNew && cInfo.ntfsEnabled(cItem)) {",
     "          } else if (!zetariaIsFeedItem(cItem) && cItem.isRcvNew && cInfo.ntfsEnabled(cItem)) {",
     "contador de perfiles inactivos")
add_import(p, IMP_FN + "zetariaIsFeedItem")

# 6) Archivos nuevos (común, Android y, si existe, escritorio)
d = f"{K}/views/chat/item"
new_files = {
    base / d / "ZetariaFeed.kt": (tpl / "ZetariaFeed.kt").read_text(encoding="utf-8"),
    mp / "common/src/androidMain" / d / "ZetariaFeed.android.kt": (tpl / "ZetariaFeed.android.kt").read_text(encoding="utf-8"),
}
if (mp / "common/src/desktopMain").exists():
    new_files[mp / "common/src/desktopMain" / d / "ZetariaFeed.desktop.kt"] = (tpl / "ZetariaFeed.desktop.kt").read_text(encoding="utf-8")
for f in new_files:
    if f.exists():
        die(f"{f.name} ya existe")

for pth, txt in edits.items():
    if txt != orig[pth]:
        pth.write_text(txt, encoding="utf-8")
for pth, txt in new_files.items():
    pth.parent.mkdir(parents=True, exist_ok=True)
    pth.write_text(txt, encoding="utf-8")
print(f"   [feed] listo: {sum(1 for q in edits if edits[q] != orig[q])} archivos modificados, {len(new_files)} nuevos")
