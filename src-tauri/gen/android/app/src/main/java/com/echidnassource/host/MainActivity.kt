package com.echidnassource.host

import android.os.Bundle
import android.webkit.WebView
import androidx.activity.enableEdgeToEdge

class MainActivity : TauriActivity() {
  // the page reaches the phone's host agent (HostAgent, run by HostService) through window.EchidnaHost
  override fun onWebViewCreate(webView: WebView) {
    webView.addJavascriptInterface(HostBridge(this, webView), "EchidnaHost")
  }

  override fun onCreate(savedInstanceState: Bundle?) {
    enableEdgeToEdge()
    super.onCreate(savedInstanceState)
  }
}
