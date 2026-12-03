package app.eloqui.mobile;

import android.content.Context;
import android.content.Intent;
import android.media.AudioFormat;
import android.media.AudioRecord;
import android.media.MediaRecorder;
import android.os.Bundle;
import android.os.ParcelFileDescriptor;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;

import java.io.IOException;
import java.io.OutputStream;
import java.util.ArrayList;

/**
 * Quick voice with the phone's own recogniser. We record without a break and feed
 * it, so no words fall between restarts. Pausing is stopping one such run; the
 * page joins the runs. Call from the main thread.
 */
class Dictation {
    interface Events {
        void heard(String kind, String text);
    }

    private static final int RATE = 16000;

    private final Context context;
    private final Events events;
    private SpeechRecognizer recognizer;
    private volatile AudioRecord microphone;

    Dictation(Context context, Events events) {
        this.context = context;
        this.events = events;
    }

    boolean active() {
        return microphone != null;
    }

    void start() {
        cancel();
        if (!SpeechRecognizer.isOnDeviceRecognitionAvailable(context)) {
            events.heard("error", "on-device speech recognition is not available");
            return;
        }
        ParcelFileDescriptor[] pipe;
        AudioRecord record;
        try {
            record = new AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION, RATE,
                    AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, RATE * 4);
            pipe = ParcelFileDescriptor.createPipe();
            record.startRecording();
        } catch (IOException | RuntimeException error) {
            events.heard("error", "could not use the microphone");
            return;
        }
        recognizer = SpeechRecognizer.createOnDeviceSpeechRecognizer(context);
        recognizer.setRecognitionListener(new Listener());
        microphone = record;
        recognizer.startListening(new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL,
                        RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE, English.locale().toLanguageTag())
                .putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
                .putExtra(RecognizerIntent.EXTRA_AUDIO_SOURCE, pipe[0])
                .putExtra(RecognizerIntent.EXTRA_AUDIO_SOURCE_CHANNEL_COUNT, 1)
                .putExtra(RecognizerIntent.EXTRA_AUDIO_SOURCE_ENCODING, AudioFormat.ENCODING_PCM_16BIT)
                .putExtra(RecognizerIntent.EXTRA_AUDIO_SOURCE_SAMPLING_RATE, RATE)
                .putExtra(RecognizerIntent.EXTRA_SEGMENTED_SESSION, RecognizerIntent.EXTRA_AUDIO_SOURCE));
        new Thread(() -> feed(record, pipe[1])).start();
    }

    private void feed(AudioRecord record, ParcelFileDescriptor end) {
        byte[] block = new byte[3200];
        try (OutputStream out = new ParcelFileDescriptor.AutoCloseOutputStream(end)) {
            while (microphone == record) {
                int read = record.read(block, 0, block.length);
                if (read <= 0) {
                    break;
                }
                out.write(block, 0, read);
            }
        } catch (IOException closed) {
            // the recogniser went away; the listener reports why
        } finally {
            record.release();
        }
    }

    /** Ends the run; the last words still arrive, followed by "end". */
    void finish() {
        if (microphone == null) {
            events.heard("end", "");
        }
        microphone = null;
    }

    void cancel() {
        microphone = null;
        if (recognizer != null) {
            recognizer.destroy();
            recognizer = null;
        }
    }

    private static String first(Bundle results) {
        ArrayList<String> found = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
        return found == null || found.isEmpty() ? "" : found.get(0);
    }

    private class Listener implements RecognitionListener {
        @Override public void onPartialResults(Bundle results) {
            events.heard("partial", first(results));
        }

        @Override public void onSegmentResults(Bundle results) {
            events.heard("final", first(results));
        }

        @Override public void onResults(Bundle results) {
            events.heard("final", first(results));
            done("end", "");
        }

        @Override public void onEndOfSegmentedSession() {
            done("end", "");
        }

        @Override public void onError(int error) {
            if (error == SpeechRecognizer.ERROR_NO_MATCH || error == SpeechRecognizer.ERROR_SPEECH_TIMEOUT) {
                done("end", "");
            } else {
                done("error", "speech recognition stopped (code " + error + ")");
            }
        }

        private void done(String kind, String text) {
            cancel();
            events.heard(kind, text);
        }

        @Override public void onReadyForSpeech(Bundle params) { }
        @Override public void onBeginningOfSpeech() { }
        @Override public void onRmsChanged(float level) { }
        @Override public void onBufferReceived(byte[] buffer) { }
        @Override public void onEndOfSpeech() { }
        @Override public void onEvent(int type, Bundle params) { }
    }
}
