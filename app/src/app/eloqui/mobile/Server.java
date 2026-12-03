package app.eloqui.mobile;

import android.content.Context;
import android.content.SharedPreferences;

import java.net.URI;
import java.net.URISyntaxException;
import java.util.regex.Pattern;

/** The user's own server: its address and key, kept on this phone only. */
class Server {
    /** Tailscale gives devices addresses in 100.64.0.0/10, or names under ts.net. */
    private static final Pattern TAILNET = Pattern.compile(
            "100\\.(6[4-9]|[7-9]\\d|1[01]\\d|12[0-7])\\.\\d{1,3}\\.\\d{1,3}|[a-z0-9-]+(\\.[a-z0-9-]+)*\\.ts\\.net");

    private final SharedPreferences saved;

    Server(Context context) {
        saved = context.getSharedPreferences("server", Context.MODE_PRIVATE);
    }

    String address() {
        return saved.getString("address", "");
    }

    String key() {
        return saved.getString("key", "");
    }

    void save(String address, String key) {
        saved.edit().putString("address", address).putString("key", key).apply();
    }

    void forget() {
        saved.edit().clear().apply();
    }

    /**
     * The address in its stored form, or null if it may not be used. Plain http is
     * allowed only inside Tailscale, which encrypts it; anything else needs https.
     */
    static String clean(String typed) {
        String text = typed.trim().toLowerCase(java.util.Locale.ROOT);
        if (!text.contains("://")) {
            text = "http://" + text;
        }
        try {
            URI uri = new URI(text);
            String host = uri.getHost();
            boolean plain = "http".equals(uri.getScheme());
            if (host == null || uri.getUserInfo() != null || !plain && !"https".equals(uri.getScheme())
                    || plain && !TAILNET.matcher(host).matches()) {
                return null;
            }
            int port = uri.getPort() != -1 ? uri.getPort() : plain ? 8765 : 443;
            return uri.getScheme() + "://" + host + ":" + port;
        } catch (URISyntaxException malformed) {
            return null;
        }
    }
}
