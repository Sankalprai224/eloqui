package app.eloqui.mobile;

import android.media.MediaRecorder;

import java.io.File;
import java.io.IOException;
import java.util.UUID;

/** Practice recording: start, pause, resume, stop or discard. */
class Recorder {
    private static final int MAX_MILLIS = 10 * 60 * 1000;

    private final File folder;
    private final Runnable full;
    private MediaRecorder recorder;
    private File part;
    private String name;

    Recorder(File folder, Runnable full) {
        this.folder = folder;
        this.full = full;
        folder.mkdirs();
    }

    boolean active() {
        return recorder != null;
    }

    void start(String track) throws IOException {
        discard();
        name = UUID.randomUUID() + "." + track + ".m4a";
        part = new File(folder, name + ".part");
        MediaRecorder next = new MediaRecorder();
        try {
            next.setAudioSource(MediaRecorder.AudioSource.VOICE_RECOGNITION);
            next.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4);
            next.setAudioEncoder(MediaRecorder.AudioEncoder.AAC);
            next.setAudioChannels(1);
            next.setAudioSamplingRate(16000);
            next.setAudioEncodingBitRate(64000);
            next.setMaxDuration(MAX_MILLIS);
            next.setOnInfoListener((r, what, extra) -> {
                if (what == MediaRecorder.MEDIA_RECORDER_INFO_MAX_DURATION_REACHED && r == recorder) {
                    full.run();
                }
            });
            next.setOutputFile(part.getAbsolutePath());
            next.prepare();
            next.start();
        } catch (IOException | RuntimeException error) {
            next.release();
            part.delete();
            throw new IOException(error.getMessage());
        }
        recorder = next;
    }

    /** Loudness since the last call, 0 to 32767: shows that the microphone hears something. */
    int level() {
        return recorder == null ? 0 : recorder.getMaxAmplitude();
    }

    void pause() {
        if (recorder != null) {
            recorder.pause();
        }
    }

    void resume() {
        if (recorder != null) {
            recorder.resume();
        }
    }

    /** Returns the saved file's name, or null if nothing usable was recorded. */
    String stop() {
        if (recorder == null) {
            return null;
        }
        try {
            recorder.stop();
            return part.renameTo(new File(folder, name)) ? name : null;
        } catch (RuntimeException tooShort) {
            part.delete();
            return null;
        } finally {
            recorder.release();
            recorder = null;
        }
    }

    void discard() {
        String saved = stop();
        if (saved != null) {
            new File(folder, saved).delete();
        }
    }
}
