package app.eloqui.mobile;

import android.Manifest;
import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.os.Bundle;
import android.view.HapticFeedbackConstants;
import android.view.WindowManager;
import android.view.Window;
import android.view.WindowInsetsController;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.regex.Pattern;

/**
 * Shows the bundled screens and talks to the server for them. The server key
 * stays here: pages only name an allowed request.
 */
public class MainActivity extends Activity {
    private static final String ORIGIN = "https://app.local/";
    private static final Pattern READ = Pattern.compile(
            "/(dashboard|mistakes|chats|history)\\?track=(english|interview)|/chats/\\d{1,12}|/sessions/[0-9a-f-]{36}|/sync");
    private static final Pattern WRITE = Pattern.compile(
            "/mistakes/\\d{1,12}|/chats/(message|new|open)|/sessions/[0-9a-f-]{36}/discard|/sync");
    private static final Pattern RECORDING = Pattern.compile("([0-9a-f-]{36})\\.(english|interview)\\.m4a");

    private final ExecutorService network = Executors.newFixedThreadPool(2);
    private FrameLayout root;
    private WebView web;
    private Recorder recorder;
    private Dictation dictation;
    private Speaker voice;
    private Server server;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        requestWindowFeature(Window.FEATURE_NO_TITLE);
        recorder = new Recorder(new File(getFilesDir(), "pending"), () -> finishRecording());
        dictation = new Dictation(this, (kind, text) -> tell("speech", kind, text));
        server = new Server(this);
        voice = new Speaker(this, (kind, text) -> tell("voice", kind, text));
        web = new WebView(this);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true); // theme and last-seen data
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setAllowContentAccess(false);
        web.setWebViewClient(new Pages());
        web.addJavascriptInterface(new Bridge(), "shell");
        root = new FrameLayout(this);
        root.setFitsSystemWindows(true);
        root.addView(web);
        setContentView(root);
        web.loadUrl(ORIGIN + "index.html");
    }

    /** Nothing but the bundled files can be loaded. */
    private class Pages extends WebViewClient {
        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
            String path = request.getUrl().getPath();
            if (request.getUrl().toString().startsWith(ORIGIN) && path != null) {
                String type = path.endsWith(".js") ? "text/javascript"
                        : path.endsWith(".css") ? "text/css" : "text/html";
                try {
                    return new WebResourceResponse(type, "utf-8", getAssets().open(path.substring(1)));
                } catch (IOException missing) {
                    // falls through to the empty answer
                }
            }
            return new WebResourceResponse("text/plain", "utf-8", 404, "Not found", null,
                    new ByteArrayInputStream(new byte[0]));
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            return !request.getUrl().toString().startsWith(ORIGIN);
        }
    }

    private class Bridge {
        /** The saved server address, or "" before setup. The key is never handed back. */
        @JavascriptInterface
        public String server() {
            return server.address();
        }

        /** Tries the address and key, and keeps them only if the server accepts them. */
        @JavascriptInterface
        public void connect(String id, String address, String key) {
            String cleaned = Server.clean(address);
            if (cleaned == null) {
                answer(id, 0, "use your server's Tailscale address (100.x.y.z or name.ts.net)");
                return;
            }
            if (!key.trim().matches("[A-Za-z0-9_-]{32,128}")) {
                answer(id, 0, "that does not look like a server key");
                return;
            }
            network.execute(() -> check(id, cleaned, key.trim()));
        }

        @JavascriptInterface
        public void disconnect() {
            server.forget();
        }

        @JavascriptInterface
        public void api(String id, String method, String path, String body) {
            boolean allowed = method.equals("GET") && READ.matcher(path).matches()
                    || method.equals("POST") && WRITE.matcher(path).matches();
            if (!allowed) {
                answer(id, 0, "request not allowed");
                return;
            }
            network.execute(() -> request(id, method, path, body));
        }

        /** Practice recording: start, pause, resume, stop, discard or level. */
        @JavascriptInterface
        public void record(String action, String track) {
            runOnUiThread(() -> {
                switch (action) {
                    case "start":
                        if (!microphoneAllowed()) {
                            return;
                        }
                        dictation.cancel();
                        voice.stop();
                        try {
                            recorder.start(track.equals("interview") ? "interview" : "english");
                            awake(true);
                            tell("record", "started", "");
                        } catch (IOException error) {
                            tell("record", "error", "could not record");
                        }
                        break;
                    case "pause":
                        recorder.pause();
                        tell("record", "paused", "");
                        break;
                    case "resume":
                        recorder.resume();
                        tell("record", "started", "");
                        break;
                    case "stop":
                        finishRecording();
                        break;
                    case "level":
                        tell("record", "level", String.valueOf(recorder.level()));
                        break;
                    default:
                        recorder.discard();
                        awake(false);
                        tell("record", "discarded", "");
                }
            });
        }

        /** Quick voice: start, stop (keeps the words) or cancel. */
        @JavascriptInterface
        public void speech(String action) {
            runOnUiThread(() -> {
                if (action.equals("start")) {
                    if (microphoneAllowed()) {
                        recorder.discard();
                        voice.stop();
                        awake(true);
                        dictation.start();
                    }
                } else if (action.equals("stop")) {
                    awake(false);
                    dictation.finish();
                } else {
                    awake(false);
                    dictation.cancel();
                }
            });
        }

        /** Recordings still on the phone, as [{id, track}]. */
        @JavascriptInterface
        public String recordings() {
            JSONArray found = new JSONArray();
            String[] names = new File(getFilesDir(), "pending").list();
            for (String name : names == null ? new String[0] : names) {
                java.util.regex.Matcher match = RECORDING.matcher(name);
                if (match.matches()) {
                    try {
                        found.put(new JSONObject().put("id", match.group(1)).put("track", match.group(2)));
                    } catch (JSONException impossible) {
                        throw new IllegalStateException(impossible);
                    }
                }
            }
            return found.toString();
        }

        @JavascriptInterface
        public void upload(String request, String name) {
            if (!RECORDING.matcher(name).matches()) {
                answer(request, 0, "unknown recording");
                return;
            }
            network.execute(() -> send(request, name));
        }

        /** Removes the phone's copy once the server is done with it. */
        @JavascriptInterface
        public void forget(String name) {
            if (RECORDING.matcher(name).matches()) {
                new File(new File(getFilesDir(), "pending"), name).delete();
            }
        }

        @JavascriptInterface
        public void speak(String pieces) {
            runOnUiThread(() -> {
                if (!voice.speak(pieces)) {
                    tell("voice", "error", "the phone's voice is not ready");
                }
            });
        }

        @JavascriptInterface
        public String voices() {
            return voice.voices();
        }

        @JavascriptInterface
        public String voiceSettings() {
            return voice.settings();
        }

        @JavascriptInterface
        public void setVoice(String name, double rate) {
            runOnUiThread(() -> voice.choose(name, (float) rate));
        }

        @JavascriptInterface
        public void copy(String text) {
            runOnUiThread(() -> getSystemService(ClipboardManager.class)
                    .setPrimaryClip(ClipData.newPlainText("reply", text)));
        }

        /** A light tick under the finger; follows the phone's own vibration setting. */
        @JavascriptInterface
        public void buzz() {
            runOnUiThread(() -> web.performHapticFeedback(HapticFeedbackConstants.CONTEXT_CLICK));
        }

        @JavascriptInterface
        public void hush() {
            runOnUiThread(() -> voice.stop());
        }

        @JavascriptInterface
        public void bars(String colour, boolean light) {
            runOnUiThread(() -> {
                try {
                    // Android reads only #rrggbb; the build shortens white to #fff.
                    root.setBackgroundColor(Color.parseColor(colour.matches("#[0-9a-fA-F]{3}")
                            ? colour.replaceAll("[0-9a-fA-F]", "$0$0") : colour));
                } catch (IllegalArgumentException unknown) {
                    return; // a colour is never worth a crash
                }
                int icons = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                        | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
                getWindow().getInsetsController().setSystemBarsAppearance(light ? icons : 0, icons);
            });
        }
    }

    private boolean microphoneAllowed() {
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
            return true;
        }
        requestPermissions(new String[] {Manifest.permission.RECORD_AUDIO}, 1);
        tell("record", "error", "allow the microphone, then tap again");
        return false;
    }

    private void finishRecording() {
        String name = recorder.stop();
        awake(false);
        tell("record", name == null ? "error" : "saved", name == null ? "too short, not saved" : name);
    }

    private void awake(boolean on) {
        if (on) {
            getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        } else {
            getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        }
    }

    private void tell(String source, String kind, String text) {
        try {
            String event = new JSONObject().put("source", source).put("kind", kind).put("text", text).toString();
            runOnUiThread(() -> web.evaluateJavascript("window.onShell && window.onShell(" + event + ")", null));
        } catch (JSONException impossible) {
            throw new IllegalStateException(impossible);
        }
    }

    private void send(String request, String name) {
        java.util.regex.Matcher match = RECORDING.matcher(name);
        File audio = new File(new File(getFilesDir(), "pending"), name);
        HttpURLConnection connection = null;
        try {
            if (!match.matches() || !audio.isFile()) {
                answer(request, 0, "the recording is gone");
                return;
            }
            connection = (HttpURLConnection) new URL(server.address() + "/sessions").openConnection();
            connection.setConnectTimeout(8000);
            connection.setInstanceFollowRedirects(false);
            connection.setReadTimeout(60000);
            connection.setRequestProperty("Authorization", "Bearer " + server.key());
            connection.setRequestProperty("X-Recording-Id", match.group(1));
            connection.setRequestProperty("X-Track", match.group(2));
            connection.setRequestProperty("X-Hold", "1");
            connection.setRequestMethod("POST");
            connection.setDoOutput(true);
            connection.setFixedLengthStreamingMode(audio.length());
            try (OutputStream out = connection.getOutputStream()) {
                Files.copy(audio.toPath(), out);
            }
            int code = connection.getResponseCode();
            answer(request, code == 202 ? 200 : code, "{}");
        } catch (IOException error) {
            answer(request, 0, String.valueOf(error.getMessage()));
        } finally {
            if (connection != null) {
                connection.disconnect();
            }
        }
    }

    /** Leaving the screen would silence the microphone, so recording pauses. */
    @Override
    protected void onPause() {
        if (recorder.active()) {
            recorder.pause();
            tell("record", "paused", "");
        }
        if (dictation.active()) {
            dictation.finish();
        }
        voice.stop();
        super.onPause();
    }

    private void check(String id, String address, String key) {
        HttpURLConnection connection = null;
        try {
            connection = (HttpURLConnection) new URL(address + "/dashboard?track=english").openConnection();
            connection.setConnectTimeout(8000);
            connection.setInstanceFollowRedirects(false);
            connection.setReadTimeout(15000);
            connection.setRequestProperty("Authorization", "Bearer " + key);
            int code = connection.getResponseCode();
            if (code == 200) {
                server.save(address, key);
                answer(id, 200, "{}");
            } else {
                answer(id, 0, code == 401 ? "the server rejected that key" : "the server answered " + code);
            }
        } catch (IOException error) {
            answer(id, 0, "cannot reach it. Is Tailscale on? (" + error.getMessage() + ")");
        } finally {
            if (connection != null) {
                connection.disconnect();
            }
        }
    }

    private void request(String id, String method, String path, String body) {
        HttpURLConnection connection = null;
        try {
            connection = (HttpURLConnection) new URL(server.address() + path).openConnection();
            connection.setConnectTimeout(8000);
            connection.setInstanceFollowRedirects(false);
            connection.setReadTimeout(30000);
            connection.setRequestProperty("Authorization", "Bearer " + server.key());
            if (method.equals("POST")) {
                connection.setRequestMethod("POST");
                connection.setDoOutput(true);
                try (OutputStream out = connection.getOutputStream()) {
                    out.write(body.getBytes(StandardCharsets.UTF_8));
                }
            }
            int code = connection.getResponseCode();
            if (code == 202) {
                code = 200;
            }
            InputStream stream = code < 400 ? connection.getInputStream() : connection.getErrorStream();
            try (InputStream in = stream) {
                answer(id, code, in == null ? "" : new String(in.readAllBytes(), StandardCharsets.UTF_8));
            }
        } catch (IOException error) {
            answer(id, 0, String.valueOf(error.getMessage()));
        } finally {
            if (connection != null) {
                connection.disconnect();
            }
        }
    }

    private void answer(String id, int status, String body) {
        try {
            String reply = new JSONObject().put("id", id).put("status", status).put("body", body).toString();
            runOnUiThread(() -> web.evaluateJavascript("window.onApi(" + reply + ")", null));
        } catch (JSONException impossible) {
            throw new IllegalStateException(impossible);
        }
    }

    @Override
    public void onBackPressed() {
        if (web.canGoBack()) {
            web.goBack();
        } else {
            super.onBackPressed();
        }
    }

    @Override
    protected void onDestroy() {
        network.shutdownNow();
        recorder.stop();
        dictation.cancel();
        voice.close();
        web.destroy();
        super.onDestroy();
    }
}
