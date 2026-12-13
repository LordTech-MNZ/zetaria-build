package chat.simplex.common.views.chat.item

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.viewinterop.AndroidView
import com.google.android.exoplayer2.ui.AspectRatioFrameLayout
import com.google.android.exoplayer2.ui.StyledPlayerView
import android.content.ContentUris
import android.content.ContentValues
import android.content.Intent
import android.media.MediaMetadataRetriever
import android.net.Uri
import android.os.Environment
import android.webkit.MimeTypeMap
import android.os.Build
import android.provider.MediaStore
import chat.simplex.common.model.CIFile
import chat.simplex.common.model.ChatModel
import chat.simplex.common.model.CryptoFile
import chat.simplex.common.model.readCryptoFile
import chat.simplex.common.platform.CryptoMediaSource
import chat.simplex.common.platform.getAppFilePath
import chat.simplex.common.platform.tmpDir
import chat.simplex.common.views.helpers.getAppFileUri
import chat.simplex.common.helpers.toUri
import chat.simplex.common.model.decryptCryptoFile
import chat.simplex.common.platform.Log
import chat.simplex.common.platform.TAG
import chat.simplex.common.platform.VideoPlayer
import chat.simplex.common.platform.androidAppContext
import chat.simplex.common.platform.getLoadedFilePath
import chat.simplex.common.platform.imageMimeType
import chat.simplex.common.platform.showToast
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File

private const val ZF_DIR_CHAT_IMAGES = "Pictures/Zetaria Chat Images"
private const val ZF_DIR_FEED_VIDEOS = "Movies/Zetaria Feed"
private const val ZF_DIR_FEED_IMAGES_FALLBACK = "Pictures/Zetaria Feed"
private const val ZF_DIR_FEED_AUDIO = "Music/Zetaria Feed"
private const val ZF_DIR_FEED_FILES = "Download/Zetaria Feed"

private fun zfVideoMimeType(fileName: String): String = when (fileName.substringAfterLast('.', "").lowercase()) {
  "mov" -> "video/quicktime"
  "webm" -> "video/webm"
  "mkv" -> "video/x-matroska"
  "3gp" -> "video/3gpp"
  else -> "video/mp4"
}

/**
 * Copia el archivo a la galería, en la carpeta indicada (relativa, p. ej. «Pictures/Zetaria Chat Images»).
 * Si ya hay un archivo igual en esa carpeta (mismo nombre y tamaño) no lo vuelve a guardar.
 * Puede lanzar IllegalArgumentException si Android no admite ese tipo de archivo en esa carpeta.
 */
private fun zfInsertAndCopy(file: CIFile, filePath: String, name: String, mime: String, video: Boolean, relativeDir: String, collectionOverride: Uri? = null): Boolean {
  val resolver = androidAppContext.contentResolver
  val collection = collectionOverride ?: (if (video) MediaStore.Video.Media.EXTERNAL_CONTENT_URI else MediaStore.Images.Media.EXTERNAL_CONTENT_URI)
  if (Build.VERSION.SDK_INT >= 29) {
    val cursor = resolver.query(
      collection,
      arrayOf(MediaStore.MediaColumns._ID),
      MediaStore.MediaColumns.DISPLAY_NAME + "=? AND " + MediaStore.MediaColumns.SIZE + "=? AND " + MediaStore.MediaColumns.RELATIVE_PATH + " LIKE ?",
      arrayOf(name, file.fileSize.toString(), relativeDir + "%"),
      null
    )
    val exists = cursor?.use { it.moveToFirst() } ?: false
    if (exists) return true
  }
  val values = ContentValues()
  values.put(MediaStore.MediaColumns.DISPLAY_NAME, name)
  values.put(MediaStore.MediaColumns.MIME_TYPE, mime)
  if (Build.VERSION.SDK_INT >= 29) {
    values.put(MediaStore.MediaColumns.RELATIVE_PATH, relativeDir)
    values.put(MediaStore.MediaColumns.IS_PENDING, 1)
  }
  val uri = resolver.insert(collection, values) ?: return false
  try {
    val out = resolver.openOutputStream(uri)
    if (out == null) {
      resolver.delete(uri, null, null)
      return false
    }
    out.use { stream ->
      val args = file.fileSource?.cryptoArgs
      if (args != null) {
        val tmp = File.createTempFile("zetaria", ".tmp", androidAppContext.cacheDir)
        try {
          decryptCryptoFile(filePath, args, tmp.absolutePath)
          tmp.inputStream().use { it.copyTo(stream) }
        } finally {
          tmp.delete()
        }
      } else {
        File(filePath).inputStream().use { it.copyTo(stream) }
      }
    }
    if (Build.VERSION.SDK_INT >= 29) {
      val done = ContentValues()
      done.put(MediaStore.MediaColumns.IS_PENDING, 0)
      resolver.update(uri, done, null, null)
    }
    return true
  } catch (e: Exception) {
    resolver.delete(uri, null, null)
    throw e
  }
}

/**
 * Imágenes de los chats: Pictures/Zetaria Chat Images (una sola copia, nada en Pictures a secas).
 * Videos del feed: Movies/Zetaria Feed. Imágenes del feed: Movies/Zetaria Feed si Android lo permite
 * (normalmente no admite imágenes en Movies) y, si no, Pictures/Zetaria Feed.
 * En Android 9 o anterior no existen carpetas por ruta y se guarda en la ubicación por defecto.
 */
actual suspend fun zetariaSaveToGallery(file: CIFile?, video: Boolean, feed: Boolean, quiet: Boolean) {
  val filePath = getLoadedFilePath(file)
  val name = file?.fileName
  if (file == null || filePath == null || name == null) {
    if (!quiet) withContext(Dispatchers.Main) { showToast("Archivo no encontrado") }
    return
  }
  var saved = false
  try {
    withContext(Dispatchers.IO) {
      saved = if (video) {
        zfInsertAndCopy(file, filePath, name, zfVideoMimeType(name), true, ZF_DIR_FEED_VIDEOS)
      } else if (!feed) {
        zfInsertAndCopy(file, filePath, name, imageMimeType(name), false, ZF_DIR_CHAT_IMAGES)
      } else {
        try {
          zfInsertAndCopy(file, filePath, name, imageMimeType(name), false, ZF_DIR_FEED_VIDEOS)
        } catch (e: IllegalArgumentException) {
          zfInsertAndCopy(file, filePath, name, imageMimeType(name), false, ZF_DIR_FEED_IMAGES_FALLBACK)
        }
      }
    }
  } catch (e: Exception) {
    Log.e(TAG, "zetaria feed save to gallery: " + e.stackTraceToString())
  }
  if (!quiet) {
    withContext(Dispatchers.Main) {
      showToast(if (saved) "Guardado en la galería" else "No se pudo guardar")
    }
  }
}

/** Mueve el video a esa posición (ExoPlayer) y la anota para que «reproducir» continúe desde ahí. */
actual fun zetariaVideoSeek(player: VideoPlayer, positionMs: Long) {
  val p = if (positionMs < 0L) 0L else positionMs
  try {
    player.player.seekTo(p)
  } catch (e: Exception) {
    Log.e(TAG, "zetaria feed seek: " + e.stackTraceToString())
  }
  player.progress.value = p
}

/**
 * Versiones anteriores (y el botón «Guardar» original) dejaban copias en «Pictures» a secas.
 * Aquí se borran, solo las que guardó esta app y solo si ya hay una igual (mismo nombre y tamaño)
 * en «Pictures/Zetaria Chat Images»: no se pierde ninguna foto.
 */
actual suspend fun zetariaCleanGalleryDuplicates() {
  if (Build.VERSION.SDK_INT < 29) return
  try {
    withContext(Dispatchers.IO) {
      val resolver = androidAppContext.contentResolver
      val collection = MediaStore.Images.Media.EXTERNAL_CONTENT_URI
      val cursor = resolver.query(
        collection,
        arrayOf(MediaStore.MediaColumns._ID, MediaStore.MediaColumns.DISPLAY_NAME, MediaStore.MediaColumns.SIZE),
        MediaStore.MediaColumns.RELATIVE_PATH + "=? AND " + MediaStore.MediaColumns.OWNER_PACKAGE_NAME + "=?",
        arrayOf("Pictures/", androidAppContext.packageName),
        null
      )
      val rows = ArrayList<Triple<Long, String, Long>>()
      if (cursor != null) {
        cursor.use { c ->
          while (c.moveToNext()) {
            rows.add(Triple(c.getLong(0), c.getString(1) ?: "", c.getLong(2)))
          }
        }
      }
      for (r in rows) {
        try {
          val same = resolver.query(
            collection,
            arrayOf(MediaStore.MediaColumns._ID),
            MediaStore.MediaColumns.DISPLAY_NAME + "=? AND " + MediaStore.MediaColumns.SIZE + "=? AND " + MediaStore.MediaColumns.RELATIVE_PATH + " LIKE ?",
            arrayOf(r.second, r.third.toString(), ZF_DIR_CHAT_IMAGES + "%"),
            null
          )?.use { it.moveToFirst() } ?: false
          if (same) resolver.delete(ContentUris.withAppendedId(collection, r.first), null, null)
        } catch (e: Exception) {
          Log.e(TAG, "zetaria feed clean one: " + e.stackTraceToString())
        }
      }
    }
  } catch (e: Exception) {
    Log.e(TAG, "zetaria feed clean: " + e.stackTraceToString())
  }
}

/**
 * Compartir un archivo (imagen, video o audio) con el menú de Android, con el texto de la publicación como pie.
 * kind: 1 = imagen, 2 = video, 3 = audio (se usa solo si Android no reconoce la extensión del archivo).
 */
actual fun zetariaShareFile(text: String, file: CryptoFile, kind: Int) {
  try {
    val uri = if (file.cryptoArgs != null) {
      val tmpFile = File(tmpDir, file.filePath)
      tmpFile.deleteOnExit()
      ChatModel.filesToDelete.add(tmpFile)
      decryptCryptoFile(getAppFilePath(file.filePath), file.cryptoArgs, tmpFile.absolutePath)
      getAppFileUri(tmpFile.absolutePath)
    } else {
      getAppFileUri(file.filePath)
    }
    val ext = file.filePath.substringAfterLast('.', "").lowercase()
    val mime = MimeTypeMap.getSingleton().getMimeTypeFromExtension(ext) ?: when (kind) {
      1 -> "image/*"
      2 -> "video/*"
      3 -> "audio/*"
      else -> "*/*"
    }
    val send = Intent(Intent.ACTION_SEND).apply {
      putExtra(Intent.EXTRA_STREAM, uri.toUri())
      if (text.isNotEmpty()) putExtra(Intent.EXTRA_TEXT, text.take(4000))
      type = mime
      addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }
    val chooser = Intent.createChooser(send, null)
    chooser.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    androidAppContext.startActivity(chooser)
  } catch (e: Exception) {
    Log.e(TAG, "zetaria feed share file: " + e.stackTraceToString())
    showToast("No se pudo compartir el archivo")
  }
}

/** Duración de un audio en milisegundos (también si está cifrado). null si no se pudo leer. */
actual suspend fun zetariaAudioDuration(file: CryptoFile): Int? = withContext(Dispatchers.IO) {
  val mmr = MediaMetadataRetriever()
  try {
    val path = if (file.isAbsolutePath) file.filePath else getAppFilePath(file.filePath)
    val args = file.cryptoArgs
    if (args != null) {
      mmr.setDataSource(CryptoMediaSource(readCryptoFile(path, args)))
    } else {
      mmr.setDataSource(path)
    }
    val d = mmr.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toIntOrNull()
    if (d != null && d > 0) d else null
  } catch (e: Exception) {
    Log.e(TAG, "zetaria feed audio duration: " + e.stackTraceToString())
    null
  } finally {
    try {
      mmr.release()
    } catch (e: Exception) {
    }
  }
}

/**
 * Guarda un audio en Música/Zetaria Feed o cualquier otro archivo en Descargas/Zetaria Feed, con su nombre original
 * (sin repetirlo si ya está guardado). En Android 9 o anterior se copia directo a esas carpetas.
 */
actual suspend fun zetariaSaveFile(file: CIFile?, kind: Int, quiet: Boolean) {
  val filePath = getLoadedFilePath(file)
  val name = file?.fileName
  if (file == null || filePath == null || name == null) {
    if (!quiet) withContext(Dispatchers.Main) { showToast("Archivo no encontrado") }
    return
  }
  var saved = false
  try {
    withContext(Dispatchers.IO) {
      val ext = name.substringAfterLast('.', "").lowercase()
      val ext2mime = MimeTypeMap.getSingleton().getMimeTypeFromExtension(ext)
      if (Build.VERSION.SDK_INT >= 29) {
        if (kind == 3) {
          val audioMime = if (ext2mime != null && ext2mime.startsWith("audio/")) ext2mime else "audio/mpeg"
          saved = try {
            zfInsertAndCopy(file, filePath, name, audioMime, false, ZF_DIR_FEED_AUDIO, MediaStore.Audio.Media.EXTERNAL_CONTENT_URI)
          } catch (e: IllegalArgumentException) {
            zfInsertAndCopy(file, filePath, name, ext2mime ?: "application/octet-stream", false, ZF_DIR_FEED_FILES, MediaStore.Downloads.EXTERNAL_CONTENT_URI)
          }
        } else {
          saved = zfInsertAndCopy(file, filePath, name, ext2mime ?: "application/octet-stream", false, ZF_DIR_FEED_FILES, MediaStore.Downloads.EXTERNAL_CONTENT_URI)
        }
      } else {
        val base = Environment.getExternalStoragePublicDirectory(if (kind == 3) Environment.DIRECTORY_MUSIC else Environment.DIRECTORY_DOWNLOADS)
        val dir = File(base, "Zetaria Feed")
        dir.mkdirs()
        val dest = File(dir, name)
        if (dest.exists() && dest.length() > 0L) {
          saved = true
        } else {
          val args = file.fileSource?.cryptoArgs
          if (args != null) {
            decryptCryptoFile(filePath, args, dest.absolutePath)
          } else {
            File(filePath).copyTo(dest)
          }
          saved = true
        }
      }
    }
  } catch (e: Exception) {
    Log.e(TAG, "zetaria feed save file: " + e.stackTraceToString())
  }
  if (!quiet) {
    withContext(Dispatchers.Main) {
      showToast(if (saved) (if (kind == 3) "Guardado en Música/Zetaria Feed" else "Guardado en Descargas/Zetaria Feed") else "No se pudo guardar")
    }
  }
}

/** ExoPlayer ajusta el video real (incluida su rotación), independientemente de la miniatura. */
@Composable
internal actual fun ZetariaFeedVideoSurface(player: VideoPlayer, onTap: () -> Unit) {
  Box(Modifier.fillMaxSize()) {
    AndroidView(
      factory = { context ->
        StyledPlayerView(context).apply {
          useController = false
          resizeMode = AspectRatioFrameLayout.RESIZE_MODE_FIT
          setKeepContentOnPlayerReset(true)
        }
      },
      modifier = Modifier.fillMaxSize(),
      onRelease = { it.player = null },
      update = { if (it.player !== player.player) it.player = player.player }
    )
    Box(Modifier.fillMaxSize().clickable(onClick = onTap))
  }
}
