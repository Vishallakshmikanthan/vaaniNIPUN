package in.vaaninipun.classroom;

import android.Manifest;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import androidx.core.app.ActivityCompat;
import androidx.core.content.ContextCompat;
import com.getcapacitor.BridgeActivity;
import java.util.ArrayList;
import org.json.JSONObject;

public class MainActivity extends BridgeActivity {
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private SpeechRecognizer speechRecognizer;
    private Intent recognizerIntent;
    private volatile boolean keepListening = false;
    private volatile boolean singleUtterance = false;

    @Override
    public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO)
                != PackageManager.PERMISSION_GRANTED) {
            ActivityCompat.requestPermissions(
                    this,
                    new String[] { Manifest.permission.RECORD_AUDIO },
                    1001
            );
        }

        if (getBridge() != null && getBridge().getWebView() != null) {
            WebView webView = getBridge().getWebView();
            webView.addJavascriptInterface(new VaaniSpeechBridge(), "VaaniAndroidSpeech");
        }
    }

    private void emitToJs(final String text, final boolean isFinal, final float rmsDb) {
        mainHandler.post(() -> {
            if (getBridge() == null || getBridge().getWebView() == null) return;
            String quoted = JSONObject.quote(text == null ? "" : text);
            String js =
                    "window.__onVaaniAndroidSpeech && window.__onVaaniAndroidSpeech("
                            + quoted + "," + isFinal + "," + rmsDb + ");";
            getBridge().getWebView().evaluateJavascript(js, null);
        });
    }

    private void restartRecognizerDelayed(long delayMs) {
        mainHandler.postDelayed(() -> {
            if (!keepListening || speechRecognizer == null || recognizerIntent == null) return;
            try {
                speechRecognizer.startListening(recognizerIntent);
            } catch (Exception ignored) {
            }
        }, delayMs);
    }

    private void destroyRecognizerOnUi() {
        if (speechRecognizer != null) {
            try {
                speechRecognizer.cancel();
                speechRecognizer.destroy();
            } catch (Exception ignored) {
            }
            speechRecognizer = null;
        }
    }

    public class VaaniSpeechBridge {
        @JavascriptInterface
        public boolean isAvailable() {
            return SpeechRecognizer.isRecognitionAvailable(MainActivity.this);
        }

        @JavascriptInterface
        public void startListening(final String langBcp47, final boolean continuous) {
            mainHandler.post(() -> {
                if (ContextCompat.checkSelfPermission(MainActivity.this, Manifest.permission.RECORD_AUDIO)
                        != PackageManager.PERMISSION_GRANTED) {
                    ActivityCompat.requestPermissions(
                            MainActivity.this,
                            new String[] { Manifest.permission.RECORD_AUDIO },
                            1001
                    );
                    return;
                }

                keepListening = continuous;
                singleUtterance = !continuous;
                destroyRecognizerOnUi();

                speechRecognizer = SpeechRecognizer.createSpeechRecognizer(MainActivity.this);
                String lang = (langBcp47 == null || langBcp47.isEmpty()) ? "hi-IN" : langBcp47;

                recognizerIntent = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
                recognizerIntent.putExtra(
                        RecognizerIntent.EXTRA_LANGUAGE_MODEL,
                        RecognizerIntent.LANGUAGE_MODEL_FREE_FORM
                );
                recognizerIntent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, lang);
                recognizerIntent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_PREFERENCE, lang);
                recognizerIntent.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true);
                recognizerIntent.putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1);

                speechRecognizer.setRecognitionListener(new RecognitionListener() {
                    @Override
                    public void onReadyForSpeech(Bundle params) {}

                    @Override
                    public void onBeginningOfSpeech() {}

                    @Override
                    public void onRmsChanged(float rmsdB) {
                        emitToJs("", false, rmsdB);
                    }

                    @Override
                    public void onBufferReceived(byte[] buffer) {}

                    @Override
                    public void onEndOfSpeech() {}

                    @Override
                    public void onError(int error) {
                        if (keepListening && !singleUtterance && error != SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS) {
                            restartRecognizerDelayed(180);
                        }
                    }

                    @Override
                    public void onResults(Bundle results) {
                        ArrayList<String> matches =
                                results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                        if (matches != null && !matches.isEmpty() && matches.get(0) != null) {
                            emitToJs(matches.get(0), true, 0f);
                        }
                        if (keepListening && !singleUtterance) {
                            restartRecognizerDelayed(120);
                        }
                    }

                    @Override
                    public void onPartialResults(Bundle partialResults) {
                        ArrayList<String> partial =
                                partialResults.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                        if (partial != null && !partial.isEmpty() && partial.get(0) != null) {
                            emitToJs(partial.get(0), false, 0f);
                        }
                    }

                    @Override
                    public void onEvent(int eventType, Bundle params) {}
                });

                try {
                    speechRecognizer.startListening(recognizerIntent);
                } catch (Exception ignored) {
                }
            });
        }

        @JavascriptInterface
        public void stopListening() {
            keepListening = false;
            mainHandler.post(() -> {
                if (speechRecognizer != null) {
                    try {
                        speechRecognizer.stopListening();
                    } catch (Exception ignored) {
                    }
                }
                mainHandler.postDelayed(MainActivity.this::destroyRecognizerOnUi, 450);
            });
        }
    }

    @Override
    public void onDestroy() {
        keepListening = false;
        mainHandler.post(this::destroyRecognizerOnUi);
        super.onDestroy();
    }
}
