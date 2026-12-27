package local.malin.phonebox.desk;

import android.app.Dialog;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.SystemClock;
import android.view.*;
import android.widget.*;
import java.io.IOException;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.SSLSocketFactory;
import org.json.JSONObject;

// 发现结果只用于列出电脑。在原生层核对证书和配对码后才保存凭据。
final class Nearby {
    static final class Computer {
        final String host, name, cert;
        Computer(String host, String name, String cert) {
            this.host=host; this.name=name; this.cert=cert;
        }
    }

    static List<Computer> find() throws IOException {
        String query="PhoneBoxDesk/1 "+UUID.randomUUID().toString().replace("-","");
        byte[] packet=query.getBytes(StandardCharsets.US_ASCII);
        Map<String,Computer> found=new LinkedHashMap<>();
        try (DatagramSocket socket=new DatagramSocket()) {
            socket.setBroadcast(true);
            socket.send(new DatagramPacket(packet,packet.length,InetAddress.getByName("255.255.255.255"),18767));
            long end=SystemClock.elapsedRealtime()+950;
            while (found.size()<12 && SystemClock.elapsedRealtime()<end) {
                socket.setSoTimeout((int)Math.max(1,end-SystemClock.elapsedRealtime()));
                DatagramPacket reply=new DatagramPacket(new byte[2048],2048);
                try { socket.receive(reply); } catch (SocketTimeoutException done) { break; }
                InetAddress ip=reply.getAddress();
                if (reply.getPort()!=18767 || !(ip instanceof Inet4Address) || !ip.isSiteLocalAddress()) continue;
                try {
                    JSONObject obj=new JSONObject(new String(reply.getData(),0,reply.getLength(),StandardCharsets.UTF_8));
                    String cert=obj.getString("cert"), name=obj.optString("name","Windows");
                    if (!query.equals(obj.getString("query")) || !cert.matches("[a-zA-Z0-9+/]{100,1500}={0,2}")) continue;
                    if (!name.matches("[\\p{L}0-9._ -]{1,40}")) name="Windows";
                    String host=ip.getHostAddress();
                    found.put(host,new Computer(host,name,cert));
                } catch (org.json.JSONException ignored) {}
            }
        }
        return new ArrayList<>(found.values());
    }

    private static JSONObject post(Computer pc, SSLSocketFactory tls, String ticket) throws Exception {
        URL url=new URL("https",pc.host,18765,ticket==null?"/link/request":"/link/result");
        HttpsURLConnection c=(HttpsURLConnection)url.openConnection(Proxy.NO_PROXY);
        try {
            c.setSSLSocketFactory(tls);
            c.setConnectTimeout(1800);
            c.setReadTimeout(3000);
            c.setInstanceFollowRedirects(false);
            c.setUseCaches(false);
            c.setRequestMethod("POST");
            c.setRequestProperty("X-Desk-Protocol","1");
            if (ticket!=null) c.setRequestProperty("Authorization","Bearer "+ticket);
            else c.setRequestProperty("X-Desk-Model",Build.MODEL.replaceAll("[^a-zA-Z0-9 ._-]",""));
            return new JSONObject(new String(Desk.read(c,4096),StandardCharsets.UTF_8));
        } finally { c.disconnect(); }
    }

    private final Desk desk;
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private Dialog dialog;
    private TextView subtitle, code;
    private LinearLayout list;
    private volatile int generation;

    Nearby(Desk desk) { this.desk=desk; }

    private int dp(int value) { return Math.round(value*desk.getResources().getDisplayMetrics().density); }
    private GradientDrawable tile(int color, int radius) {
        GradientDrawable bg=new GradientDrawable();
        bg.setColor(color);
        bg.setCornerRadius(dp(radius));
        return bg;
    }
    private TextView label(LinearLayout parent,String text,int size,int color,int top) {
        TextView view=new TextView(desk);
        view.setText(text);
        view.setTextSize(size);
        view.setTextColor(color);
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);
        p.topMargin=dp(top);
        parent.addView(view,p);
        return view;
    }

    void show() {
        if (dialog!=null || desk.isFinishing() || desk.isDestroyed()) return;
        dialog=new Dialog(desk);
        dialog.requestWindowFeature(Window.FEATURE_NO_TITLE);
        ScrollView scroll=new ScrollView(desk);
        LinearLayout body=new LinearLayout(desk);
        body.setOrientation(LinearLayout.VERTICAL);
        body.setPadding(dp(24),dp(22),dp(24),dp(12));
        scroll.addView(body);
        scroll.setBackground(tile(0xff0e1c1d,20));
        label(body,"连接电脑",23,0xfff2f6ef,0).setTypeface(Typeface.DEFAULT_BOLD);
        subtitle=label(body,"正在查找同一局域网中的工作屏…",15,0xffa7c5bd,9);
        code=label(body,"",32,0xffffb870,18);
        code.setTypeface(Typeface.MONOSPACE,Typeface.BOLD);
        code.setGravity(Gravity.CENTER);
        code.setVisibility(View.GONE);
        list=new LinearLayout(desk);
        list.setOrientation(LinearLayout.VERTICAL);
        body.addView(list);
        TextView cancel=label(body,"暂不连接",15,0xffa7c5bd,8);
        cancel.setGravity(Gravity.CENTER);
        cancel.setMinHeight(dp(46));
        cancel.setOnClickListener(v->dismiss());
        dialog.setContentView(scroll);
        dialog.setCanceledOnTouchOutside(false);
        dialog.setOnDismissListener(d->{generation++; dialog=null;});
        dialog.show();
        Window w=dialog.getWindow();
        w.setBackgroundDrawable(new ColorDrawable(Color.TRANSPARENT));
        w.setLayout(Math.min(dp(404),desk.getResources().getDisplayMetrics().widthPixels-dp(32)),-2);
        scan(++generation);
    }

    void dismiss() { if (dialog!=null) { generation++; dialog.dismiss(); } }
    void close() { dismiss(); worker.shutdownNow(); }

    private void scan(int id) {
        if (id!=generation) return;
        worker.execute(()->{
            List<Computer> found;
            try { found=find(); } catch (IOException | SecurityException e) { found=Collections.emptyList(); }
            List<Computer> computers=found;
            desk.runOnUiThread(()->{
                if (id!=generation) return;
                list.removeAllViews();
                subtitle.setText(computers.isEmpty()?"正在查找电脑。请连接同一局域网，并在 Windows 上启动工作屏。":"选择电脑，然后在电脑上确认配对码。");
                for (Computer pc:computers) {
                    TextView row=label(list,pc.name+"  ›\n"+pc.host,16,0xff8de4c7,12);
                    row.setPadding(dp(16),dp(11),dp(16),dp(11));
                    row.setBackground(tile(0xff1b3433,12));
                    row.setOnClickListener(v->request(pc));
                }
                list.postDelayed(()->scan(id),2400);
            });
        });
    }

    private void request(Computer pc) {
        int id=++generation;
        list.removeAllViews();
        subtitle.setText("正在请求 "+pc.name+" 确认…");
        worker.execute(()->{
            try {
                SSLSocketFactory tls=Pair.trust(pc.cert);
                JSONObject first=post(pc,tls,null);
                if (!first.has("ticket")) {
                    fail(id,"locked".equals(first.optString("state"))?"请先解锁电脑":"电脑正在处理其他配对，请稍后重试");
                    return;
                }
                String ticket=first.getString("ticket");
                if (!ticket.matches("[a-zA-Z0-9_-]{43}")) throw new IOException();
                byte[] hash=MessageDigest.getInstance("SHA-256").digest((pc.cert+ticket).getBytes(StandardCharsets.US_ASCII));
                String text=String.format(Locale.ROOT,"%02X%02X %02X%02X",hash[0],hash[1],hash[2],hash[3]);
                desk.runOnUiThread(()->{
                    if (id!=generation) return;
                    code.setText(text);
                    code.setVisibility(View.VISIBLE);
                    subtitle.setText("请在 "+pc.name+" 上核对以下配对码，一致后点击「确认配对」。");
                });
                long end=SystemClock.elapsedRealtime()+60000;
                while (id==generation && SystemClock.elapsedRealtime()<end) {
                    Thread.sleep(900);
                    if (id!=generation) return;
                    JSONObject result=post(pc,tls,ticket);
                    String state=result.getString("state");
                    if ("waiting".equals(state)) continue;
                    if ("paired".equals(state) && id==generation) {
                        String key=result.getString("token");
                        if (!key.matches("[a-zA-Z0-9_-]{40,100}")) throw new IOException();
                        desk.saveWireless(pc,key,tls);
                        desk.runOnUiThread(()->{
                            if (id==generation) {
                                dismiss();
                                desk.connected();
                            }
                        });
                        return;
                    }
                    break;
                }
                fail(id,"未确认或配对已过期，请重新选择电脑");
            } catch (Exception error) {
                fail(id,"连接中断，请确认两端在同一局域网");
            }
        });
    }

    private void fail(int id,String reason) {
        desk.runOnUiThread(()->{
            if (id!=generation) return;
            code.setVisibility(View.GONE);
            subtitle.setText(reason);
            TextView retry=label(list,"重新查找",16,0xff8de4c7,12);
            retry.setMinHeight(dp(48));
            retry.setGravity(Gravity.CENTER);
            retry.setBackground(tile(0xff1b3433,12));
            retry.setOnClickListener(v->{list.removeAllViews(); scan(++generation);});
        });
    }
}
