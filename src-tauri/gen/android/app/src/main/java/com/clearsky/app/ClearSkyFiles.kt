package com.clearsky.app

import android.app.Activity
import android.content.ContentValues
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import android.util.Base64
import android.webkit.JavascriptInterface
import java.io.File
import java.io.FileOutputStream
import java.io.OutputStream
import java.util.UUID
import java.util.concurrent.ConcurrentHashMap

/**
 * Saves downloads into the phone's Downloads folder. Android's web view can't save a download (or a blob: link)
 * by itself, so the page hands the unlocked file over in pieces:
 *   id = ClearSkyFiles.begin(name, mime); ClearSkyFiles.append(id, base64) ... ; where = ClearSkyFiles.finish(id)
 *   ClearSkyFiles.abort(id) drops a half-written file. ClearSkyFiles.saveText(name, mime, text) does it in one go.
 * finish/saveText return where the file went ("" if it failed). Android 10 and later: Downloads/Clear Sky,
 * no storage permission needed. Older phones: this app's own Downloads folder.
 */
class ClearSkyFiles(private val activity: Activity) {
  private class Pending(val out: OutputStream, val uri: Uri?, val file: File?)
  private val open = ConcurrentHashMap<String, Pending>()

  private fun cleanName(name: String): String {
    val n = name.replace(Regex("[\\\\/:*?\"<>|\\p{Cntrl}]"), "_").trim().trimStart('.')
    return (if (n.isEmpty()) "download" else n).take(120)
  }

  @JavascriptInterface
  fun begin(name: String, mime: String): String {
    val safe = cleanName(name)
    val type = mime.ifBlank { "application/octet-stream" }
    return try {
      val p = if (Build.VERSION.SDK_INT >= 29) {
        val v = ContentValues().apply {
          put(MediaStore.Downloads.DISPLAY_NAME, safe)
          put(MediaStore.Downloads.MIME_TYPE, type)
          put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/Clear Sky")
          put(MediaStore.Downloads.IS_PENDING, 1)
        }
        val uri = activity.contentResolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v) ?: return ""
        val out = activity.contentResolver.openOutputStream(uri)
        if (out == null) { activity.contentResolver.delete(uri, null, null); return "" }
        Pending(out, uri, null)
      } else {
        val dir = activity.getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS) ?: return ""
        dir.mkdirs()
        var f = File(dir, safe)
        var i = 1
        while (f.exists()) { f = File(dir, safe.substringBeforeLast('.') + " ($i)" + (if (safe.contains('.')) "." + safe.substringAfterLast('.') else "")); i++ }
        Pending(FileOutputStream(f), null, f)
      }
      val id = UUID.randomUUID().toString()
      open[id] = p
      id
    } catch (e: Exception) { "" }
  }

  private fun write(id: String, bytes: ByteArray): Boolean {
    val p = open[id] ?: return false
    return try { p.out.write(bytes); true } catch (e: Exception) { false }
  }

  @JavascriptInterface
  fun append(id: String, b64: String): Boolean =
    try { write(id, Base64.decode(b64, Base64.DEFAULT)) } catch (e: IllegalArgumentException) { false }

  @JavascriptInterface
  fun finish(id: String): String {
    val p = open.remove(id) ?: return ""
    return try {
      p.out.close()
      if (p.uri != null) {
        activity.contentResolver.update(p.uri, ContentValues().apply { put(MediaStore.Downloads.IS_PENDING, 0) }, null, null)
        "Downloads/Clear Sky"
      } else "this app's Downloads folder"
    } catch (e: Exception) { drop(p); "" }
  }

  @JavascriptInterface
  fun abort(id: String) { open.remove(id)?.let { drop(it) } }

  private fun drop(p: Pending) {
    try { p.out.close() } catch (e: Exception) { /* already closed */ }
    try { if (p.uri != null) activity.contentResolver.delete(p.uri, null, null) else p.file?.delete() } catch (e: Exception) { /* nothing to drop */ }
  }

  @JavascriptInterface
  fun saveText(name: String, mime: String, text: String): String {
    val id = begin(name, mime)
    if (id.isEmpty()) return ""
    return if (write(id, text.toByteArray(Charsets.UTF_8))) finish(id) else { abort(id); "" }
  }
}
