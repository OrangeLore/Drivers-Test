package org.driverpractice.roadtrip;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.pm.ApplicationInfo;
import android.content.Intent;
import android.content.ActivityNotFoundException;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.speech.tts.TextToSpeech;
import android.speech.tts.Voice;
import android.webkit.JavascriptInterface;
import android.webkit.JsResult;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.io.ByteArrayOutputStream;
import java.net.URL;
import java.net.HttpURLConnection;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;
import javax.net.ssl.HttpsURLConnection;
import org.json.JSONObject;
import org.json.JSONArray;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;

/** Study content stays bundled and offline. Optional native update checks contact the exact public release API only. */
public final class MainActivity extends Activity {
    private static final String HOST = "appassets.androidplatform.net";
    private static final String START = "https://" + HOST + "/assets/index.html";
    private WebView web;
    private TextToSpeech speech;
    private volatile boolean voiceReady;
    private final ReleaseUpdates releaseUpdates = new ReleaseUpdates();

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        FrameLayout frame = new FrameLayout(this);
        frame.setBackgroundColor(Color.rgb(247, 249, 252));
        frame.setOnApplyWindowInsetsListener((view, insets) -> {
            view.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                    insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
            return insets;
        });
        web = new WebView(this);
        frame.addView(web, new FrameLayout.LayoutParams(-1, -1));
        setContentView(frame);
        frame.requestApplyInsets();
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setBlockNetworkLoads(true);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        settings.setSupportMultipleWindows(false);
        settings.setMediaPlaybackRequiresUserGesture(true);
        settings.setBuiltInZoomControls(true);
        settings.setDisplayZoomControls(false);
        settings.setSafeBrowsingEnabled(true);
        WebView.setWebContentsDebuggingEnabled((getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0);
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return !request.getUrl().toString().equals(START);
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                return asset(request.getUrl(), request.getMethod());
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onJsAlert(WebView view, String url, String message, JsResult result) {
                new AlertDialog.Builder(MainActivity.this).setMessage(message)
                    .setPositiveButton("OK", (dialog, which) -> result.confirm())
                    .setOnCancelListener(dialog -> result.cancel()).show();
                return true;
            }
            @Override public boolean onJsConfirm(WebView view, String url, String message, JsResult result) {
                new AlertDialog.Builder(MainActivity.this).setMessage(message)
                    .setPositiveButton("Yes", (dialog, which) -> result.confirm())
                    .setNegativeButton("No", (dialog, which) -> result.cancel())
                    .setOnCancelListener(dialog -> result.cancel()).show();
                return true;
            }
        });
        // This deliberately narrow bridge has no file, intent, URL, storage or networking APIs.
        web.addJavascriptInterface(new OfflineSpeech(), "NativeSpeech");
        web.addJavascriptInterface(releaseUpdates, "NativeUpdates");
        speech = new TextToSpeech(this, status -> {
            if (status != TextToSpeech.SUCCESS || speech == null) return;
            if (speech.getVoices() == null) return;
            for (Voice voice : speech.getVoices()) {
                if (!voice.isNetworkConnectionRequired() && "en".equals(voice.getLocale().getLanguage())) {
                    voiceReady = speech.setVoice(voice) == TextToSpeech.SUCCESS;
                    if (voiceReady) break;
                }
            }
        });
        web.loadUrl(START);
    }

    private WebResourceResponse asset(Uri uri, String method) {
        String path = uri.getPath();
        if (!"GET".equals(method) || !"https".equals(uri.getScheme()) || !HOST.equals(uri.getHost())
                || uri.getUserInfo() != null || (uri.getPort() != -1 && uri.getPort() != 443)
                || uri.getQuery() != null || path == null || !path.startsWith("/assets/")) return blocked();
        String name = path.substring("/assets/".length());
        boolean known = name.matches("(?:index\\.html|questions\\.js|questions_more\\.js|ontario\\.js|security\\.js|android-settings\\.js|android-updates\\.js|rewards\\.js|parking\\.js|rewards-ui\\.js|rewards\\.css|achievement-popups\\.css|LICENSE\\.txt|SIGN-REVIEW\\.txt|images/[a-z0-9-]+\\.svg)");
        if (!known) return blocked();
        try {
            InputStream stream = getAssets().open(name);
            String type = name.endsWith(".html") ? "text/html" : name.endsWith(".js") ? "application/javascript"
                : name.endsWith(".css") ? "text/css" : name.endsWith(".svg") ? "image/svg+xml" : "text/plain";
            Map<String,String> headers = new HashMap<>();
            headers.put("X-Content-Type-Options", "nosniff");
            headers.put("Cache-Control", "no-store");
            headers.put("Referrer-Policy", "no-referrer");
            return new WebResourceResponse(type, "UTF-8", 200, "OK", headers, stream);
        } catch (Exception exception) { return blocked(); }
    }

    private WebResourceResponse blocked() {
        return new WebResourceResponse("text/plain", "UTF-8", 403, "Forbidden", new HashMap<>(), new ByteArrayInputStream(new byte[0]));
    }

    private final class OfflineSpeech {
        @JavascriptInterface public boolean speak(String text, double rate) {
            if (!voiceReady || text == null || text.length() > 12000) return false;
            final float safeRate = Double.isFinite(rate) ? (float)Math.max(0.6, Math.min(1.2, rate)) : 0.95f;
            runOnUiThread(() -> {
                if (!voiceReady || speech == null || !START.equals(web.getUrl())) return;
                speech.setSpeechRate(safeRate);
                speech.speak(text, TextToSpeech.QUEUE_FLUSH, null, "roadtrip-question");
            });
            return true;
        }
        @JavascriptInterface public void stop() { runOnUiThread(() -> { if (speech != null) speech.stop(); }); }
    }

    // No URL or data is accepted from JavaScript. Only strictly matched public release metadata.
    private final class ReleaseUpdates {
        private static final String API = "https://api.github.com/repos/OrangeLore/Drivers-Test/releases/latest";
        private static final String RELEASE_ROOT = "https://github.com/OrangeLore/Drivers-Test/releases/download/";
        private final AtomicBoolean checking = new AtomicBoolean(false);
        private volatile String state = "idle", latest = null, download = null, detail = "Not checked yet.";
        private volatile long checkedAt = 0;
        private String currentVersion() {
            try { return getPackageManager().getPackageInfo(getPackageName(), 0).versionName; }
            catch (PackageManager.NameNotFoundException e) { return null; }
        }
        @JavascriptInterface public String status() {
            JSONObject result = new JSONObject();
            try { result.put("state", state); result.put("current_version", currentVersion());
                result.put("latest_version", latest == null ? JSONObject.NULL : latest);
                result.put("checked_at", checkedAt == 0 ? JSONObject.NULL : checkedAt); result.put("detail", detail);
            } catch (Exception ignored) { return "{\"state\":\"unavailable\"}"; }
            return result.toString();
        }
        @JavascriptInterface public boolean check() {
            if (!checking.compareAndSet(false, true)) return false;
            state = "checking"; latest = null; download = null; detail = "Checking official GitHub releases…";
            new Thread(() -> {
                HttpsURLConnection connection = null;
                try {
                    connection = (HttpsURLConnection)new URL(API).openConnection();
                    connection.setInstanceFollowRedirects(false); connection.setConnectTimeout(7000); connection.setReadTimeout(7000);
                    connection.setRequestProperty("Accept", "application/vnd.github+json");
                    connection.setRequestProperty("User-Agent", "RoadTripPractice-UpdateCheck");
                    if (connection.getResponseCode() != HttpURLConnection.HTTP_OK) throw new IllegalStateException();
                    ByteArrayOutputStream output = new ByteArrayOutputStream();
                    try (InputStream in = connection.getInputStream()) {
                        byte[] chunk = new byte[4096]; int n;
                        long deadline = System.nanoTime() + 15_000_000_000L;
                        while ((n = in.read(chunk)) != -1) { if (System.nanoTime() > deadline || output.size() + n > 524288) throw new IllegalStateException(); output.write(chunk,0,n); }
                    }
                    JSONObject release = new JSONObject(new String(output.toByteArray(), StandardCharsets.UTF_8));
                    String tag = release.getString("tag_name");
                    if (release.getBoolean("draft") || release.getBoolean("prerelease") || !tag.matches("android-v(?:0|[1-9][0-9]{0,3})\\.(?:0|[1-9][0-9]{0,3})\\.(?:0|[1-9][0-9]{0,3})")) throw new IllegalStateException();
                    String version = tag.substring("android-v".length());
                    int comparison = compareVersions(version, currentVersion());
                    latest = version;
                    if (comparison <= 0) { detail = "No newer Android release is published."; state = "current"; }
                    else {
                        String name = "Road-Trip-Practice-" + version + ".apk";
                        String expected = RELEASE_ROOT + tag + "/" + name;
                        JSONArray assets = release.getJSONArray("assets"); int matches = 0;
                        if (assets.length() > 100) throw new IllegalStateException();
                        for (int i=0; i<assets.length(); i++) { JSONObject asset=assets.getJSONObject(i);
                            if (name.equals(asset.optString("name")) && expected.equals(asset.optString("browser_download_url")) && "uploaded".equals(asset.optString("state"))) matches++;
                        }
                        if (matches != 1) throw new IllegalStateException();
                        download = expected; detail = "A newer Android APK is available. Android verifies the app signature during installation."; state = "available";
                    }
                } catch (Exception ignored) { download = null; latest = null; detail = "Could not check an official Android release. You can study offline and try again later."; state = "unavailable"; }
                finally { if (connection != null) connection.disconnect(); checkedAt = System.currentTimeMillis(); checking.set(false); }
            }, "roadtrip-release-check").start();
            return true;
        }
        @JavascriptInterface public boolean openUpdate() {
            String target = download;
            if (!"available".equals(state) || target == null || !target.startsWith(RELEASE_ROOT)) return false;
            runOnUiThread(() -> {
                if (web == null || !START.equals(web.getUrl())) return;
                try { startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(target))); }
                catch (ActivityNotFoundException e) { new AlertDialog.Builder(MainActivity.this).setMessage("No browser is available to open the official update.").setPositiveButton("OK", null).show(); }
            });
            return true;
        }
    }
    private static int compareVersions(String left, String right) {
        if (right == null || !right.matches("(?:0|[1-9][0-9]{0,3})\\.(?:0|[1-9][0-9]{0,3})\\.(?:0|[1-9][0-9]{0,3})")) throw new IllegalArgumentException();
        String[] a=left.split("\\."), b=right.split("\\.");
        for (int i=0;i<3;i++) { int n=Integer.compare(Integer.parseInt(a[i]),Integer.parseInt(b[i])); if(n!=0)return n; }
        return 0;
    }

    @Override public void onBackPressed() {
        web.evaluateJavascript("window.roadTripBack ? window.roadTripBack() : false", result -> {
            if (!"true".equals(result)) finish();
        });
    }
    @Override protected void onPause() { if (speech != null) speech.stop(); super.onPause(); }
    @Override protected void onDestroy() {
        voiceReady = false;
        if (speech != null) { speech.stop(); speech.shutdown(); speech = null; }
        if (web != null) { web.removeJavascriptInterface("NativeSpeech"); web.removeJavascriptInterface("NativeUpdates"); web.destroy(); }
        super.onDestroy();
    }
}
