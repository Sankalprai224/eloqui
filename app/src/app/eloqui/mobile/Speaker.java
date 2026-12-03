package app.eloqui.mobile;

import android.content.Context;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.speech.tts.Voice;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/**
 * Reads replies aloud: Google's engine if the phone has it, a chosen voice, an
 * unhurried pace, and short breaths between sentences and paragraphs.
 */
class Speaker {
    interface Events {
        void said(String kind, String text);
    }

    private static final String GOOGLE = "com.google.android.tts";
    private static final String LAST = "last";

    private final SharedPreferences saved;
    private final TextToSpeech engine;
    private volatile boolean ready;

    Speaker(Context context, Events events) {
        saved = context.getSharedPreferences("voice", Context.MODE_PRIVATE);
        boolean google;
        try {
            context.getPackageManager().getPackageInfo(GOOGLE, 0);
            google = true;
        } catch (PackageManager.NameNotFoundException absent) {
            google = false;
        }
        TextToSpeech.OnInitListener started = status -> {
            ready = status == TextToSpeech.SUCCESS;
            if (ready) {
                apply();
                events.said("ready", "");
            }
        };
        engine = google ? new TextToSpeech(context, started, GOOGLE) : new TextToSpeech(context, started);
        engine.setOnUtteranceProgressListener(new UtteranceProgressListener() {
            @Override public void onStart(String id) { }
            @Override public void onDone(String id) {
                if (id.equals(LAST)) {
                    events.said("done", "");
                }
            }
            @Override public void onError(String id) {
                events.said("error", "could not read that aloud");
            }
        });
    }

    private void apply() {
        engine.setLanguage(English.locale());
        String wanted = saved.getString("name", "");
        Set<Voice> voices = engine.getVoices();
        if (voices != null) {
            for (Voice voice : voices) {
                if (voice.getName().equals(wanted)) {
                    engine.setVoice(voice);
                }
            }
        }
    }

    /** Installed English voices, as [{name, country, online, quality}]. */
    String voices() {
        JSONArray found = new JSONArray();
        Set<Voice> voices = ready ? engine.getVoices() : null;
        if (voices == null) {
            return found.toString();
        }
        List<Voice> english = new ArrayList<>();
        for (Voice voice : voices) {
            if (voice.getLocale().getLanguage().equals("en")
                    && !voice.getFeatures().contains(TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED)) {
                english.add(voice);
            }
        }
        english.sort((a, b) -> a.getName().compareTo(b.getName()));
        try {
            for (Voice voice : english) {
                found.put(new JSONObject().put("name", voice.getName())
                        .put("country", voice.getLocale().getDisplayCountry(Locale.ENGLISH))
                        .put("online", voice.isNetworkConnectionRequired())
                        .put("quality", voice.getQuality()));
            }
        } catch (JSONException impossible) {
            throw new IllegalStateException(impossible);
        }
        return found.toString();
    }

    String settings() {
        try {
            Voice current = ready ? engine.getVoice() : null;
            return new JSONObject()
                    .put("name", saved.getString("name", current == null ? "" : current.getName()))
                    .put("rate", saved.getFloat("rate", 0.92f)).toString();
        } catch (JSONException impossible) {
            throw new IllegalStateException(impossible);
        }
    }

    void choose(String name, float rate) {
        saved.edit().putString("name", name).putFloat("rate", Math.max(0.6f, Math.min(rate, 1.3f))).apply();
        if (ready) {
            apply();
        }
    }

    /** pieces is [{text, pause (ms after it), pitch}], prepared by the page. */
    boolean speak(String pieces) {
        if (!ready) {
            return false;
        }
        try {
            JSONArray list = new JSONArray(pieces);
            engine.stop();
            engine.setSpeechRate(saved.getFloat("rate", 0.92f));
            for (int i = 0; i < list.length(); i++) {
                JSONObject piece = list.getJSONObject(i);
                boolean last = i == list.length() - 1;
                String text = piece.getString("text");
                if (text.length() > TextToSpeech.getMaxSpeechInputLength()) {
                    text = text.substring(0, TextToSpeech.getMaxSpeechInputLength());
                }
                engine.setPitch((float) piece.optDouble("pitch", 1));
                engine.speak(text, TextToSpeech.QUEUE_ADD, null, last ? LAST : "part" + i);
                if (!last) {
                    engine.playSilentUtterance(piece.optInt("pause", 250), TextToSpeech.QUEUE_ADD, "rest" + i);
                }
            }
            return true;
        } catch (JSONException malformed) {
            return false;
        }
    }

    void stop() {
        engine.stop();
    }

    void close() {
        engine.shutdown();
    }
}
