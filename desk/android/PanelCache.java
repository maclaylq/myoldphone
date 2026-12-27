package local.malin.phonebox.desk;

import android.content.SharedPreferences;
import android.util.Log;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.*;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;
import javax.net.ssl.HttpsURLConnection;
import org.json.JSONArray;
import org.json.JSONException;

// 文件按内容保存。页面只读取自己的清单，下载和切换时不会混用两次发布的资源。
final class PanelCache {
    private static final String TAG = "PhoneBoxDesk", ACTIVE = "panel-version";
    private static final int MAX_MANIFEST = 256*1024, MAX_TOTAL = 64*1024*1024;
    private final File dir;
    private final SharedPreferences prefs;

    interface Source {
        HttpsURLConnection open(String path) throws IOException;
    }

    static final class Page {
        final String version, prefix;
        final Map<String,File> files = new HashMap<>();

        Page(String version) {
            this.version = version;
            prefix = "/panel/"+version+"/";
        }

        InputStream open(String path) throws IOException {
            File file = path.startsWith(prefix) ? files.get(path.substring(prefix.length())) : null;
            if (file == null) throw new FileNotFoundException();
            return new FileInputStream(file);
        }
    }

    PanelCache(File parent, SharedPreferences prefs) {
        dir = new File(parent,"panel-v1");
        this.prefs = prefs;
    }

    private static MessageDigest digest() {
        try { return MessageDigest.getInstance("SHA-256"); }
        catch (NoSuchAlgorithmException impossible) { throw new AssertionError(impossible); }
    }

    private static String hex(byte[] bytes) {
        StringBuilder out = new StringBuilder(64);
        for (byte b : bytes) out.append(Character.forDigit((b>>4)&15,16)).append(Character.forDigit(b&15,16));
        return out.toString();
    }

    Page restore() {
        String version = prefs.getString(ACTIVE,"");
        if (!version.matches("[0-9a-f]{64}")) return null;
        try { return load(version,null); }
        catch (IOException | JSONException e) {
            Log.w(TAG,"面板缓存不完整，等待同步");
            return null;
        }
    }

    Page load(String version, Source source) throws IOException, JSONException {
        if (!version.matches("[0-9a-f]{64}") || (!dir.isDirectory() && !dir.mkdirs())) throw new IOException();
        File manifest = new File(dir,version);
        String base = "/panel/"+version+"/";
        byte[] data;
        if (source == null) {
            if (manifest.length()>MAX_MANIFEST) throw new IOException();
            data = Files.readAllBytes(manifest.toPath());
        } else {
            HttpsURLConnection c = source.open(base+"manifest");
            try { data = Desk.read(c,MAX_MANIFEST); }
            finally { c.disconnect(); }
        }
        if (!version.equals(hex(digest().digest(data)))) throw new IOException();
        JSONArray list = new JSONArray(new String(data,StandardCharsets.UTF_8));
        if (list.length()>1024) throw new IOException();
        Page page = new Page(version);
        Map<String,Integer> missing = new LinkedHashMap<>();
        StringJoiner rows = new StringJoiner(",");
        int total = 0;
        for (int i=0;i<list.length();i++) {
            JSONArray item = list.getJSONArray(i);
            String name = item.getString(0), hash = item.getString(1);
            int size = item.getInt(2);
            if (!hash.matches("[0-9a-f]{64}") || name.contains("..") || name.startsWith("/") ||
                    size<=0 || size>16*1024*1024 || (total+=size)>MAX_TOTAL) throw new IOException();
            File file = new File(dir,hash);
            if (page.files.put(name,file)!=null) throw new IOException();
            if (!file.isFile() || file.length()!=size) {
                if (source == null) throw new IOException();
                if (missing.put(hash,size)==null) rows.add(Integer.toString(i));
            }
        }
        if (!page.files.keySet().containsAll(Arrays.asList("index.html","main.js","layout.js","desk.js","feed.js")))
            throw new IOException();
        if (source!=null) {
            int count = missing.size();
            if (count>0) download(source.open(base+rows),missing);
            store(manifest,new ByteArrayInputStream(data),data.length);
            Log.i(TAG,"面板校验完成 "+version.substring(0,12)+"，新增 "+count+" 个文件");
        }
        return page;
    }

    private void download(HttpsURLConnection c, Map<String,Integer> missing) throws IOException {
        try {
            c.setReadTimeout(15000);
            if (c.getResponseCode()!=200 || c.getContentLengthLong()>MAX_TOTAL+1024*1024) throw new IOException();
            try (ZipInputStream zip = new ZipInputStream(new BufferedInputStream(c.getInputStream(),65536))) {
                ZipEntry entry;
                while ((entry=zip.getNextEntry())!=null) {
                    String hash = entry.getName();
                    Integer size = missing.remove(hash);
                    if (size==null) throw new IOException();
                    store(new File(dir,hash),zip,size);
                }
            }
            if (!missing.isEmpty()) throw new IOException();
        } finally { c.disconnect(); }
    }

    // 只有完整且摘要一致的文件才能复用。断线时已经完成的文件留给下次同步。
    private void store(File target, InputStream in, int size) throws IOException {
        File part = new File(dir,"download.part");
        MessageDigest md = digest();
        byte[] buffer = new byte[32768];
        try (FileOutputStream out = new FileOutputStream(part)) {
            int n;
            while ((n=in.read(buffer))!=-1) {
                if ((size-=n)<0) throw new IOException();
                md.update(buffer,0,n);
                out.write(buffer,0,n);
            }
        }
        if (size!=0 || !target.getName().equals(hex(md.digest()))) throw new IOException();
        Files.move(part.toPath(),target.toPath(),StandardCopyOption.ATOMIC_MOVE,StandardCopyOption.REPLACE_EXISTING);
    }

    // 等面板完成首次渲染再提交版本，启动失败或进程中断仍能读取原版。
    void confirm(Page page) {
        if (!prefs.edit().putString(ACTIVE,page.version).commit()) return;
        Set<File> keep = new HashSet<>(page.files.values());
        keep.add(new File(dir,page.version));
        File[] all = dir.listFiles();
        if (all!=null) for (File file : all) if (!keep.contains(file)) file.delete();
    }
}
