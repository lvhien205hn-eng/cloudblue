// 05/12c · audio-check: phát tiếng 440 Hz qua STREAM_MUSIC từ `app_process` (máy ảo CI không có app nghe nhạc).
// Dựng trên CI: javac + d8 → cbtone.jar · chạy: CLASSPATH=/data/local/tmp/cbtone.jar app_process / CbTone <giây>
import android.media.AudioFormat;
import android.media.AudioManager;
import android.media.AudioTrack;
import android.os.Looper;

public class CbTone {
    public static void main(String[] a) throws Exception {
        int secs = a.length > 0 ? Integer.parseInt(a[0]) : 6;
        if (Looper.getMainLooper() == null) Looper.prepareMainLooper();
        int rate = 48000;
        int min = AudioTrack.getMinBufferSize(rate, AudioFormat.CHANNEL_OUT_STEREO, AudioFormat.ENCODING_PCM_16BIT);
        @SuppressWarnings("deprecation")
        AudioTrack t = new AudioTrack(AudioManager.STREAM_MUSIC, rate, AudioFormat.CHANNEL_OUT_STEREO,
                AudioFormat.ENCODING_PCM_16BIT, Math.max(min, rate), AudioTrack.MODE_STREAM);
        t.play();
        short[] buf = new short[rate / 10 * 2];
        long n = 0;
        for (int k = 0; k < secs * 10; k++) {
            for (int i = 0; i < buf.length; i += 2) {
                short v = (short) (20000 * Math.sin(2 * Math.PI * 440 * (n++) / rate));
                buf[i] = v; buf[i + 1] = v;
            }
            t.write(buf, 0, buf.length);
        }
        t.stop();
        t.release();
        System.out.println("cbtone ok");
        System.exit(0);
    }
}
