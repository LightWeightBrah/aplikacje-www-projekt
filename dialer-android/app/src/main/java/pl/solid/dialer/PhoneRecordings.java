package pl.solid.dialer;

import android.Manifest;
import android.content.ContentUris;
import android.content.Context;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.provider.MediaStore;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.Locale;

/**
 * Nagrania z wbudowanego nagrywania rozmów w aplikacji Telefon (Samsung: Telefon → Ustawienia → Nagrywanie
 * połączeń → automatycznie). Telefon nagrywa wtedy cyfrowo OBIE strony – także przez słuchawki z mikrofonem,
 * gdzie nasze nagrywanie mikrofonem słyszy tylko agenta. Po rozmowie szukamy świeżego pliku w folderze
 * nagrań połączeń („Call”) i wysyłamy go do CRM zamiast własnego nagrania.
 */
final class PhoneRecordings {
    private PhoneRecordings() {}

    static boolean canRead(Context c) {
        String p = Build.VERSION.SDK_INT >= 33 ? Manifest.permission.READ_MEDIA_AUDIO : Manifest.permission.READ_EXTERNAL_STORAGE;
        return c.checkSelfPermission(p) == PackageManager.PERMISSION_GRANTED;
    }

    /**
     * Czeka do `waitMs` na plik nagrania połączenia powstały po `sinceMs` i kopiuje go do `dir` jako
     * {id}_{sekundy}.{rozszerzenie}. Zwraca skopiowany plik albo null (brak nagrania z aplikacji Telefon).
     */
    static File take(Context c, long sinceMs, File dir, long callId, long seconds, long waitMs) throws InterruptedException {
        if (!canRead(c)) return null;
        long deadline = System.currentTimeMillis() + waitMs;
        while (System.currentTimeMillis() < deadline) {
            File f = copyNewest(c, sinceMs, dir, callId, seconds);
            if (f != null) return f;
            Thread.sleep(1500);
        }
        return null;
    }

    private static File copyNewest(Context c, long sinceMs, File dir, long callId, long seconds) {
        Uri table = MediaStore.Audio.Media.EXTERNAL_CONTENT_URI;
        String[] cols = {MediaStore.Audio.Media._ID, MediaStore.Audio.Media.DISPLAY_NAME, MediaStore.Audio.Media.DATA,
                MediaStore.Audio.Media.DURATION};
        String where = MediaStore.Audio.Media.DATE_ADDED + ">=?";
        String[] args = {String.valueOf(sinceMs / 1000 - 5)};
        try (Cursor cur = c.getContentResolver().query(table, cols, where, args, MediaStore.Audio.Media.DATE_ADDED + " DESC")) {
            while (cur != null && cur.moveToNext()) {
                String name = cur.getString(1) == null ? "" : cur.getString(1);
                String path = cur.getString(2) == null ? "" : cur.getString(2);
                long duration = cur.getLong(3);
                // tylko nagrania rozmów (Samsung: Recordings/Call albo Call), nie dyktafon ani muzyka
                String lower = path.toLowerCase(Locale.ROOT);
                if (!lower.contains("/call/") && !lower.contains("call_rec") && !lower.contains("callrecord")) continue;
                String ext = name.contains(".") ? name.substring(name.lastIndexOf('.') + 1).toLowerCase(Locale.ROOT) : "";
                if (!ext.equals("m4a") && !ext.equals("mp3") && !ext.equals("ogg") && !ext.equals("aac")) continue;
                // długość mniej więcej jak rozmowa (inaczej to nagranie innej rozmowy)
                if (seconds > 0 && duration > 0 && Math.abs(duration / 1000 - seconds) > 20) continue;
                Uri uri = ContentUris.withAppendedId(table, cur.getLong(0));
                File out = new File(dir, callId + "_" + seconds + "." + ext);
                try (InputStream in = c.getContentResolver().openInputStream(uri); OutputStream o = new FileOutputStream(out)) {
                    if (in == null) continue;
                    byte[] buf = new byte[16384];
                    int n;
                    while ((n = in.read(buf)) > 0) o.write(buf, 0, n);
                }
                if (out.length() > 1000) return out;
                out.delete();
            }
        } catch (Exception ignored) { /* brak zgody albo plik jeszcze się zapisuje */ }
        return null;
    }
}
