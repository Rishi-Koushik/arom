package com.clearsky.app

import android.os.Bundle
import android.webkit.WebView
import androidx.activity.enableEdgeToEdge

class MainActivity : TauriActivity() {
  override fun onWebViewCreate(webView: WebView) {
    webView.addJavascriptInterface(Bio(this, webView), "AROMBio")
    // downloads and "Download my data" go to the phone's Downloads folder (the web view can't save them itself)
    webView.addJavascriptInterface(ClearSkyFiles(this), "ClearSkyFiles")
  }

  override fun onCreate(savedInstanceState: Bundle?) {
    enableEdgeToEdge()
    super.onCreate(savedInstanceState)
    // The network is reached over the internet (any Wi-Fi or mobile data), so no local-network permission is asked for.
  }
}
