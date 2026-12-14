package com.echidnassource.host

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/**
 * Starts hosting again after the phone restarts or the app is updated, if it was switched on.
 * Android allows a foreground service to start from these two broadcasts. Nothing starts for a phone
 * that never joined, or one whose owner switched hosting off.
 */
class BootReceiver : BroadcastReceiver() {
  override fun onReceive(c: Context, i: Intent) {
    if (i.action != Intent.ACTION_BOOT_COMPLETED && i.action != Intent.ACTION_MY_PACKAGE_REPLACED) return
    val agent = HostAgent.get(c)
    if (!agent.hasIdentity() || !agent.wantsHosting()) return
    try { HostService.start(c) } catch (e: Exception) { /* Android said no: opening the app starts it */ }
  }
}
