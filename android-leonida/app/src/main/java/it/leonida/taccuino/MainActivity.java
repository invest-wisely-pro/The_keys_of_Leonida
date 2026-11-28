package it.leonida.taccuino;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.UiModeManager;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.content.res.Configuration;
import android.net.ConnectivityManager;
import android.net.NetworkInfo;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

/**
 * Contenitore del Taccuino di Leonida: apre la guida dal tuo sito GitHub a schermo intero,
 * come gli Atlanti. Progressi, capitolo e funzionamento offline li gestisce la pagina stessa.
 */
public class MainActivity extends Activity {

    private static final String APP_PATH = "leonida/";

    private WebView web;
    private boolean tv;

    private String startUrl() {
        return BuildConfig.BASE_URL + APP_PATH + "?tv=" + (tv ? "1" : "0");
    }

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        tv = isTelevision();

        web = new WebView(this);
        web.setBackgroundColor(0xFF1D1830);
        setContentView(web);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);          // capitolo, aiuti e "trovati" stanno qui
        s.setDatabaseEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setBuiltInZoomControls(true);        // pizzico per ingrandire la mappa
        s.setDisplayZoomControls(false);
        s.setCacheMode(isOnline() ? WebSettings.LOAD_DEFAULT : WebSettings.LOAD_CACHE_ELSE_NETWORK);
        s.setUserAgentString(s.getUserAgentString() + " LeonidaApp/" + BuildConfig.VERSION_NAME + (tv ? " TV" : ""));

        web.addJavascriptInterface(new Bridge(), "LeonidaAndroid");
        web.setWebViewClient(new Client());
        web.setFocusable(true);
        web.setFocusableInTouchMode(true);
        web.requestFocus();

        if (state == null || web.restoreState(state) == null) {
            web.loadUrl(startUrl());
        }
    }

    private boolean isTelevision() {
        UiModeManager um = (UiModeManager) getSystemService(Context.UI_MODE_SERVICE);
        boolean modeTv = um != null && um.getCurrentModeType() == Configuration.UI_MODE_TYPE_TELEVISION;
        return modeTv || getPackageManager().hasSystemFeature("android.software.leanback");
    }

    @SuppressWarnings("deprecation")
    private boolean isOnline() {
        try {
            ConnectivityManager cm = (ConnectivityManager) getSystemService(Context.CONNECTIVITY_SERVICE);
            NetworkInfo ni = cm == null ? null : cm.getActiveNetworkInfo();
            return ni != null && ni.isConnected();
        } catch (Exception e) {
            return true;
        }
    }

    private void toast(final String text) {
        runOnUiThread(() -> Toast.makeText(MainActivity.this, text, Toast.LENGTH_LONG).show());
    }

    private void showOffline() {
        String html = "<html><head><meta name='viewport' content='width=device-width,initial-scale=1'></head>"
                + "<body style='background:#1D1830;color:#F6ECF4;font-family:sans-serif;margin:0;height:100vh;"
                + "display:flex;align-items:center;justify-content:center;text-align:center'>"
                + "<div style='padding:24px;max-width:520px'><h2>Non riesco a collegarmi</h2>"
                + "<p style='color:#B9ADC8'>Controlla la connessione. Dopo la prima apertura la guida "
                + "funziona anche senza rete.</p>"
                + "<button autofocus onclick='LeonidaAndroid.reload()' style='font-size:20px;padding:12px 28px;"
                + "border-radius:24px;border:0;background:#FF6F61;color:#fff;font-weight:700'>Riprova</button></div></body></html>";
        web.loadDataWithBaseURL(null, html, "text/html", "utf-8", null);
    }

    private void openOutside(Uri u) {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, u));
        } catch (ActivityNotFoundException e) {
            toast("Nessuna app per aprire questo link");
        }
    }

    /** La guida resta nell'app; le fonti (siti esterni) si aprono nel browser. */
    private boolean route(Uri u) {
        String scheme = u.getScheme();
        if (scheme == null) return false;
        if (!scheme.equals("http") && !scheme.equals("https")) {
            openOutside(u);
            return true;
        }
        Uri base = Uri.parse(BuildConfig.BASE_URL);
        String path = u.getPath() == null ? "" : u.getPath();
        String bp = base.getPath() == null ? "/" : base.getPath();
        if (u.getHost() != null && u.getHost().equalsIgnoreCase(base.getHost()) && path.startsWith(bp + APP_PATH)) {
            return false;
        }
        openOutside(u);
        return true;
    }

    private final class Client extends WebViewClient {
        @Override
        public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
            return route(r.getUrl());
        }

        @Override
        @SuppressWarnings("deprecation")
        public boolean shouldOverrideUrlLoading(WebView v, String url) {
            return route(Uri.parse(url));
        }

        @Override
        public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
            if (r.isForMainFrame()) showOffline();
        }

        @Override
        @SuppressWarnings("deprecation")
        public void onReceivedError(WebView v, int code, String desc, String failingUrl) {
            if (Build.VERSION.SDK_INT < 23 && failingUrl != null && failingUrl.startsWith("http")) showOffline();
        }
    }

    /** Funzioni che la pagina può chiamare. */
    private final class Bridge {
        @JavascriptInterface
        public void reload() {
            runOnUiThread(() -> web.loadUrl(startUrl()));
        }
    }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        if (web != null && web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        if (web != null) web.saveState(out);
    }

    @Override
    protected void onPause() {
        super.onPause();
        if (web != null) web.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (web != null) {
            web.onResume();
            web.requestFocus();
        }
    }

    @Override
    protected void onDestroy() {
        if (web != null) {
            web.stopLoading();
            web.destroy();
        }
        super.onDestroy();
    }
}
