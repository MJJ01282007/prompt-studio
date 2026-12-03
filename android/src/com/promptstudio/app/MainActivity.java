package com.promptstudio.app;

import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Bundle;
import android.text.InputType;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.NetworkInterface;
import java.net.Socket;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Enumeration;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class MainActivity extends Activity {

    private static final int REQ_FILE = 1001;
    private static final int COLOR_BG = 0xFF0B0D12;
    private static final int COLOR_PANEL = 0xFF171D2A;
    private static final int COLOR_LINE = 0xFF232B3D;
    private static final int COLOR_TXT = 0xFFE7EAF3;
    private static final int COLOR_DIM = 0xFF8B93A7;
    private static final int COLOR_PRI = 0xFF7C5CFF;

    private WebView web;
    private FrameLayout root;
    private LinearLayout setup;
    private EditText input;
    private TextView status;
    private Button scanBtn;
    private SharedPreferences sp;
    private ValueCallback<Uri[]> filePathCallback;
    private ProgressBar bar;
    private boolean loaded = false;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        sp = getSharedPreferences("pw", MODE_PRIVATE);
        root = new FrameLayout(this);
        root.setBackgroundColor(COLOR_BG);
        setContentView(root);

        buildWeb();
        buildSetup();

        String saved = sp.getString("url", "");
        if (saved.isEmpty()) {
            showSetup();
        } else {
            load(saved);
        }
    }

    /* ---------------- WebView ---------------- */

    private void buildWeb() {
        web = new WebView(this);
        web.setBackgroundColor(COLOR_BG);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setAllowFileAccess(true);
        s.setLoadsImagesAutomatically(true);
        s.setUseWideViewPort(false);
        s.setSupportZoom(false);
        s.setMediaPlaybackRequiresUserGesture(false);
        if (Build.VERSION.SDK_INT >= 21) {
            s.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);
        }
        s.setCacheMode(WebSettings.LOAD_DEFAULT);

        web.addJavascriptInterface(new Bridge(), "AndroidBridge");

        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, String url) {
                if (url.startsWith("http://") || url.startsWith("https://")) {
                    return false;
                }
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
                } catch (Exception ignored) {
                }
                return true;
            }

            @Override
            public void onPageFinished(WebView v, String url) {
                loaded = true;
                if (bar != null) bar.setVisibility(View.GONE);
            }

            @Override
            public void onReceivedError(WebView v, int code, String desc, String failingUrl) {
                if (failingUrl != null && failingUrl.equals(v.getUrl()) || code == -2 || code == -6) {
                    showSetup();
                    status.setText("连不上 " + hostOf(v.getUrl()) + "，检查电脑是否开着、是否同一个 WiFi");
                }
            }
        });

        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb,
                                             FileChooserParams params) {
                if (filePathCallback != null) {
                    filePathCallback.onReceiveValue(null);
                }
                filePathCallback = cb;
                try {
                    Intent i = new Intent(Intent.ACTION_GET_CONTENT);
                    i.addCategory(Intent.CATEGORY_OPENABLE);
                    i.setType("*/*");
                    i.putExtra(Intent.EXTRA_ALLOW_MULTIPLE,
                            params.getMode() == FileChooserParams.MODE_OPEN_MULTIPLE);
                    startActivityForResult(Intent.createChooser(i, "选择文件"), REQ_FILE);
                } catch (Exception e) {
                    filePathCallback = null;
                    return false;
                }
                return true;
            }
        });

        root.addView(web, new FrameLayout.LayoutParams(-1, -1));
    }

    @Override
    protected void onActivityResult(int req, int res, Intent data) {
        if (req == REQ_FILE) {
            Uri[] out = null;
            if (res == RESULT_OK && data != null) {
                if (data.getClipData() != null) {
                    ClipData cd = data.getClipData();
                    out = new Uri[cd.getItemCount()];
                    for (int i = 0; i < cd.getItemCount(); i++) {
                        out[i] = cd.getItemAt(i).getUri();
                    }
                } else if (data.getData() != null) {
                    out = new Uri[]{data.getData()};
                }
            }
            if (filePathCallback != null) {
                filePathCallback.onReceiveValue(out);
                filePathCallback = null;
            }
            return;
        }
        super.onActivityResult(req, res, data);
    }

    /* ---------------- 设置页 ---------------- */

    private void buildSetup() {
        setup = new LinearLayout(this);
        setup.setOrientation(LinearLayout.VERTICAL);
        setup.setBackgroundColor(COLOR_BG);
        setup.setPadding(dp(24), dp(48), dp(24), dp(24));

        TextView title = new TextView(this);
        title.setText("prompt-studio");
        title.setTextColor(COLOR_TXT);
        title.setTextSize(24);
        title.setTypeface(null, 1);
        setup.addView(title);

        TextView sub = new TextView(this);
        sub.setText("先在电脑上双击 启动.cmd，然后填电脑的地址。电脑和手机要连同一个 WiFi。");
        sub.setTextColor(COLOR_DIM);
        sub.setTextSize(14);
        sub.setLineSpacing(dp(4), 1f);
        LinearLayout.LayoutParams slp = lp(-1, -2);
        slp.topMargin = dp(10);
        setup.addView(sub, slp);

        input = new EditText(this);
        input.setHint("http://192.168.1.100:8000");
        input.setTextColor(COLOR_TXT);
        input.setHintTextColor(0xFF5D6577);
        input.setTextSize(16);
        input.setSingleLine(true);
        input.setInputType(InputType.TYPE_TEXT_VARIATION_URI);
        input.setBackground(round(COLOR_PANEL, COLOR_LINE));
        input.setPadding(dp(14), dp(14), dp(14), dp(14));
        String last = sp.getString("url", "");
        if (!last.isEmpty()) input.setText(last);
        LinearLayout.LayoutParams ilp = lp(-1, -2);
        ilp.topMargin = dp(22);
        setup.addView(input, ilp);

        Button go = new Button(this);
        go.setText("连 接");
        go.setTextSize(16);
        go.setTextColor(Color.WHITE);
        go.setBackground(round2(COLOR_PRI));
        go.setAllCaps(false);
        LinearLayout.LayoutParams glp = lp(-1, dp(52));
        glp.topMargin = dp(14);
        setup.addView(go, glp);
        go.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) {
                String u = normalize(input.getText().toString().trim());
                if (u.isEmpty()) {
                    Toast.makeText(MainActivity.this, "先填地址", Toast.LENGTH_SHORT).show();
                    return;
                }
                sp.edit().putString("url", u).apply();
                showWeb();
                load(u);
            }
        });

        scanBtn = new Button(this);
        scanBtn.setText("自动找电脑");
        scanBtn.setTextSize(15);
        scanBtn.setTextColor(COLOR_TXT);
        scanBtn.setBackground(round(COLOR_PANEL, COLOR_LINE));
        scanBtn.setAllCaps(false);
        LinearLayout.LayoutParams scp = lp(-1, dp(48));
        scp.topMargin = dp(10);
        setup.addView(scanBtn, scp);
        scanBtn.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) {
                scan();
            }
        });

        status = new TextView(this);
        status.setTextColor(COLOR_DIM);
        status.setTextSize(13);
        status.setLineSpacing(dp(4), 1f);
        LinearLayout.LayoutParams stp = lp(-1, -2);
        stp.topMargin = dp(16);
        setup.addView(status, stp);

        ScrollView sv = new ScrollView(this);
        sv.addView(setup);
        root.addView(sv, new FrameLayout.LayoutParams(-1, -1));
    }

    private void showSetup() {
        loaded = false;
        web.setVisibility(View.GONE);
        for (int i = 0; i < root.getChildCount(); i++) {
            View c = root.getChildAt(i);
            if (c != web) c.setVisibility(View.VISIBLE);
        }
    }

    private void showWeb() {
        web.setVisibility(View.VISIBLE);
        for (int i = 0; i < root.getChildCount(); i++) {
            View c = root.getChildAt(i);
            if (c != web) c.setVisibility(View.GONE);
        }
    }

    /* ---------------- 局域网扫描 ---------------- */

    private void scan() {
        final String myIp = localIp();
        if (myIp == null) {
            status.setText("没拿到本机 IP，确认 WiFi 已连接，或者手动填地址。");
            return;
        }
        final String prefix = myIp.substring(0, myIp.lastIndexOf('.') + 1);
        status.setText("本机 " + myIp + "，正在扫描 " + prefix + "1-254 …");
        scanBtn.setEnabled(false);

        new Thread(new Runnable() {
            public void run() {
                final List<String> found = Collections.synchronizedList(new ArrayList<String>());
                ExecutorService ex = Executors.newFixedThreadPool(48);
                final CountDownLatch latch = new CountDownLatch(254);
                for (int i = 1; i <= 254; i++) {
                    final String ip = prefix + i;
                    ex.submit(new Runnable() {
                        public void run() {
                            try {
                                Socket s = new Socket();
                                s.connect(new InetSocketAddress(ip, 8000), 400);
                                s.close();
                                found.add(ip);
                            } catch (Exception ignored) {
                            } finally {
                                latch.countDown();
                            }
                        }
                    });
                }
                try {
                    latch.await(9, TimeUnit.SECONDS);
                } catch (Exception ignored) {
                }
                ex.shutdownNow();

                runOnUiThread(new Runnable() {
                    public void run() {
                        scanBtn.setEnabled(true);
                        if (found.isEmpty()) {
                            status.setText("没找到。确认电脑上的工坊开着、防火墙放行，或者手动填地址。");
                            return;
                        }
                        String ip = found.get(0);
                        String u = "http://" + ip + ":8000";
                        input.setText(u);
                        status.setText("找到 " + u + "，正在连接…");
                        sp.edit().putString("url", u).apply();
                        showWeb();
                        load(u);
                    }
                });
            }
        }).start();
    }

    private String localIp() {
        try {
            Enumeration<NetworkInterface> ifs = NetworkInterface.getNetworkInterfaces();
            while (ifs.hasMoreElements()) {
                NetworkInterface ni = ifs.nextElement();
                if (!ni.isUp() || ni.isLoopback()) continue;
                Enumeration<InetAddress> as = ni.getInetAddresses();
                while (as.hasMoreElements()) {
                    InetAddress a = as.nextElement();
                    String ip = a.getHostAddress();
                    if (ip != null && ip.startsWith("192.168.") || ip != null && ip.startsWith("10.")) {
                        return ip;
                    }
                    if (ip != null && ip.startsWith("172.")) {
                        int sec = Integer.parseInt(ip.split("\\.")[1]);
                        if (sec >= 16 && sec <= 31) return ip;
                    }
                }
            }
        } catch (Exception ignored) {
        }
        return null;
    }

    /* ---------------- 加载 ---------------- */

    private void load(String url) {
        if (bar != null) root.removeView(bar);
        bar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        bar.setMax(100);
        FrameLayout.LayoutParams blp = new FrameLayout.LayoutParams(-1, dp(3));
        blp.gravity = Gravity.TOP;
        root.addView(bar, blp);
        loaded = false;
        web.loadUrl(url);
    }

    private String normalize(String u) {
        if (u.isEmpty()) return "";
        if (!u.startsWith("http://") && !u.startsWith("https://")) u = "http://" + u;
        if (!u.matches(".*:\\d+$")) u = u + ":8000";
        if (!u.endsWith("/")) u = u + "/";
        return u;
    }

    private String hostOf(String u) {
        try {
            return Uri.parse(u).getAuthority();
        } catch (Exception e) {
            return u;
        }
    }

    /* ---------------- 桥 ---------------- */

    public class Bridge {
        @JavascriptInterface
        public void copy(String text) {
            try {
                ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
                cm.setPrimaryClip(ClipData.newPlainText("pw", text));
            } catch (Exception ignored) {
            }
        }

        @JavascriptInterface
        public void openSetup() {
            runOnUiThread(new Runnable() {
                public void run() {
                    showSetup();
                }
            });
        }

        @JavascriptInterface
        public String version() {
            return "1.0";
        }
    }

    /* ---------------- 返回键 ---------------- */

    @Override
    public boolean onKeyDown(int code, KeyEvent e) {
        if (code == KeyEvent.KEYCODE_BACK && web != null && web.getVisibility() == View.VISIBLE) {
            if (web.canGoBack()) {
                web.goBack();
                return true;
            }
            if (loaded) {
                finish();
                return true;
            }
        }
        return super.onKeyDown(code, e);
    }

    @Override
    protected void onDestroy() {
        if (web != null) {
            web.destroy();
            web = null;
        }
        super.onDestroy();
    }

    /* ---------------- 小工具 ---------------- */

    private int dp(int v) {
        return (int) TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v,
                getResources().getDisplayMetrics());
    }

    private LinearLayout.LayoutParams lp(int w, int h) {
        return new LinearLayout.LayoutParams(w, h);
    }

    private GradientDrawable round(int fill, int stroke) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(fill);
        d.setCornerRadius(dp(12));
        d.setStroke(1, stroke);
        return d;
    }

    private GradientDrawable round2(int fill) {
        GradientDrawable d = new GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT,
                new int[]{fill, 0xFF5B3FF0});
        d.setCornerRadius(dp(12));
        return d;
    }
}
