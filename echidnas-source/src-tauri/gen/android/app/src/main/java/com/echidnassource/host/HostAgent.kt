package com.echidnassource.host

import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.BatteryManager
import android.os.SystemClock
import android.util.Base64
import android.util.Log
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.io.RandomAccessFile
import java.net.HttpURLConnection
import java.net.URL
import java.nio.ByteBuffer
import java.security.MessageDigest
import java.time.LocalDateTime
import java.time.OffsetDateTime
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter
import java.util.concurrent.Executors
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit

/**
 * Echidna's Source on a phone: the same job as `python -m provider --advertise-host relay` (Project1
 * provider/agent.py), built into the app because a phone has no Python.
 *
 * CONTRACT-CHANGES #11: every connection goes out from the phone to the network (heartbeats, and a long poll
 * that brings the network's requests in), so it hosts from any Wi-Fi, a hotspot or mobile data.
 * - heartbeat every 3 s while on; the network's clock decides "inside the hours" (GET /api/clock)
 * - PUT/GET/DELETE /replicas/{id} and POST /audit, answered exactly like the Python agent
 * - only encrypted BZ1 containers are kept; sha256 and the Merkle root are checked before a copy is accepted
 * - the host token stays in this process and in the app's private folder: the page never sees it
 */
class HostAgent private constructor(private val ctx: Context) {
  companion object {
    const val TAG = "EchidnaHost"
    private const val LEAF = 1024
    private const val CHUNK = 1 shl 16
    private const val HEARTBEAT_MS = 3000L
    private val IST: ZoneOffset = ZoneOffset.ofHoursMinutes(5, 30)
    private val HEX32 = Regex("^[0-9a-f]{32}$")
    private val HEX64 = Regex("^[0-9a-f]{64}$")
    private val DAYS = listOf("mon", "tue", "wed", "thu", "fri", "sat", "sun")
    private val BZ1_MAGIC = byteArrayOf(0x42, 0x5A, 0x31, 0x00)
    private val DAMAGING = setOf("tamper", "bitrot", "wipe")

    @Volatile private var inst: HostAgent? = null
    fun get(c: Context): HostAgent = inst ?: synchronized(this) { inst ?: HostAgent(c.applicationContext).also { inst = it } }
  }

  private val dir = File(ctx.filesDir, "host").apply { mkdirs() }
  private val repDir = File(dir, "replicas").apply { mkdirs() }
  private val identFile = File(dir, "provider.json")
  private val settingsFile = File(dir, "settings.json")
  private val settings: JSONObject = readJson(settingsFile) ?: JSONObject()

  @Volatile private var identity: JSONObject? = readJson(identFile)
  @Volatile var usedBytes: Long = scanUsed(); private set
  @Volatile private var running = false
  @Volatile private var gen = 0
  private val kick = LinkedBlockingQueue<Int>()
  // Two pools: spot-checks, health and the rest; and copies moving in or out (/replicas/...). Handing a task to a pool
  // never blocks, so the relay loop keeps polling and a slow copy never holds up a spot-check.
  private val pool = Executors.newFixedThreadPool(4)
  private val copyPool = Executors.newFixedThreadPool(3)
  private val trees = object : LinkedHashMap<String, List<List<ByteArray>>>(16, 0.75f, true) {
    override fun removeEldestEntry(eldest: MutableMap.MutableEntry<String, List<List<ByteArray>>>?) = size > 8
  }

  // the network's clock (a demo network runs it fast); real networks: real time in IST
  @Volatile private var clockSim: OffsetDateTime? = null
  @Volatile private var clockSpeed = 1.0
  @Volatile private var clockPaused = false
  @Volatile private var clockAt = 0L
  @Volatile private var demoMode: Boolean? = null
  @Volatile private var coordOk: Boolean? = null
  @Volatile private var lastError = ""
  @Volatile private var received = 0
  @Volatile private var served = 0
  @Volatile private var checks = 0

  /** Called when something the notification shows changes (on/off, copies). */
  @Volatile var onChange: (() -> Unit)? = null

  // ------------------------------------------------------------------ identity + settings

  fun hasIdentity() = identity != null
  private val pid get() = identity!!.getString("provider_id")
  private val token get() = identity!!.getString("provider_token")
  private val server get() = identity!!.getString("coordinator").trimEnd('/')
  private val capacity get() = identity?.optLong("capacity_bytes", 0L) ?: 0L
  private val schedule get() = identity?.optJSONObject("schedule") ?: JSONObject()

  /** Who this host is, without the token: safe to give to the page. */
  fun publicIdentity(): JSONObject? {
    val id = identity ?: return null
    return JSONObject().put("provider_id", id.getString("provider_id")).put("name", id.optString("name"))
      .put("owner_name", id.optString("owner_name")).put("coordinator", id.optString("coordinator"))
      .put("capacity_bytes", id.optLong("capacity_bytes")).put("schedule", id.optJSONObject("schedule") ?: JSONObject())
  }

  fun settingsJson(): JSONObject = synchronized(settings) {
    JSONObject().put("forced_off", settings.optBoolean("forced_off")).put("charger_only", settings.optBoolean("charger_only"))
      .put("wifi_only", settings.optBoolean("wifi_only")).put("hosting", settings.optBoolean("hosting"))
  }

  private fun setSetting(k: String, v: Boolean) {
    synchronized(settings) { settings.put(k, v); writeJson(settingsFile, settings) }
    kick.offer(1); onChange?.invoke()
  }

  fun setForced(off: Boolean) = setSetting("forced_off", off)
  fun setConditions(charger: Boolean, wifi: Boolean) { setSetting("charger_only", charger); setSetting("wifi_only", wifi) }
  fun setHosting(on: Boolean) = setSetting("hosting", on)
  fun wantsHosting() = synchronized(settings) { settings.optBoolean("hosting") }
  private fun forcedOff() = synchronized(settings) { settings.optBoolean("forced_off") }

  // ------------------------------------------------------------------ clock, hours, on/off

  fun simNow(): OffsetDateTime {
    val s = clockSim ?: return OffsetDateTime.now(IST)
    if (clockPaused) return s
    val ms = ((SystemClock.elapsedRealtime() - clockAt) * clockSpeed).toLong()
    return s.plusNanos(ms * 1_000_000L)
  }

  private fun parseTime(s: String): OffsetDateTime =
    try { OffsetDateTime.parse(s) } catch (e: Exception) { LocalDateTime.parse(s).atOffset(IST) }

  private fun syncClock(): Boolean {
    if (identity == null) return false
    val r = try { http("GET", "$server/api/clock", timeoutMs = 5000) } catch (e: Exception) {
      coord(false, "can't reach the network (${e.javaClass.simpleName})"); return false
    }
    if (r.code != 200) return false
    try {
      val b = JSONObject(String(r.body))
      clockSim = parseTime(b.getString("sim_now")); clockSpeed = b.optDouble("speed", 1.0)
      clockPaused = b.optBoolean("paused", false); clockAt = SystemClock.elapsedRealtime()
      if (b.has("demo_mode") && !b.isNull("demo_mode")) demoMode = b.optBoolean("demo_mode")
    } catch (e: Exception) { return false }
    return true
  }

  private fun minutes(t: String): Int { val p = t.trim().split(":"); return p[0].toInt() * 60 + p[1].toInt() }

  /** Same 15-minute week mask as placement.is_online. */
  fun scheduledOnline(): Boolean {
    val now = simNow().withOffsetSameInstant(IST)
    val slot = (now.dayOfWeek.value - 1) * 96 + (now.hour * 60 + now.minute) / 15
    val ws = schedule.optJSONArray("windows") ?: return false
    for (i in 0 until ws.length()) {
      val w = ws.optJSONObject(i) ?: continue
      val s = try { minutes(w.getString("start")) / 15 } catch (e: Exception) { continue }
      val e = try { minutes(w.getString("end")) / 15 } catch (e: Exception) { continue }
      val len = if (e > s) e - s else 96 - s + e
      val days = w.optJSONArray("days") ?: continue
      for (j in 0 until days.length()) {
        val d = days.optString(j).lowercase().take(3)
        val list = if (d == "*") (0..6).toList() else DAYS.indexOf(d).let { if (it >= 0) listOf(it) else emptyList() }
        for (di in list) {
          val off = ((slot - (di * 96 + s)) % 672 + 672) % 672
          if (off < len) return true
        }
      }
    }
    return false
  }

  /** "" when the phone may host now, else why it's waiting (the app's "Only while charging" / "Only on Wi-Fi"). */
  fun conditionWait(): String {
    val (charger, wifi) = synchronized(settings) { Pair(settings.optBoolean("charger_only"), settings.optBoolean("wifi_only")) }
    if (charger && !charging()) return "Waiting for the charger"
    if (wifi && !unmetered()) return "Waiting for Wi-Fi"
    return ""
  }

  private fun charging(): Boolean = try { ctx.getSystemService(BatteryManager::class.java)?.isCharging ?: true } catch (e: Exception) { true }

  private fun unmetered(): Boolean = try {
    val cm = ctx.getSystemService(ConnectivityManager::class.java)
    val caps = cm?.getNetworkCapabilities(cm.activeNetwork)
    caps != null && caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_METERED)
  } catch (e: Exception) { false }

  fun isOn(): Boolean = identity != null && !forcedOff() && scheduledOnline() && conditionWait().isEmpty()

  fun why(): String {
    if (forcedOff()) return "switched off"
    if (!scheduledOnline()) return "outside its usage hours"
    val c = conditionWait()
    return if (c.isNotEmpty()) c.lowercase() else "inside its usage hours"
  }

  private fun coord(ok: Boolean, msg: String) {
    if (coordOk != ok) { coordOk = ok; if (ok) Log.i(TAG, msg) else Log.w(TAG, msg) }
    lastError = if (ok) "" else msg
  }

  // ------------------------------------------------------------------ status for the page

  fun health(): JSONObject? {
    val id = identity ?: return null
    return JSONObject()
      .put("provider_id", id.getString("provider_id")).put("name", id.optString("name")).put("url", id.optString("url"))
      .put("on", running && isOn()).put("scheduled_online", scheduledOnline())
      .put("forced", if (forcedOff()) "offline" else JSONObject.NULL)
      .put("sim_now", simNow().withOffsetSameInstant(IST).withNano(0).format(DateTimeFormatter.ISO_OFFSET_DATE_TIME))
      .put("used_bytes", usedBytes).put("capacity_bytes", capacity).put("replicas", replicaIds().size)
      .put("running", running).put("waiting", conditionWait()).put("network_ok", coordOk == true)
      .put("last_error", lastError).put("received", received).put("served", served).put("checks", checks)
      .put("coordinator", id.optString("coordinator"))
  }

  // ------------------------------------------------------------------ joining, changing, leaving

  /** Register this phone (POST /api/providers/register, url "relay"). The key is only sent here, never saved. */
  fun join(serverUrl: String, key: String, name: String, owner: String, capacityBytes: Long, sched: JSONObject): String? {
    if (identity != null) return null
    val base = serverUrl.trim().trimEnd('/')
    val body = JSONObject().put("name", name).put("owner_name", owner.ifBlank { name }).put("device_type", "phone")
      .put("url", "relay").put("capacity_bytes", capacityBytes).put("schedule", sched)
    val hdr = mutableMapOf("Content-Type" to "application/json")
    if (key.isNotBlank()) hdr["X-Network-Key"] = key.trim()
    val r = try { http("POST", "$base/api/providers/register", hdr, body.toString().toByteArray(), 20000) } catch (e: Exception) {
      return "Can't reach the network at $base (${e.javaClass.simpleName})."
    }
    val j = try { JSONObject(String(r.body)) } catch (e: Exception) { JSONObject() }
    val err = j.optJSONObject("error")
    if (r.code == 403 && err?.optString("code") == "BAD_NETWORK_KEY")
      return if (key.isBlank()) "This network needs its network key." else "That network key is wrong."
    if (r.code != 201) return "The network said no (HTTP ${r.code})" + (err?.optString("message")?.let { ": $it" } ?: ".")
    val id = JSONObject().put("provider_id", j.getString("provider_id")).put("provider_token", j.getString("provider_token"))
      .put("name", name).put("owner_name", owner.ifBlank { name }).put("device_type", "phone").put("coordinator", base)
      .put("url", j.optString("url", "relay")).put("port", 0).put("schedule", j.getJSONObject("schedule"))
      .put("capacity_bytes", capacityBytes)
    writeJson(identFile, id)
    identity = id
    Log.i(TAG, "registered as host ${j.getString("provider_id")}")
    return null
  }

  /** New hours go to the network first (PUT /schedule) and are kept only if it accepts them; space is local. */
  fun update(capacityBytes: Long?, sched: JSONObject?): String? {
    val id = identity ?: return "This phone isn't set up as a host."
    if (sched != null) {
      val r = try {
        http("PUT", "$server/api/providers/$pid/schedule", mapOf("X-Provider-Token" to token, "Content-Type" to "application/json"),
          JSONObject().put("schedule", sched).toString().toByteArray(), 15000)
      } catch (e: Exception) { return "Can't reach the network, so your hours didn't change." }
      if (r.code != 200) return "The network kept your old hours (HTTP ${r.code})."
      id.put("schedule", JSONObject(String(r.body)).getJSONObject("schedule"))
    }
    if (capacityBytes != null) {
      if (capacityBytes < usedBytes) return "Can't offer less than what's already stored here."
      id.put("capacity_bytes", capacityBytes)
    }
    writeJson(identFile, id)
    kick.offer(1); onChange?.invoke()
    return null
  }

  /** Leave properly: the network copies this phone's pieces elsewhere (while it still answers), then removes them. */
  fun leave(): String? {
    if (identity == null) return null
    val r = try { http("POST", "$server/api/providers/$pid/exit", mapOf("X-Provider-Token" to token), null, 20000) }
            catch (e: Exception) { return "Can't reach the network (${e.javaClass.simpleName})." }
    return if (r.code == 200) null else "The network said no (HTTP ${r.code})."
  }

  /** After leaving: forget the host and delete everything it kept. */
  fun forget() {
    stop()
    repDir.listFiles()?.forEach { it.delete() }
    identFile.delete()
    identity = null
    usedBytes = 0
    synchronized(trees) { trees.clear() }
    setSetting("hosting", false)
  }

  // ------------------------------------------------------------------ running

  @Synchronized fun start() {
    if (running || identity == null) return
    running = true
    val g = ++gen
    val loops = listOf<Pair<String, (Int) -> Unit>>("clock" to { x -> clockLoop(x) }, "beat" to { x -> heartbeatLoop(x) }, "relay" to { x -> relayLoop(x) })
    for ((name, body) in loops) {
      Thread({ try { body(g) } catch (e: InterruptedException) { /* stopping */ } catch (e: Exception) { Log.e(TAG, "$name loop stopped", e) } }, "echidna-$name")
        .apply { isDaemon = true; start() }
    }
    Log.i(TAG, "${identity?.optString("name")} hosting through the network's relay (${why()})")
  }

  @Synchronized fun stop() {
    running = false
    gen++
    kick.offer(1)
  }

  private fun alive(g: Int) = running && g == gen

  private fun clockLoop(g: Int) {
    var wasOn: Boolean? = null
    var n = 0
    while (alive(g)) {
      if (n % 4 == 0 && syncClock()) coord(true, "connected to the network")
      val on = isOn()
      if (on != wasOn) {
        Log.i(TAG, "now ${if (on) "ON" else "OFF"} (${why()})")
        wasOn = on
        if (on) kick.offer(1)
        onChange?.invoke()
      }
      n++
      Thread.sleep(500)
    }
  }

  private fun heartbeatLoop(g: Int) {
    while (alive(g)) {
      if (isOn()) {
        try {
          val beat = JSONObject().put("used_bytes", usedBytes).put("capacity_bytes", capacity)
            .put("replica_ids", JSONArray(replicaIds())).put("scheduled_online", scheduledOnline()).put("url", "relay")
          val r = http("POST", "$server/api/providers/$pid/heartbeat",
            mapOf("X-Provider-Token" to token, "Content-Type" to "application/json"), beat.toString().toByteArray(), 6000)
          when (r.code) {
            200 -> coord(true, "connected to the network")
            404 -> coord(false, "the network doesn't know this phone any more")
            401 -> coord(false, "the network refused this phone's token")
            else -> coord(false, "the network refused a heartbeat (HTTP ${r.code})")
          }
        } catch (e: Exception) { coord(false, "can't reach the network (${e.javaClass.simpleName})") }
      }
      kick.poll(HEARTBEAT_MS, TimeUnit.MILLISECONDS)
    }
  }

  private fun relayLoop(g: Int) {
    var backoff = 1000L
    while (alive(g)) {
      if (!isOn()) { Thread.sleep(1000); continue }
      val r = try {
        http("POST", "$server/api/providers/$pid/relay/poll?wait=20", mapOf("X-Provider-Token" to token), null, 40000)
      } catch (e: Exception) {
        coord(false, "relay: can't reach the network (${e.javaClass.simpleName})")
        Thread.sleep(backoff); backoff = minOf(backoff * 2, 15000); continue
      }
      if (r.code != 200) { Thread.sleep(backoff); backoff = minOf(backoff * 2, 15000); continue }
      backoff = 1000
      val tasks = try { JSONObject(String(r.body)).optJSONArray("tasks") } catch (e: Exception) { null } ?: continue
      for (i in 0 until tasks.length()) {
        val t = tasks.optJSONObject(i) ?: continue
        val lane = if (t.optString("path").startsWith("/replicas/")) copyPool else pool
        lane.execute { try { runTask(t) } catch (e: Exception) { Log.w(TAG, "relay task failed", e) } }
      }
    }
  }

  // ------------------------------------------------------------------ the network's requests

  private class Reply(val status: Int, val headers: JSONObject = JSONObject(), val body: ByteArray = ByteArray(0), val file: File? = null)

  private fun json(status: Int, o: JSONObject) = Reply(status, JSONObject().put("content-type", "application/json"), o.toString().toByteArray())
  private fun err(status: Int, code: String, msg: String) = json(status, JSONObject().put("error", JSONObject().put("code", code).put("message", msg)))

  private fun runTask(t: JSONObject) {
    val tid = t.optString("id")
    if (tid.isEmpty() || identity == null) return
    val reply = try {
      handle(tid, t.optString("method", "GET").uppercase(), t.optString("path", "/").substringBefore("?"), t)
    } catch (e: Exception) {
      Log.w(TAG, "relay task $tid failed here", e)
      err(502, "HOST_ERROR", e.javaClass.simpleName)
    } ?: return
    try { postResult(tid, reply) } catch (e: Exception) { Log.w(TAG, "couldn't send relay result $tid (${e.javaClass.simpleName})") }
  }

  private fun header(t: JSONObject, name: String): String {
    val h = t.optJSONObject("headers") ?: return ""
    val it = h.keys()
    while (it.hasNext()) { val k = it.next(); if (k.equals(name, ignoreCase = true)) return h.optString(k) }
    return ""
  }

  private fun handle(tid: String, method: String, path: String, t: JSONObject): Reply? {
    val authed = MessageDigest.isEqual(header(t, "X-Provider-Token").toByteArray(), token.toByteArray())
    if (method == "GET" && path == "/health") return json(200, health() ?: JSONObject())
    if (path.startsWith("/replicas/")) {
      if (!authed) return err(401, "UNAUTHORIZED", "bad provider token")
      if (!isOn()) return err(503, "OFFLINE", "this device is off (${why()})")
      val fid = path.substringAfterLast("/")
      if (!HEX32.matches(fid)) return err(400, "BAD_REQUEST", "bad file id")
      return when (method) {
        "GET" -> getReplica(fid)
        "PUT" -> putReplica(tid, fid, t)
        "DELETE" -> deleteReplica(fid)
        else -> err(404, "NOT_FOUND", "unknown path")
      }
    }
    if (method == "POST" && path == "/audit") {
      if (!authed) return err(401, "UNAUTHORIZED", "bad provider token")
      if (!isOn()) return err(503, "OFFLINE", "this device is off (${why()})")
      val body = fetchBody(tid, t) ?: return null
      return audit(body)
    }
    if (method == "POST" && path.startsWith("/demo/")) {
      if (!authed) return err(401, "UNAUTHORIZED", "bad provider token")
      return demo(path.substringAfterLast("/"))
    }
    return err(404, "NOT_FOUND", "unknown path")
  }

  private fun fetchBody(tid: String, t: JSONObject): ByteArray? {
    if (!t.optBoolean("has_body")) return ByteArray(0)
    val r = http("GET", "$server/api/providers/$pid/relay/$tid/body", mapOf("X-Provider-Token" to token), null, 60000)
    return if (r.code == 200) r.body else null // gone: it timed out on the network's side
  }

  private fun paths(fid: String) = Pair(File(repDir, "$fid.bz1"), File(repDir, "$fid.leaves"))
  private fun readPath(fid: String) = File(repDir, "$fid.read")
  private fun scanUsed(): Long = repDir.listFiles { f -> f.name.endsWith(".bz1") }?.sumOf { it.length() } ?: 0L
  fun replicaIds(): List<String> = repDir.listFiles { f -> f.name.endsWith(".bz1") }?.map { it.name.removeSuffix(".bz1") }?.sorted() ?: emptyList()

  private fun forgetTree(fid: String) = synchronized(trees) { trees.remove(fid) }

  private fun saveReadHash(fid: String, v: String) {
    val x = v.trim().lowercase()
    if (HEX64.matches(x)) readPath(fid).writeText(x)
  }

  private fun getReplica(fid: String): Reply {
    val f = paths(fid).first
    if (!f.exists()) return err(404, "NOT_FOUND", "no such replica")
    served++
    return Reply(200, JSONObject().put("content-type", "application/octet-stream"), file = f)
  }

  private fun deleteReplica(fid: String): Reply {
    val (a, b) = paths(fid)
    a.delete(); b.delete(); readPath(fid).delete()
    forgetTree(fid)
    usedBytes = scanUsed()
    Log.i(TAG, "deleted replica $fid")
    onChange?.invoke()
    return Reply(204)
  }

  private fun putReplica(tid: String, fid: String, t: JSONObject): Reply? {
    val wantSha = header(t, "X-SHA256").lowercase()
    val wantRoot = header(t, "X-Merkle-Root").lowercase()
    val size = t.optLong("body_bytes", -1L)
    if (size < 0) return err(400, "BAD_REQUEST", "Content-Length is required")
    val (final, side) = paths(fid)
    if (final.exists() && wantSha.isNotEmpty() && final.length() == size && sha256File(final) == wantSha) {
      saveReadHash(fid, header(t, "X-Read-Hash"))
      return json(200, JSONObject().put("stored_bytes", size))
    }
    if (usedBytes + size > capacity) return err(507, "INSUFFICIENT_SPACE", "not enough space offered on this device")
    val tmp = File(repDir, "$fid.bz1.tmp")
    val c = open("GET", "$server/api/providers/$pid/relay/$tid/body", mapOf("X-Provider-Token" to token), null, 600000)
    try {
      if (c.responseCode != 200) return null
      val sha = MessageDigest.getInstance("SHA-256")
      val leaves = ByteArrayOutputStream()
      val leafBuf = ByteArray(LEAF)
      var leafN = 0
      var got = 0L
      c.inputStream.use { ins ->
        FileOutputStream(tmp).use { out ->
          val buf = ByteArray(CHUNK)
          while (true) {
            val n = ins.read(buf)
            if (n < 0) break
            got += n
            sha.update(buf, 0, n)
            out.write(buf, 0, n)
            var o = 0
            while (o < n) {
              val k = minOf(LEAF - leafN, n - o)
              System.arraycopy(buf, o, leafBuf, leafN, k)
              leafN += k; o += k
              if (leafN == LEAF) { leaves.write(leafHash(leafBuf, LEAF)); leafN = 0 }
            }
          }
        }
      }
      if (leafN > 0) leaves.write(leafHash(leafBuf, leafN))
      if (got != size) { tmp.delete(); return err(400, "BAD_REQUEST", "upload cut short") }
      val head = ByteArray(32)
      val headN = FileInputStream(tmp).use { it.read(head) }
      if (headN < 32 || !bz1Ok(head, size)) { tmp.delete(); return err(400, "BAD_CONTAINER", "only encrypted BZ1 containers are stored") }
      val lv = leaves.toByteArray()
      if (lv.isEmpty() || hex(sha.digest()) != wantSha) { tmp.delete(); return err(400, "BAD_HASH", "sha256 doesn't match X-SHA256") }
      if (hex(levels(lv).last()[0]) != wantRoot) { tmp.delete(); return err(400, "BAD_HASH", "Merkle root doesn't match X-Merkle-Root") }
      side.writeBytes(lv)
      saveReadHash(fid, header(t, "X-Read-Hash"))
      if (!tmp.renameTo(final)) { final.delete(); if (!tmp.renameTo(final)) { tmp.delete(); return err(500, "HOST_ERROR", "couldn't save the copy") } }
    } catch (e: Exception) {
      tmp.delete(); throw e
    } finally {
      c.disconnect()
    }
    forgetTree(fid)
    usedBytes = scanUsed()
    received++
    Log.i(TAG, "stored replica $fid ($size bytes)")
    onChange?.invoke()
    return json(201, JSONObject().put("stored_bytes", size))
  }

  private fun audit(raw: ByteArray): Reply {
    val b = try { JSONObject(String(raw)) } catch (e: Exception) { return err(400, "BAD_REQUEST", "send file_id, leaves and nonce") }
    val fid = b.optString("file_id")
    val idx = b.optJSONArray("leaves")
    if (!b.has("nonce") || idx == null || fid.isEmpty()) return err(400, "BAD_REQUEST", "send file_id, leaves and nonce")
    val nonce = b.get("nonce").toString()
    val (data, side) = paths(fid)
    if (!HEX32.matches(fid) || !data.exists() || !side.exists()) return err(404, "NOT_FOUND", "no such replica")
    val lv = tree(fid, side)
    val items = JSONArray()
    RandomAccessFile(data, "r").use { f ->
      val len = f.length()
      for (k in 0 until idx.length()) {
        val i = idx.getInt(k)
        if (i < 0 || i >= lv[0].size) return err(400, "BAD_REQUEST", "leaf $i out of range")
        val at = i.toLong() * LEAF
        val n = minOf(LEAF.toLong(), maxOf(0L, len - at)).toInt()
        val buf = ByteArray(n)
        f.seek(at); f.readFully(buf)
        items.put(JSONObject().put("leaf", i).put("leaf_b64", Base64.encodeToString(buf, Base64.NO_WRAP)).put("proof", proof(lv, i)))
      }
    }
    checks++
    return json(200, JSONObject().put("file_id", fid).put("nonce", nonce).put("items", items))
  }

  private fun demo(action: String): Reply {
    if (action in DAMAGING) {
      val why = if (demoMode == true) "copies on a phone can't be damaged on purpose" else "this network isn't in demo mode"
      return err(409, "NOT_DEMO_MODE", "$why, so copies can't be damaged on purpose")
    }
    return when (action) {
      "offline" -> { setForced(true); json(200, JSONObject().put("forced", "offline")) }
      "online" -> { setForced(false); json(200, JSONObject().put("forced", JSONObject.NULL)) }
      else -> err(400, "BAD_REQUEST", "unknown demo action")
    }
  }

  private fun postResult(tid: String, r: Reply) {
    val c = URL("$server/api/providers/$pid/relay/$tid/result").openConnection() as HttpURLConnection
    try {
      c.requestMethod = "POST"; c.doOutput = true; c.useCaches = false
      c.connectTimeout = 15000; c.readTimeout = 600000
      c.setRequestProperty("X-Provider-Token", token)
      c.setRequestProperty("X-Relay-Status", r.status.toString())
      c.setRequestProperty("X-Relay-Headers", r.headers.toString())
      c.setRequestProperty("Content-Type", "application/octet-stream")
      val f = r.file
      c.setFixedLengthStreamingMode(f?.length() ?: r.body.size.toLong())
      c.outputStream.use { out -> if (f != null) FileInputStream(f).use { it.copyTo(out, CHUNK) } else out.write(r.body) }
      c.responseCode
    } finally { c.disconnect() }
  }

  // ------------------------------------------------------------------ Merkle tree (shared/merkle.py)

  private fun sha(vararg parts: ByteArray): ByteArray {
    val d = MessageDigest.getInstance("SHA-256")
    for (p in parts) d.update(p)
    return d.digest()
  }

  private fun leafHash(buf: ByteArray, n: Int): ByteArray {
    val d = MessageDigest.getInstance("SHA-256")
    d.update(0.toByte()); d.update(buf, 0, n)
    return d.digest()
  }

  /** All levels, leaves first; an odd node is promoted unchanged. */
  private fun levels(leafBytes: ByteArray): List<List<ByteArray>> {
    var cur = (0 until leafBytes.size / 32).map { leafBytes.copyOfRange(it * 32, it * 32 + 32) }
    val out = mutableListOf(cur)
    while (cur.size > 1) {
      val nxt = ArrayList<ByteArray>((cur.size + 1) / 2)
      var i = 0
      while (i + 1 < cur.size) { nxt.add(sha(byteArrayOf(0x01), cur[i], cur[i + 1])); i += 2 }
      if (cur.size % 2 == 1) nxt.add(cur.last())
      out.add(nxt); cur = nxt
    }
    return out
  }

  private fun tree(fid: String, side: File): List<List<ByteArray>> {
    synchronized(trees) { trees[fid]?.let { return it } }
    val lv = levels(side.readBytes())
    synchronized(trees) { trees[fid] = lv }
    return lv
  }

  private fun proof(lv: List<List<ByteArray>>, index: Int): JSONArray {
    val p = JSONArray()
    var i = index
    for (level in lv.dropLast(1)) {
      if (i % 2 == 1) p.put(JSONArray().put("L").put(hex(level[i - 1])))
      else if (i + 1 < level.size) p.put(JSONArray().put("R").put(hex(level[i + 1])))
      i /= 2
    }
    return p
  }

  /** Right magic/version and a length that matches the header, like provider.agent.bz1_container_ok. */
  private fun bz1Ok(head: ByteArray, size: Long): Boolean {
    if (head.size < 32 || !head.copyOfRange(0, 4).contentEquals(BZ1_MAGIC) || head[4].toInt() != 1) return false
    val bb = ByteBuffer.wrap(head, 8, 16)
    val chunk = bb.int.toLong() and 0xffffffffL
    val plain = bb.long
    val count = bb.int.toLong() and 0xffffffffL
    if (chunk <= 0 || plain < 0) return false
    return count == maxOf(1L, (plain + chunk - 1) / chunk) && size == 32 + count * 28 + plain
  }

  // ------------------------------------------------------------------ small helpers

  private fun hex(b: ByteArray): String {
    val sb = StringBuilder(b.size * 2)
    for (x in b) sb.append(String.format("%02x", x.toInt() and 0xff))
    return sb.toString()
  }

  private fun sha256File(f: File): String {
    val d = MessageDigest.getInstance("SHA-256")
    FileInputStream(f).use { ins -> val buf = ByteArray(CHUNK); while (true) { val n = ins.read(buf); if (n < 0) break; d.update(buf, 0, n) } }
    return hex(d.digest())
  }

  private class Resp(val code: Int, val body: ByteArray)

  private fun open(method: String, url: String, headers: Map<String, String>, body: ByteArray?, timeoutMs: Int): HttpURLConnection {
    val c = URL(url).openConnection() as HttpURLConnection
    c.requestMethod = method
    c.connectTimeout = minOf(15000, timeoutMs)
    c.readTimeout = timeoutMs
    c.instanceFollowRedirects = false
    c.useCaches = false
    for ((k, v) in headers) c.setRequestProperty(k, v)
    if (body != null || method == "POST" || method == "PUT") {
      val b = body ?: ByteArray(0)
      c.doOutput = true
      c.setFixedLengthStreamingMode(b.size)
      c.outputStream.use { it.write(b) }
    }
    return c
  }

  private fun http(method: String, url: String, headers: Map<String, String> = emptyMap(), body: ByteArray? = null, timeoutMs: Int = 10000): Resp {
    val c = open(method, url, headers, body, timeoutMs)
    try {
      val code = c.responseCode
      val s = if (code >= 400) c.errorStream else c.inputStream
      return Resp(code, s?.use { it.readBytes() } ?: ByteArray(0))
    } finally { c.disconnect() }
  }

  private fun readJson(f: File): JSONObject? = try { if (f.exists()) JSONObject(f.readText()) else null } catch (e: Exception) { null }

  private fun writeJson(f: File, o: JSONObject) {
    val tmp = File(f.path + ".tmp")
    tmp.writeText(o.toString(2))
    if (!tmp.renameTo(f)) { f.delete(); tmp.renameTo(f) }
  }
}
