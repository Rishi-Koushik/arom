package com.echidnassource.host

import android.Manifest
import android.app.Activity
import android.content.ContentValues
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.os.PowerManager
import android.os.StatFs
import android.provider.MediaStore
import android.provider.Settings
import android.webkit.JavascriptInterface
import android.webkit.WebView
import org.json.JSONObject
import java.io.File

/**
 * The page's way to the phone's host agent: window.EchidnaHost.
 * Quick calls return a string at once; calls that reach the network reply later through
 * window.__hostCb(id, ok, message). Nothing here ever returns the host token.
 */
class HostBridge(private val activity: Activity, private val web: WebView) {
  private val agent = HostAgent.get(activity)

  private fun reply(id: String, ok: Boolean, data: String) {
    val js = "window.__hostCb && window.__hostCb(${JSONObject.quote(id)}, $ok, ${JSONObject.quote(data)})"
    web.post { web.evaluateJavascript(js, null) }
  }

  private fun later(id: String, work: () -> String?) {
    Thread {
      try { val e = work(); reply(id, e == null, e ?: "") }
      catch (e: Exception) { reply(id, false, "${e.javaClass.simpleName}: ${e.message ?: ""}") }
    }.start()
  }

  /** The agent's status (like the Python agent's /health), or "" while hosting is stopped. */
  @JavascriptInterface fun health(): String = if (HostService.alive) agent.health()?.toString() ?: "" else ""

  /** Who this phone hosts as (no token), or "" before it has joined. */
  @JavascriptInterface fun identity(): String = agent.publicIdentity()?.toString() ?: ""

  @JavascriptInterface fun settings(): String = agent.settingsJson().toString()

  /** Free and total bytes where the pieces are kept (the app's private storage). */
  @JavascriptInterface fun space(): String {
    val s = StatFs(activity.filesDir.path)
    return JSONObject().put("free", s.availableBytes).put("total", s.totalBytes).toString()
  }

  /** Join the network: {server, key, name, owner, capacity_bytes, schedule}. The key is used once, never kept. */
  @JavascriptInterface fun join(id: String, json: String) = later(id) {
    val j = JSONObject(json)
    agent.join(j.getString("server"), j.optString("key"), j.getString("name"), j.optString("owner"),
      j.getLong("capacity_bytes"), j.getJSONObject("schedule"))
  }

  @JavascriptInterface fun start(): String {
    if (!agent.hasIdentity()) return "This phone isn't set up as a host yet."
    agent.setHosting(true)
    return try { HostService.start(activity); "" } catch (e: Exception) { "Android didn't let hosting start: ${e.message ?: e.javaClass.simpleName}" }
  }

  @JavascriptInterface fun stop() { agent.setHosting(false); HostService.stop(activity) }

  /** Hosting was on when the app was last used (so opening the app starts it again). */
  @JavascriptInterface fun wantsHosting(): Boolean = agent.wantsHosting()

  @JavascriptInterface fun setOn(on: Boolean) = agent.setForced(!on)

  @JavascriptInterface fun setConditions(charger: Boolean, wifi: Boolean) = agent.setConditions(charger, wifi)

  /** {capacity_bytes?, schedule?}: hours go to the network first; space is checked against what's stored. */
  @JavascriptInterface fun update(id: String, json: String) = later(id) {
    val j = JSONObject(json)
    agent.update(if (j.has("capacity_bytes")) j.getLong("capacity_bytes") else null, j.optJSONObject("schedule"))
  }

  /** Leave properly (the network moves this phone's pieces first). Call forget() once the network says it left. */
  @JavascriptInterface fun leave(id: String) = later(id) { agent.leave() }

  @JavascriptInterface fun forget() { HostService.stop(activity); agent.forget() }

  /** Save a small text file ("Download my data") to Downloads: Android's web view can't save downloads itself.
   *  Returns where it went, or "" if it couldn't. */
  @JavascriptInterface fun saveText(name: String, mime: String, text: String): String = try {
    val safe = name.replace(Regex("[^A-Za-z0-9._-]"), "_").take(80).ifBlank { "echidnas-source.txt" }
    if (Build.VERSION.SDK_INT >= 29) {
      val r = activity.contentResolver
      val v = ContentValues().apply {
        put(MediaStore.Downloads.DISPLAY_NAME, safe); put(MediaStore.Downloads.MIME_TYPE, mime); put(MediaStore.Downloads.IS_PENDING, 1)
      }
      val uri = r.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v) ?: throw IllegalStateException("no Downloads folder")
      r.openOutputStream(uri)!!.use { it.write(text.toByteArray()) }
      v.clear(); v.put(MediaStore.Downloads.IS_PENDING, 0); r.update(uri, v, null, null)
      "Downloads"
    } else {
      val d = activity.getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS) ?: activity.filesDir
      File(d, safe).writeText(text); d.path
    }
  } catch (e: Exception) { "" }

  @JavascriptInterface fun askNotifications() {
    if (Build.VERSION.SDK_INT >= 33 &&
        activity.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
      activity.runOnUiThread { activity.requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 4712) }
    }
  }

  /** True when Android won't hold hosting back to save battery (needed to host with the screen off on battery). */
  @JavascriptInterface fun batteryFree(): Boolean =
    activity.getSystemService(PowerManager::class.java)?.isIgnoringBatteryOptimizations(activity.packageName) ?: false

  /** Android's own "allow in the background" question; the person decides there. */
  @JavascriptInterface fun openBatterySettings() {
    activity.runOnUiThread {
      try {
        activity.startActivity(Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:" + activity.packageName)))
      } catch (e: Exception) {
        try { activity.startActivity(Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS)) } catch (x: Exception) { /* nothing to open */ }
      }
    }
  }
}
