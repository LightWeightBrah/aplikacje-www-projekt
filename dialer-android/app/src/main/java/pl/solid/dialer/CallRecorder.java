package pl.solid.dialer;

import android.Manifest;
import android.content.Context;
import android.content.pm.PackageManager;
import android.media.MediaRecorder;
import android.os.Build;

import java.io.File;

/**
 * Nagrywanie jednej rozmowy do pliku w pamięci aplikacji (recordings/), potem DialerService wysyła go do CRM.
 * Format: Opus w pliku .ogg (Android 10+, ok. 0,18 MB na minutę) albo AAC w .m4a na starszych telefonach.
 * Nazwa pliku: {id połączenia}_{sekundy rozmowy}.ogg – sekundy dopisujemy po rozmowie (rename).
 */
final class CallRecorder {
    private static MediaRecorder recorder;
    private static File current;

    private CallRecorder() {}

    /** Telefon jest gotowy do nagrywania: zgoda na mikrofon i włączona usługa ułatwień dostępu. */
    static boolean ready(Context c) {
        return c.checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED
                && RecorderService.enabled(c);
    }

    static boolean opus() { return Build.VERSION.SDK_INT >= 29; }

    static String extension() { return opus() ? "ogg" : "m4a"; }

    static String contentType(File f) {
        String n = f.getName();
        if (n.endsWith(".ogg")) return "audio/ogg";
        if (n.endsWith(".mp3")) return "audio/mpeg";
        if (n.endsWith(".aac")) return "audio/aac";
        return "audio/mp4";   // .m4a (także nagrania z aplikacji Telefon Samsunga)
    }

    static File dir(Context c) {
        File d = new File(c.getFilesDir(), "recordings");
        if (!d.exists()) d.mkdirs();
        return d;
    }

    /*
     * Źródło dźwięku. VOICE_CALL = sama rozmowa z sieci: OBIE strony, także przez słuchawki z mikrofonem.
     * Część telefonów (np. niektóre Xiaomi ze Snapdragonem, z włączoną usługą ułatwień dostępu) na to pozwala,
     * inne dają ciszę. Dlatego najpierw próbujemy VOICE_CALL i przez pierwsze 12 s sprawdzamy, czy coś słychać;
     * cisza = przełączamy na mikrofon i zapamiętujemy, że ten telefon VOICE_CALL nie umie (prefs „voice_call”).
     */
    private static final String VOICE_CALL_PREF = "voice_call";   // -1 nie wiadomo, 0 nie działa, 1 działa
    private static int source = -1;
    private static long startedFor = -1;

    static boolean voiceCallWorks(Context c) { return Api.prefs(c).getInt(VOICE_CALL_PREF, -1) == 1; }

    /** Zaczyna nagrywać. Zwraca false, gdy telefon nie pozwolił (wtedy rozmowa idzie bez nagrania). */
    static synchronized boolean start(Context app, long callId) {
        boolean tryVoiceCall = Api.prefs(app).getInt(VOICE_CALL_PREF, -1) != 0;
        boolean ok = startWith(app, callId, tryVoiceCall);
        if (ok && source == MediaRecorder.AudioSource.VOICE_CALL) watchVoiceCall(app, callId);
        return ok;
    }

    private static boolean startWith(Context app, long callId, boolean tryVoiceCall) {
        stop();
        // nagrywamy w kontekście usługi ułatwień dostępu, gdy działa (to ona ma prawo do mikrofonu w trakcie rozmowy)
        Context c = RecorderService.instance != null ? RecorderService.instance : app;
        File file = new File(dir(app), callId + "_rec." + extension() + ".part");
        int[] sources = tryVoiceCall
                ? new int[]{MediaRecorder.AudioSource.VOICE_CALL, MediaRecorder.AudioSource.VOICE_RECOGNITION, MediaRecorder.AudioSource.MIC}
                : new int[]{MediaRecorder.AudioSource.VOICE_RECOGNITION, MediaRecorder.AudioSource.MIC};
        for (int s : sources) {
            file.delete();
            MediaRecorder r = Build.VERSION.SDK_INT >= 31 ? new MediaRecorder(c) : new MediaRecorder();
            try {
                r.setAudioSource(s);
                if (opus()) {
                    r.setOutputFormat(MediaRecorder.OutputFormat.OGG);
                    r.setAudioEncoder(MediaRecorder.AudioEncoder.OPUS);
                    r.setAudioSamplingRate(16000);
                    r.setAudioEncodingBitRate(24000);
                } else {
                    r.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4);
                    r.setAudioEncoder(MediaRecorder.AudioEncoder.AAC);
                    r.setAudioSamplingRate(16000);
                    r.setAudioEncodingBitRate(32000);
                }
                r.setAudioChannels(1);
                r.setOutputFile(file.getAbsolutePath());
                r.prepare();
                r.start();
                recorder = r;
                current = file;
                source = s;
                startedFor = callId;
                return true;
            } catch (Exception e) {
                try { r.release(); } catch (Exception ignored) { }
                file.delete();
            }
        }
        return false;
    }

    /** Czy VOICE_CALL coś nagrywa? Przez 12 s co pół sekundy pytamy o najgłośniejszy dźwięk od ostatniego pytania. */
    private static void watchVoiceCall(Context app, long callId) {
        new Thread(() -> {
            boolean heard = false;
            for (int i = 0; i < 24 && !heard; i++) {
                try { Thread.sleep(500); } catch (InterruptedException e) { return; }
                synchronized (CallRecorder.class) {
                    if (recorder == null || startedFor != callId || source != MediaRecorder.AudioSource.VOICE_CALL) return;
                    try { heard = recorder.getMaxAmplitude() > 0; } catch (Exception ignored) { return; }
                }
            }
            synchronized (CallRecorder.class) {
                if (recorder == null || startedFor != callId || source != MediaRecorder.AudioSource.VOICE_CALL) return;
                if (heard) {
                    Api.prefs(app).edit().putInt(VOICE_CALL_PREF, 1).apply();
                    return;
                }
                // cisza: ten telefon nie daje dźwięku rozmowy – nagrywamy mikrofonem (i następnym razem od razu nim)
                if (Api.prefs(app).getInt(VOICE_CALL_PREF, -1) == -1) Api.prefs(app).edit().putInt(VOICE_CALL_PREF, 0).apply();
                startWith(app, callId, false);
            }
        }, "rec-check").start();
    }

    /** Kończy nagrywanie; zwraca plik roboczy (.part) albo null. */
    static synchronized File stop() {
        if (recorder == null) return null;
        File f = current;
        try { recorder.stop(); } catch (Exception e) { if (f != null) f.delete(); f = null; }   // za krótkie / pusty
        try { recorder.release(); } catch (Exception ignored) { }
        recorder = null;
        current = null;
        source = -1;
        startedFor = -1;
        return f;
    }

    /** Plik gotowy do wysłania: {id}_{sekundy}.ogg */
    static File finish(File part, long callId, long seconds) {
        if (part == null || !part.exists()) return null;
        File done = new File(part.getParentFile(), callId + "_" + seconds + "." + extension());
        return part.renameTo(done) ? done : null;
    }
}
