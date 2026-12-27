package local.malin.phonebox.desk;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.util.Base64;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.security.GeneralSecurityException;
import java.security.KeyStore;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.util.concurrent.atomic.AtomicReference;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLSocketFactory;
import javax.net.ssl.TrustManagerFactory;

// 仅系统调试桥可启动此入口。普通应用打开工作屏时不能更换信任的电脑。
public final class Pair extends Activity {
    static final AtomicReference<Pair.Request> pending = new AtomicReference<>();

    static final class Request {
        final String code, cert;
        Request(String code, String cert) { this.code=code; this.cert=cert; }
    }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        String code=getIntent().getStringExtra("setup"), cert=getIntent().getStringExtra("cert");
        if (code!=null && code.matches("[a-zA-Z0-9_-]{32}") &&
                cert!=null && cert.matches("[a-zA-Z0-9+/]{100,4096}={0,2}")) {
            pending.set(new Request(code,cert));
            startActivity(new Intent(this,Desk.class));
        }
        finish();
    }

    // 每组凭据固定使用同一次有线配对提供的证书，保留系统主机名校验。
    static X509Certificate certificate(String der) throws GeneralSecurityException {
        byte[] bytes=Base64.decode(der,Base64.NO_WRAP);
        return (X509Certificate)CertificateFactory.getInstance("X.509")
            .generateCertificate(new ByteArrayInputStream(bytes));
    }

    static SSLSocketFactory trust(String der) throws IOException {
        try {
            X509Certificate cert=certificate(der);
            cert.verify(cert.getPublicKey());
            cert.checkValidity();
            KeyStore store=KeyStore.getInstance(KeyStore.getDefaultType());
            store.load(null,null);
            store.setCertificateEntry("desk",cert);
            TrustManagerFactory tm=TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());
            tm.init(store);
            SSLContext tls=SSLContext.getInstance("TLS");
            tls.init(null,tm.getTrustManagers(),null);
            return tls.getSocketFactory();
        } catch (GeneralSecurityException | IllegalArgumentException ex) {
            throw new IOException("配对证书无效",ex);
        }
    }
}
