package com.clearsky.app

import android.app.Activity
import android.hardware.biometrics.BiometricManager
import android.hardware.biometrics.BiometricPrompt
import android.os.CancellationSignal
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import android.webkit.JavascriptInterface
import android.webkit.WebView
import org.json.JSONObject
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * Fingerprint unlock for AROM. The account keys are sealed with an Android Keystore key that can only be used
 * after a fingerprint (per use). Only the sealed blob is stored by the page; the key never leaves the secure hardware.
 * JS: AROMBio.available() / AROMBio.seal(id, secret) / AROMBio.open(id, blob) / AROMBio.clear()
 * Results come back through window.__bioCb(id, ok, data).
 */
class Bio(private val activity: Activity, private val web: WebView) {
  private val alias = "arom_bio_key"

  private fun reply(id: String, ok: Boolean, data: String) {
    val js = "window.__bioCb && window.__bioCb(${JSONObject.quote(id)}, $ok, ${JSONObject.quote(data)})"
    web.post { web.evaluateJavascript(js, null) }
  }

  @JavascriptInterface
  fun available(): Boolean {
    val bm = activity.getSystemService(BiometricManager::class.java) ?: return false
    return bm.canAuthenticate(BiometricManager.Authenticators.BIOMETRIC_STRONG) == BiometricManager.BIOMETRIC_SUCCESS
  }

  private fun key(create: Boolean): SecretKey? {
    val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
    if (create) {
      ks.deleteEntry(alias)
      val spec = KeyGenParameterSpec.Builder(alias, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
        .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
        .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
        .setKeySize(256)
        .setUserAuthenticationRequired(true)
        .setUserAuthenticationParameters(0, KeyProperties.AUTH_BIOMETRIC_STRONG)
        .setInvalidatedByBiometricEnrollment(true)
        .build()
      return KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore").apply { init(spec) }.generateKey()
    }
    return ks.getKey(alias, null) as? SecretKey
  }

  private fun prompt(id: String, cipher: Cipher, title: String, done: (Cipher) -> String) {
    activity.runOnUiThread {
      val signal = CancellationSignal()
      val p = BiometricPrompt.Builder(activity)
        .setTitle(title)
        .setSubtitle("AROM")
        .setNegativeButton("Use password", activity.mainExecutor) { _, _ -> reply(id, false, "cancelled") }
        .build()
      p.authenticate(BiometricPrompt.CryptoObject(cipher), signal, activity.mainExecutor, object : BiometricPrompt.AuthenticationCallback() {
        override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult) {
          try { reply(id, true, done(result.cryptoObject!!.cipher!!)) } catch (e: Exception) { reply(id, false, "crypto: " + e.message) }
        }
        override fun onAuthenticationError(code: Int, msg: CharSequence?) { reply(id, false, msg?.toString() ?: "error") }
      })
    }
  }

  /** Seal `secret` behind the fingerprint. Replies with "iv:ciphertext" (base64). */
  @JavascriptInterface
  fun seal(id: String, secret: String) {
    try {
      val c = Cipher.getInstance("AES/GCM/NoPadding").apply { init(Cipher.ENCRYPT_MODE, key(true)) }
      prompt(id, c, "Turn on fingerprint unlock") { cc ->
        val ct = cc.doFinal(secret.toByteArray(Charsets.UTF_8))
        Base64.encodeToString(cc.iv, Base64.NO_WRAP) + ":" + Base64.encodeToString(ct, Base64.NO_WRAP)
      }
    } catch (e: Exception) { reply(id, false, "setup: " + e.message) }
  }

  /** Open a blob made by seal(). Replies with the secret. */
  @JavascriptInterface
  fun open(id: String, blob: String) {
    try {
      val (iv, ct) = blob.split(":").let { Base64.decode(it[0], Base64.NO_WRAP) to Base64.decode(it[1], Base64.NO_WRAP) }
      val k = key(false) ?: return reply(id, false, "no key")
      val c = Cipher.getInstance("AES/GCM/NoPadding").apply { init(Cipher.DECRYPT_MODE, k, GCMParameterSpec(128, iv)) }
      prompt(id, c, "Unlock AROM") { cc -> String(cc.doFinal(ct), Charsets.UTF_8) }
    } catch (e: Exception) { reply(id, false, "open: " + e.message) }
  }

  /** Just check the fingerprint (no keys): used by the PIN app lock. */
  @JavascriptInterface
  fun verify(id: String) {
    activity.runOnUiThread {
      try {
        val p = BiometricPrompt.Builder(activity)
          .setTitle("Unlock AROM")
          .setSubtitle("Use your fingerprint instead of the PIN")
          .setNegativeButton("Use PIN", activity.mainExecutor) { _, _ -> reply(id, false, "cancelled") }
          .build()
        p.authenticate(CancellationSignal(), activity.mainExecutor, object : BiometricPrompt.AuthenticationCallback() {
          override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult) { reply(id, true, "ok") }
          override fun onAuthenticationError(code: Int, msg: CharSequence?) { reply(id, false, msg?.toString() ?: "error") }
        })
      } catch (e: Exception) { reply(id, false, "verify: " + e.message) }
    }
  }

  @JavascriptInterface
  fun clear() {
    try { KeyStore.getInstance("AndroidKeyStore").apply { load(null) }.deleteEntry(alias) } catch (_: Exception) {}
  }
}
