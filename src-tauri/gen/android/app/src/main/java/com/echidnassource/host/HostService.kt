package com.echidnassource.host

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.os.PowerManager

/**
 * Keeps the phone's host agent (HostAgent) running when the app is closed or the screen is off.
 * A foreground service with its own notification: Android lets it run, and the person can always see it.
 * A partial wake lock keeps the CPU awake for heartbeats and the network's requests while it runs.
 */
class HostService : Service() {
  companion object {
    private const val CHANNEL = "hosting"
    private const val NOTE_ID = 7
    @Volatile var alive = false
      private set

    fun start(c: Context) {
      val i = Intent(c, HostService::class.java)
      if (Build.VERSION.SDK_INT >= 26) c.startForegroundService(i) else c.startService(i)
    }

    fun stop(c: Context) { c.stopService(Intent(c, HostService::class.java)) }
  }

  private var wake: PowerManager.WakeLock? = null

  override fun onBind(intent: Intent?): IBinder? = null

  override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
    val agent = HostAgent.get(this)
    if (!agent.hasIdentity()) { stopSelf(); return START_NOT_STICKY }
    if (Build.VERSION.SDK_INT >= 26) {
      getSystemService(NotificationManager::class.java).createNotificationChannel(
        NotificationChannel(CHANNEL, "Hosting", NotificationManager.IMPORTANCE_LOW).apply {
          description = "Shows while this phone keeps locked pieces for the network"
        })
    }
    val n = note(agent)
    if (Build.VERSION.SDK_INT >= 34) startForeground(NOTE_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
    else startForeground(NOTE_ID, n)
    if (wake == null) {
      wake = (getSystemService(POWER_SERVICE) as PowerManager).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "echidna:hosting")
        .apply { setReferenceCounted(false); acquire() }
    }
    agent.onChange = {
      try { getSystemService(NotificationManager::class.java).notify(NOTE_ID, note(agent)) } catch (e: Exception) { /* fine */ }
    }
    agent.start()
    alive = true
    return START_STICKY
  }

  override fun onDestroy() {
    alive = false
    val agent = HostAgent.get(this)
    agent.onChange = null
    agent.stop()
    wake?.let { if (it.isHeld) it.release() }
    wake = null
    super.onDestroy()
  }

  private fun note(a: HostAgent): Notification {
    val h = a.health()
    val text = when {
      h == null -> "Not set up"
      a.isOn() -> "Hosting · ${h.optInt("replicas")} locked piece${if (h.optInt("replicas") == 1) "" else "s"}"
      else -> "Paused · " + a.why()
    }
    val open = PendingIntent.getActivity(this, 0,
      Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP), PendingIntent.FLAG_IMMUTABLE)
    val b = if (Build.VERSION.SDK_INT >= 26) Notification.Builder(this, CHANNEL) else Notification.Builder(this)
    return b.setContentTitle("Echidna’s Source")
      .setContentText(text)
      .setSmallIcon(android.R.drawable.stat_notify_sync)
      .setContentIntent(open)
      .setOngoing(true)
      .build()
  }
}
