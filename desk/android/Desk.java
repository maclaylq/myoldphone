package local.malin.phonebox.desk;

import android.app.Activity;
import android.content.*;
import android.content.pm.ActivityInfo;
import android.graphics.Color;
import android.hardware.*;
import android.net.Uri;
import android.os.Bundle;
import android.os.SystemClock;
import android.util.Log;
import android.view.*;
import android.webkit.*;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.SSLSocketFactory;
import org.json.JSONObject;

public final class Desk extends Activity implements SensorEventListener {
    private static final String ASSET = "appassets.androidplatform.net", USB = "127.0.0.1";
    private WebView web;
    private SensorManager sensors;
    private SharedPreferences prefs;
    private static final class Link {
        final String key, lan;
        final SSLSocketFactory tls;
        Link(String key,String lan,SSLSocketFactory tls) {
            this.key=key; this.lan=lan; this.tls=tls;
        }
    }
    private volatile Link peer;
    private volatile String route = "";
    private volatile Thread motionWorker;
    private volatile boolean foreground;
    private Nearby nearby;
    private volatile boolean looking;
    private long retryWifi, lastLight;
    private static final String TAG = "PhoneBoxDesk";
    private static final int PICK_WALLS = 94;
    private ValueCallback<Uri[]> fileResult;
    private static final ExecutorService FILES = Executors.newSingleThreadExecutor();
    private PanelCache cache;
    private volatile PanelCache.Page page;
    private PanelCache.Page active, pending;
    private String offered, rejected;
    private boolean loading, downloading;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        prefs = getSharedPreferences("desk", MODE_PRIVATE);
        nearby = new Nearby(this);
        sensors = (SensorManager)getSystemService(SENSOR_SERVICE);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        web = new WebView(this);
        web.setBackgroundColor(Color.BLACK);
        WebSettings settings = web.getSettings();
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setDomStorageEnabled(true);
        settings.setJavaScriptEnabled(true);
        settings.setMediaPlaybackRequiresUserGesture(false);
        settings.setCacheMode(WebSettings.LOAD_NO_CACHE);
        web.addJavascriptInterface(new Display(), "Android");
        web.setWebViewClient(new LocalPanel());
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback,
                                                        FileChooserParams params) {
                if (fileResult!=null) fileResult.onReceiveValue(null);
                fileResult=callback;
                Intent pick=new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                    .setType("*/*").putExtra(Intent.EXTRA_ALLOW_MULTIPLE,true)
                    .putExtra(Intent.EXTRA_MIME_TYPES,new String[]{"image/jpeg","image/png","image/webp","video/mp4","video/webm"});
                try { startActivityForResult(pick,PICK_WALLS); }
                catch (ActivityNotFoundException e) {
                    fileResult=null;
                    callback.onReceiveValue(null);
                    android.widget.Toast.makeText(Desk.this,"系统文件选择器不可用",android.widget.Toast.LENGTH_SHORT).show();
                }
                return true;
            }
            @Override public boolean onConsoleMessage(ConsoleMessage msg) {
                if (msg.messageLevel() == ConsoleMessage.MessageLevel.ERROR) {
                    Log.w(TAG,"网页错误 " + Uri.parse(msg.sourceId()).getLastPathSegment()+":"+msg.lineNumber());
                }
                return true;
            }
        });
        setContentView(web);
        applyIntent(getIntent());
        cache = new PanelCache(getFilesDir(),prefs);
        FILES.execute(() -> {
            PanelCache.Page saved = cache.restore();
            runOnUiThread(() -> {
                if (isDestroyed() || isFinishing()) return;
                active = saved;
                showPage(saved);
            });
        });
    }

    private void showPage(PanelCache.Page next) {
        web.removeCallbacks(bootTimeout);
        motionWorker = null;
        page = next;
        pending = null;
        loading = next!=null;
        String path = next==null ? "/waiting.html" : next.prefix+"index.html";
        web.loadUrl("https://"+ASSET+path);
        if (loading && foreground) web.postDelayed(bootTimeout,30000);
    }

    private final Runnable bootTimeout = () -> {
        if (!foreground || !loading) return;
        rejected = page.version;
        Log.w(TAG,"面板未能启动，回退 "+rejected.substring(0,12));
        if (page==active) active = null;
        showPage(active);
    };

    private void checkPanel(String host, Link link, String version) {
        if (link!=peer) return;
        offered = version;
        if (!foreground || loading || downloading || version==null || !version.matches("[0-9a-f]{64}") ||
                version.equals(rejected) || (page!=null && version.equals(page.version))) return;
        if (pending!=null && version.equals(pending.version)) {
            applyPending();
            return;
        }
        downloading = true;
        FILES.execute(() -> {
            try {
                PanelCache.Page next = cache.load(version,path -> connection(host,path,link));
                runOnUiThread(() -> {
                    downloading = false;
                    if (link!=peer) return;
                    pending = next;
                    applyPending();
                });
            } catch (IOException | org.json.JSONException e) {
                Log.w(TAG,"面板同步暂未完成 "+e.getClass().getSimpleName());
                runOnUiThread(() -> downloading = false);
            }
        });
    }

    private void applyPending() {
        PanelCache.Page next = pending;
        if (!foreground || loading || fileResult!=null || !next.version.equals(offered)) return;
        if (page==null) {
            showPage(next);
            return;
        }
        web.evaluateJavascript("window.deskCanReload && window.deskCanReload()", result -> {
            if ("true".equals(result) && foreground && pending==next && fileResult==null &&
                    next.version.equals(offered)) showPage(next);
        });
    }

    @Override protected void onActivityResult(int request,int result,Intent data) {
        super.onActivityResult(request,result,data);
        if (request!=PICK_WALLS || fileResult==null) return;
        ValueCallback<Uri[]> done=fileResult;
        fileResult=null;
        ArrayList<Uri> selected=new ArrayList<>();
        if (result==RESULT_OK && data!=null) {
            ClipData clip=data.getClipData();
            int count=clip==null ? 1 : Math.min(clip.getItemCount(),30);
            for (int i=0;i<count;i++) {
                Uri uri=clip==null ? data.getData() : clip.getItemAt(i).getUri();
                if (uri!=null && "content".equals(uri.getScheme()) && uri.getAuthority()!=null &&
                    !uri.getAuthority().startsWith(getPackageName()) && !selected.contains(uri)) selected.add(uri);
            }
        }
        done.onReceiveValue(selected.isEmpty()?null:selected.toArray(new Uri[0]));
    }

    private void applyIntent(Intent intent) {
        String mode = intent.getStringExtra("orientation");
        if (mode != null) setRequestedOrientation("wide".equals(mode) ? ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE :
                "tall".equals(mode) ? ActivityInfo.SCREEN_ORIENTATION_PORTRAIT : ActivityInfo.SCREEN_ORIENTATION_FULL_SENSOR);
    }
    @Override public void onNewIntent(Intent intent) { super.onNewIntent(intent); applyIntent(intent); }
    @Override public void onBackPressed() {
        web.evaluateJavascript("(window.deskCloseWallpaper && window.deskCloseWallpaper()) || " +
                "(window.deskCloseSkins && window.deskCloseSkins())", result -> {
            if (!"true".equals(result) && !isFinishing() && !isDestroyed()) super.onBackPressed();
        });
    }
    @Override public void onWindowFocusChanged(boolean focus) {
        super.onWindowFocusChanged(focus);
        if (focus) getWindow().getDecorView().setSystemUiVisibility(
            View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY|View.SYSTEM_UI_FLAG_FULLSCREEN|
            View.SYSTEM_UI_FLAG_HIDE_NAVIGATION|View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN|
            View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION|View.SYSTEM_UI_FLAG_LAYOUT_STABLE);
    }
    @Override protected void onResume() {
        super.onResume();
        foreground = true;
        if (!prefs.contains("cert") && Pair.pending.get()==null) nearby.show();
        web.onResume();
        if (loading) web.postDelayed(bootTimeout,30000);
        web.evaluateJavascript("if(window.onAppPause)window.onAppPause(false); window.dispatchEvent(new Event('desk-resume'))",null);
        Sensor light = sensors.getDefaultSensor(Sensor.TYPE_LIGHT);
        if (light!=null) sensors.registerListener(this,light,SensorManager.SENSOR_DELAY_NORMAL);
    }
    @Override protected void onPause() {
        foreground = false;
        nearby.dismiss();
        web.removeCallbacks(bootTimeout);
        motionWorker = null;
        sensors.unregisterListener(this);
        web.evaluateJavascript("if(window.onAppPause)window.onAppPause(true); window.dispatchEvent(new Event('desk-pause'))", null);
        web.onPause();
        super.onPause();
    }
    @Override protected void onDestroy() {
        nearby.close();
        if (fileResult!=null) fileResult.onReceiveValue(null);
        ((ViewGroup)web.getParent()).removeView(web);
        web.destroy();
        super.onDestroy();
    }
    @Override public void onAccuracyChanged(Sensor s,int accuracy) {}
    @Override public void onSensorChanged(SensorEvent e) {
        long now = SystemClock.elapsedRealtime();
        if (now - lastLight < 1500 || !Float.isFinite(e.values[0])) return;
        lastLight = now;
        web.evaluateJavascript("if(window.onAndroidSensor)window.onAndroidSensor('light',"+e.values[0]+")",null);
    }
    public final class Display {
        @JavascriptInterface public void chooseComputer() {
            runOnUiThread(()->{ if (foreground) nearby.show(); });
        }
        @JavascriptInterface public void panelReady(String path) {
            runOnUiThread(() -> {
                if (isDestroyed() || !loading || !(page.prefix+"index.html").equals(path)) return;
                web.removeCallbacks(bootTimeout);
                loading = false;
                PanelCache.Page ready = page;
                if (ready!=active) FILES.execute(() -> cache.confirm(ready));
                active = ready;
                Log.i(TAG,"面板已启动 "+ready.version.substring(0,12));
            });
        }
        @JavascriptInterface public void openHaoWallpaper() {
            runOnUiThread(()->{
                if (!foreground) return;
                try { startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse("https://haowallpaper.com/"))); }
                catch (ActivityNotFoundException e) {
                    android.widget.Toast.makeText(Desk.this,"请用浏览器打开 haowallpaper.com",android.widget.Toast.LENGTH_LONG).show();
                }
            });
        }
        @JavascriptInterface public boolean is24Hour(String ignored) { return true; }
        @JavascriptInterface public String transport(String ignored) { return route; }
        @JavascriptInterface public void watchPet(boolean visible) {
            runOnUiThread(() -> {
                if (!visible || !foreground) {
                    motionWorker = null;
                } else if (motionWorker == null) {
                    motionWorker = new Thread(Desk.this::watchMotion, "DeskMotion");
                    motionWorker.start();
                }
            });
        }
        @JavascriptInterface public void setBrightness(String ignored, float value) {
            if (!Float.isFinite(value)) return;
            runOnUiThread(() -> {
                WindowManager.LayoutParams params = getWindow().getAttributes();
                params.screenBrightness = value < 0 ? -1 : Math.max(.02f,Math.min(.55f,value));
                getWindow().setAttributes(params);
            });
        }
    }

    static byte[] read(HttpsURLConnection c, int limit) throws IOException {
        if (c.getResponseCode()!=200 || c.getContentLengthLong()>limit) throw new IOException();
        try (InputStream in = c.getInputStream(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] buf = new byte[8192];
            int n;
            while ((n = in.read(buf))!=-1) {
                if (out.size()+n > limit) throw new IOException();
                out.write(buf,0,n);
            }
            return out.toByteArray();
        }
    }
    // 独立连接仅接受图源编号和图片路径，不转发配对信息和图库返回的任意网址。
    private static WebResourceResponse wallpaper(String name) throws IOException {
        URL url;
        String mime;
        if (name.matches("list-(new|[1-9][0-9]?)")) {
            String query = name.equals("list-new") ? "" : "?cid="+name.substring(5);
            url = new URL("https://api.qhsou.com/api/bz360.php"+query);
            mime = "application/json";
        } else if (name.matches("[0-9]{6}/[a-f0-9]{32}--[0-9]{1,12}\\.jpg")) {
            url = new URL("https://cdn-hsyq-static.shanhutech.cn/bizhi/staticwp/"+name);
            mime = "image/jpeg";
        } else if (name.matches("hot-([2-9]|[1-9][0-9]{1,2})")) {
            url = new URL("https://www.bizhihui.com/page/"+name.substring(4)+"/?order=views");
            mime = "text/html";
        } else if (name.matches("rank-(dongman|fengjing|youxi|yuzhou|mengchong|yishu|jianyue|weimei|jiche|yingshi|keji|renwu|meishi)-[1-9][0-9]{0,2}")) {
            String[] parts=name.split("-");
            String page="1".equals(parts[2])?"":parts[2]+"/";
            url = new URL("https://www.bizhihui.com/"+parts[1]+"/"+page+"?order=views");
            mime = "text/html";
        } else if (name.matches("detail-[1-9][0-9]{0,7}")) {
            url = new URL("https://www.bizhihui.com/p/"+name.substring(7)+".html");
            mime = "text/html";
        } else if (name.matches("[0-9a-f]{32}-1920-1080-0\\.(jpg|png|webp)")) {
            url = new URL("https://www.bizhihui.com/zb_users/cache/thumbs/"+name);
            mime = name.endsWith(".png") ? "image/png" : name.endsWith(".webp") ? "image/webp" : "image/jpeg";
        } else if (name.matches("[a-z0-9]{6}\\.(jpg|png)")) {
            url = new URL("https://w.wallhaven.cc/full/"+name.substring(0,2)+"/wallhaven-"+name);
            mime = name.endsWith(".png") ? "image/png" : "image/jpeg";
        } else if (name.matches("top-(010|100|001|111)-[1-9][0-9]{0,2}")) {
            String[] parts=name.split("-");
            url = new URL("https://wallhaven.cc/api/v1/search?sorting=toplist&topRange=1M&categories="+parts[1]+"&purity=100&page="+parts[2]);
            mime = "application/json";
        } else return error(403);
        HttpsURLConnection c = (HttpsURLConnection)url.openConnection();
        c.setInstanceFollowRedirects(false);
        c.setRequestProperty("User-Agent","DeskPanel/0.9.1 (Android)");
        c.setUseCaches(false);
        c.setConnectTimeout(4000);
        c.setReadTimeout(8500);
        try {
            int status=c.getResponseCode();
            if (status!=200) {
                Log.w(TAG,"壁纸请求失败 "+name+" HTTP "+status);
                return error(status==429 ? 429 : 503);
            }
            byte[] data = read(c,mime.startsWith("image/") ? 8*1024*1024 : 1024*1024);
            if (c.getContentType()==null || !c.getContentType().startsWith(mime)) throw new IOException();
            Log.i(TAG,"已获取壁纸资源 "+name+" "+data.length);
            // 外部页面只作为文本提取公开壁纸编号，不能在面板内作为网页执行。
            return response(200,"text/html".equals(mime)?"text/plain":mime,new ByteArrayInputStream(data));
        } finally { c.disconnect(); }
    }
    // 电脑和外部壁纸使用各自的信任范围。
    private HttpsURLConnection connection(String host, String path, Link link) throws IOException {
        URL url = new URL("https",host,18765,path);
        HttpsURLConnection c = (HttpsURLConnection)url.openConnection(Proxy.NO_PROXY);
        c.setInstanceFollowRedirects(false);
        c.setSSLSocketFactory(link.tls);
        c.setConnectTimeout(1000);
        c.setReadTimeout(1700);
        c.setRequestProperty("Authorization", "Bearer "+link.key);
        c.setUseCaches(false);
        return c;
    }
    private String get(String host, String path, Link link) throws IOException {
        HttpsURLConnection c = connection(host,path,link);
        try {
            if (path.equals("/snapshot") && c.getResponseCode()==403 && link==peer &&
                    prefs.getBoolean("wireless",false)) {
                prefs.edit().remove("key").remove("cert").remove("lan").remove("wireless").apply();
                peer=null;
                route="";
                runOnUiThread(()->{
                    if (isDestroyed()) return;
                    web.evaluateJavascript("localStorage.removeItem('desk-v1')",null);
                    showPage(null);
                    if (foreground) nearby.show();
                });
                throw new IOException();
            }
            byte[] data = read(c,65536);
            if (path.equals("/snapshot")) {
                String version = c.getHeaderField("X-Desk-Panel");
                runOnUiThread(() -> checkPanel(host,link,version));
            }
            return new String(data,StandardCharsets.UTF_8);
        } finally { c.disconnect(); }
    }

    // 只沿用快照已连通的线路。切页或暂停后，旧连接的最后一帧也不能送到新页面。
    private void showPose(Thread worker, long keys, int x, int y) {
        runOnUiThread(() -> {
            if (worker != motionWorker) return;
            web.evaluateJavascript("window.deskPose && window.deskPose("+keys+","+x+","+y+")",null);
        });
    }
    private void watchMotion() {
        Thread worker = Thread.currentThread();
        while (worker == motionWorker) {
            String via = route;
            Link link = peer;
            if (!via.isEmpty() && link!=null) {
                String host = via.equals("wifi") ? link.lan : USB;
                try {
                    HttpsURLConnection c = connection(host,"/motion",link);
                    c.setReadTimeout(2400);
                    try {
                        if (c.getResponseCode()!=200) throw new IOException();
                        try (DataInputStream in = new DataInputStream(c.getInputStream())) {
                            while (worker == motionWorker && link==peer && via.equals(route)) {
                                long keys = in.readLong();
                                int x = in.readByte(), y = in.readByte();
                                if (keys < -2 || keys >= (1L << 45) || Math.abs(x)>1 || Math.abs(y)>1)
                                    throw new IOException();
                                showPose(worker,keys,x,y);
                                if (keys == -1) return;
                            }
                        }
                    } finally { c.disconnect(); }
                } catch (IOException ignored) {
                    showPose(worker,-3,0,0);
                }
            }
            if (worker == motionWorker) SystemClock.sleep(1200);
        }
    }
    synchronized void saveWireless(Nearby.Computer pc,String key,SSLSocketFactory tls) throws IOException {
        if (!prefs.edit().putString("key",key).putString("lan",pc.host).putString("cert",pc.cert)
                .putBoolean("wireless",true).commit()) throw new IOException();
        route="";
        retryWifi=0;
        peer=new Link(key,pc.host,tls);
        Log.i(TAG,"已连接无线工作屏");
    }

    void connected() {
        if (isDestroyed()) return;
        offered=null;
        web.evaluateJavascript("localStorage.removeItem('desk-v1')",null);
        showPage(null);
    }

    // 电脑换网后只尝试持有原公钥的主机。发现广播中的地址和名称均不作为凭据。
    private void rediscover(Link expected) {
        if (looking || !foreground || peer!=expected) return;
        looking=true;
        String saved=prefs.getString("cert","");
        new Thread(()->{
            try {
                java.security.PublicKey key=Pair.certificate(saved).getPublicKey();
                for (Nearby.Computer pc:Nearby.find()) {
                    try {
                        if (!key.equals(Pair.certificate(pc.cert).getPublicKey())) continue;
                        SSLSocketFactory tls=Pair.trust(pc.cert);
                        synchronized (this) {
                            if (!foreground || peer!=expected || !route.isEmpty()) return;
                            saveWireless(pc,expected.key,tls);
                        }
                        return;
                    } catch (Exception ignored) {}
                }
            } catch (Exception ignored) {
            } finally { looking=false; }
        },"DeskDiscovery").start();
    }

    private synchronized String snapshot() throws Exception {
        Pair.Request request=Pair.pending.getAndSet(null);
        if (request!=null) {
            try {
                Link attempt=new Link(request.code,"",Pair.trust(request.cert));
                JSONObject pair = new JSONObject(get(USB,"/pair",attempt));
                Link next=new Link(pair.getString("token"),pair.getString("lan"),attempt.tls);
                if (!prefs.edit().putString("key",next.key).putString("lan",next.lan)
                        .putString("cert",request.cert).remove("wireless").commit()) throw new IOException();
                route = "";
                peer = next;
                retryWifi = 0;
                Log.i(TAG,"已通过数据线配对");
            } catch (IOException | org.json.JSONException e) {
                Log.w(TAG,"配对失败 "+e.getClass().getSimpleName());
            }
        }
        if (peer==null) {
            String key=prefs.getString("key",""), cert=prefs.getString("cert","");
            if (key.isEmpty() || cert.isEmpty()) throw new IOException();
            peer=new Link(key,prefs.getString("lan",""),Pair.trust(cert));
        }
        Link link=peer;
        if (!link.lan.isEmpty() && SystemClock.elapsedRealtime() >= retryWifi) {
            try {
                String data = get(link.lan,"/snapshot",link);
                route = "wifi";
                return data;
            } catch (IOException e) {
                if (peer==null) throw e;
                if (prefs.getBoolean("wireless",false)) {
                    route="";
                    rediscover(link);
                    throw e;
                }
                retryWifi = SystemClock.elapsedRealtime()+30000;
            }
        }
        String data = get(USB,"/snapshot",link);
        route = "usb";
        return data;
    }
    private static WebResourceResponse response(int status, String mime, InputStream data) {
        return new WebResourceResponse(mime,"UTF-8",status,status==200?"OK":"Unavailable",
            Collections.singletonMap("Cache-Control","no-store"),data);
    }
    private static WebResourceResponse error(int status) {
        return response(status,"text/plain",new ByteArrayInputStream(new byte[0]));
    }
    private final class LocalPanel extends WebViewClient {
        @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) { return true; }
        @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest req) {
            Uri uri = req.getUrl();
            String path = uri.getPath();
            if (!ASSET.equals(uri.getAuthority()) || !"https".equals(uri.getScheme()) ||
                !"GET".equals(req.getMethod()) || path==null || path.contains("..")) return error(403);
            if (path.equals("/snapshot") || path.startsWith("/wallpaper/")) {
                if (req.getRequestHeaders().entrySet().stream().noneMatch(
                        e -> "X-PhoneBox-Panel".equalsIgnoreCase(e.getKey()) && "1".equals(e.getValue()))) return error(403);
                if (path.startsWith("/wallpaper/")) {
                    try { return wallpaper(path.substring("/wallpaper/".length())); }
                    catch (IOException e) {
                        Log.w(TAG,"壁纸暂不可用 "+e.getClass().getSimpleName());
                        return error(503);
                    }
                }
                try {
                    return response(200,"application/json",new ByteArrayInputStream(snapshot().getBytes(StandardCharsets.UTF_8)));
                } catch (Exception e) {
                    route = "";
                    Log.w(TAG,"暂未连接 "+e.getClass().getSimpleName());
                    return error(503);
                }
            }
            if (path.equals("/waiting.html")) {
                try { return response(200,"text/html",getAssets().open("waiting.html")); }
                catch (IOException e) { return error(404); }
            }
            PanelCache.Page current = page;
            if (current==null || !path.startsWith(current.prefix)) return error(403);
            String mime = path.endsWith(".js")?"text/javascript":path.endsWith(".css")?"text/css":
                path.endsWith(".html")?"text/html":path.endsWith(".ttf")?"font/ttf":
                path.endsWith(".svg")?"image/svg+xml":path.endsWith(".jpg")?"image/jpeg":
                path.endsWith(".png")?"image/png":path.endsWith(".webp")?"image/webp":
                path.endsWith(".json")?"application/json":path.endsWith(".webmanifest")?
                "application/manifest+json":"application/octet-stream";
            try { return response(200,mime,current.open(path)); }
            catch (IOException e) { return error(404); }
        }
    }
}
