package app.proclex.panel

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Intent
import android.os.Build
import android.os.Bundle
import android.view.WindowManager
import android.webkit.JavascriptInterface
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.webkit.WebViewAssetLoader
import org.json.JSONObject

class MainActivity : Activity() {
    private lateinit var web: WebView
    private var ble: Ble? = null
    private fun ble(): Ble = ble ?: Ble(this) { s ->
        runOnUiThread { web.evaluateJavascript("window.onBle&&window.onBle(" + JSONObject.quote(s) + ")", null) }
    }.also { ble = it }

    /** The only native surface exposed to the page: share/copy, and the radio's Bluetooth client. */
    inner class Bridge {
        @JavascriptInterface fun share(text: String) {
            val i = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text)
            startActivity(Intent.createChooser(i, "Send proclex packet"))
        }
        @JavascriptInterface fun bleDevices(): String = ble().devices()
        @JavascriptInterface fun bleConnect(addr: String) { runOnUiThread { ble().connect(addr) } }
        @JavascriptInterface fun bleSend(hex: String): String = ble().send(hex)
        @JavascriptInterface fun bleClose() { ble?.close() }
        @JavascriptInterface fun copy(text: String) {
            (getSystemService(CLIPBOARD_SERVICE) as ClipboardManager).setPrimaryClip(ClipData.newPlainText("proclex", text))
        }
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (Build.VERSION.SDK_INT >= 31) requestPermissions(arrayOf(Manifest.permission.BLUETOOTH_CONNECT), 1)
        // Keys are on screen in Setup: block screenshots and recents thumbnails.
        window.setFlags(WindowManager.LayoutParams.FLAG_SECURE, WindowManager.LayoutParams.FLAG_SECURE)
        window.statusBarColor = 0xFF16161E.toInt(); window.navigationBarColor = 0xFF16161E.toInt()
        val loader = WebViewAssetLoader.Builder()
            .addPathHandler("/assets/", WebViewAssetLoader.AssetsPathHandler(this)).build()
        web = WebView(this).also { setContentView(it) }
        web.setBackgroundColor(0xFF1A1B26.toInt())
        web.settings.apply { javaScriptEnabled = true; domStorageEnabled = true; allowFileAccess = false; allowContentAccess = false }
        web.webViewClient = object : WebViewClient() {
            override fun shouldInterceptRequest(v: WebView, r: WebResourceRequest) = loader.shouldInterceptRequest(r.url)
            override fun shouldOverrideUrlLoading(v: WebView, r: WebResourceRequest) = true // never navigate away
        }
        web.addJavascriptInterface(Bridge(), "Android")
        web.loadUrl("https://appassets.androidplatform.net/assets/index.html")
    }
}
