package de.cadscanner.app;

import android.Manifest;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Bundle;
import android.os.Environment;
import android.provider.MediaStore;
import android.util.Base64;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.MimeTypeMap;
import android.webkit.PermissionRequest;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.OutputStream;

/** Hülle um die Scanner-Seite: liefert sie aus der APK und stellt Kamera, Galerie und Speichern bereit. */
public class MainActivity extends Activity {
    private static final String HOST = "scanner.localhost";
    private static final int ASK_LIVE = 1, ASK_PHOTO = 2, PICK = 3, PHOTO = 4;

    private WebView web;
    private PermissionRequest live;
    private ValueCallback<Uri[]> files;
    private Uri photo;
    private volatile Uri lastSaved;
    private volatile String lastMime;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        web = new WebView(this);
        web.setBackgroundColor(getColor(R.color.bg));
        setContentView(web);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(false);
        s.setTextZoom(100);
        web.addJavascriptInterface(new Bridge(), "AndroidScan");
        web.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                String scheme = u.getScheme();
                if ("blob".equals(scheme) || "data".equals(scheme)) return null;
                String p = u.getPath();
                if (HOST.equals(u.getHost()) && p != null) {
                    try {
                        return new WebResourceResponse(mime(p), p.endsWith("woff2") ? null : "utf-8", getAssets().open("www" + p));
                    } catch (IOException e) { /* unten 404 */ }
                }
                return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", null, new ByteArrayInputStream(new byte[0]));
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                return !HOST.equals(r.getUrl().getHost());
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onPermissionRequest(PermissionRequest r) {
                boolean video = false;
                for (String x : r.getResources()) video |= PermissionRequest.RESOURCE_VIDEO_CAPTURE.equals(x);
                if (!video || !HOST.equals(r.getOrigin().getHost())) { r.deny(); return; }
                live = r;
                if (hasCamera()) answerLive(); else requestPermissions(new String[] {Manifest.permission.CAMERA}, ASK_LIVE);
            }

            @Override
            public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb, FileChooserParams p) {
                finishFiles(null);
                files = cb;
                if (p.isCaptureEnabled()) {
                    if (hasCamera()) takePhoto(); else requestPermissions(new String[] {Manifest.permission.CAMERA}, ASK_PHOTO);
                } else {
                    Intent i = new Intent(Intent.ACTION_GET_CONTENT).addCategory(Intent.CATEGORY_OPENABLE).setType("image/*")
                        .putExtra(Intent.EXTRA_ALLOW_MULTIPLE, p.getMode() == FileChooserParams.MODE_OPEN_MULTIPLE);
                    start(i, PICK);
                }
                return true;
            }
        });
        web.loadUrl("https://" + HOST + "/index.html");
    }

    private static String mime(String p) {
        if (p.endsWith(".html")) return "text/html";
        if (p.endsWith(".js")) return "text/javascript";
        if (p.endsWith(".css")) return "text/css";
        return p.endsWith(".woff2") ? "font/woff2" : "application/octet-stream";
    }

    private boolean hasCamera() {
        return checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED;
    }

    private void answerLive() {
        if (live == null) return;
        if (hasCamera()) live.grant(new String[] {PermissionRequest.RESOURCE_VIDEO_CAPTURE}); else live.deny();
        live = null;
    }

    @Override
    public void onRequestPermissionsResult(int code, String[] p, int[] res) {
        if (code == ASK_LIVE) answerLive();
        if (code == ASK_PHOTO) {
            if (hasCamera()) takePhoto();
            else { finishFiles(null); toast("Ohne Kamera-Erlaubnis geht nur die Galerie."); }
        }
    }

    private void takePhoto() {
        ContentValues v = new ContentValues();
        v.put(MediaStore.Images.Media.DISPLAY_NAME, "scan-" + System.currentTimeMillis() + ".jpg");
        v.put(MediaStore.Images.Media.MIME_TYPE, "image/jpeg");
        v.put(MediaStore.Images.Media.RELATIVE_PATH, Environment.DIRECTORY_PICTURES + "/CAD-Scanner");
        photo = getContentResolver().insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, v);
        if (photo == null) { finishFiles(null); toast("Kein Speicherplatz für das Foto."); return; }
        Intent i = new Intent(MediaStore.ACTION_IMAGE_CAPTURE).putExtra(MediaStore.EXTRA_OUTPUT, photo)
            .addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
        i.setClipData(ClipData.newRawUri("", photo));
        start(i, PHOTO);
    }

    private void start(Intent i, int code) {
        try {
            startActivityForResult(i, code);
        } catch (ActivityNotFoundException e) {
            dropPhoto();
            finishFiles(null);
            toast("Dafür ist keine passende App installiert.");
        }
    }

    @Override
    protected void onActivityResult(int code, int result, Intent d) {
        if (code == PHOTO) {
            if (result == RESULT_OK && photo != null) { finishFiles(new Uri[] {photo}); photo = null; }
            else { dropPhoto(); finishFiles(null); }
        } else if (code == PICK) {
            Uri[] u = null;
            if (result == RESULT_OK && d != null) {
                ClipData c = d.getClipData();
                if (c != null && c.getItemCount() > 0) {
                    u = new Uri[c.getItemCount()];
                    for (int k = 0; k < u.length; k++) u[k] = c.getItemAt(k).getUri();
                } else if (d.getData() != null) u = new Uri[] {d.getData()};
            }
            finishFiles(u);
        }
    }

    private void dropPhoto() {
        if (photo != null) getContentResolver().delete(photo, null, null);
        photo = null;
    }

    private void finishFiles(Uri[] u) {
        if (files != null) files.onReceiveValue(u);
        files = null;
    }

    private void toast(String t) { Toast.makeText(this, t, Toast.LENGTH_LONG).show(); }

    @Override
    public void onBackPressed() {
        web.evaluateJavascript("window.appBack ? appBack() : false", r -> { if (!"true".equals(r)) finish(); });
    }

    @Override
    protected void onPause() {
        super.onPause();
        web.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        web.onResume();
    }

    @Override
    protected void onDestroy() {
        web.destroy();
        super.onDestroy();
    }

    /** Aus JavaScript aufrufbar, läuft nicht im UI-Thread. */
    private class Bridge {
        /** Speichert in Downloads. Ergebnis: endgültiger Dateiname oder leer bei Fehler. */
        @JavascriptInterface
        public String save(String name, String base64, String mime) {
            ContentResolver r = getContentResolver();
            Uri u = null;
            try {
                // Unbekannte Typen als Binärdatei, sonst verändert Android die Dateiendung
                String known = MimeTypeMap.getSingleton().getMimeTypeFromExtension(name.substring(name.lastIndexOf('.') + 1));
                if (known == null) known = "application/octet-stream";
                byte[] b = Base64.decode(base64, Base64.DEFAULT);
                ContentValues v = new ContentValues();
                v.put(MediaStore.Downloads.DISPLAY_NAME, name);
                v.put(MediaStore.Downloads.MIME_TYPE, known);
                v.put(MediaStore.Downloads.IS_PENDING, 1);
                u = r.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v);
                if (u == null) return "";
                try (OutputStream o = r.openOutputStream(u)) { o.write(b); }
                v.clear();
                v.put(MediaStore.Downloads.IS_PENDING, 0);
                r.update(u, v, null, null);
                lastSaved = u;
                lastMime = mime;
                try (android.database.Cursor c = r.query(u, new String[] {MediaStore.Downloads.DISPLAY_NAME}, null, null, null)) {
                    return c != null && c.moveToFirst() ? c.getString(0) : name;
                }
            } catch (Exception e) {
                if (u != null) r.delete(u, null, null);
                return "";
            }
        }

        @JavascriptInterface
        public void share() {
            Uri u = lastSaved;
            if (u == null) return;
            Intent i = new Intent(Intent.ACTION_SEND).setType(lastMime).putExtra(Intent.EXTRA_STREAM, u).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            i.setClipData(ClipData.newRawUri("", u));
            runOnUiThread(() -> startActivity(Intent.createChooser(i, "Datei teilen")));
        }
    }
}
