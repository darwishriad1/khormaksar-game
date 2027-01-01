package com.aden.khormaksar;
import android.app.Activity;import android.os.Bundle;import android.util.Log;import android.view.*;
import android.webkit.*;
import java.io.*;import java.util.*;
public class MainActivity extends Activity{
  private WebView web;private int rendererCrashes=0;
  private static final String HOST="khormaksar.local";
  private String mime(String p){
    if(p.endsWith(".html"))return "text/html";
    if(p.endsWith(".js"))return "text/javascript";
    if(p.endsWith(".json"))return "application/json";
    if(p.endsWith(".glb"))return "model/gltf-binary";
    if(p.endsWith(".png"))return "image/png";
    if(p.endsWith(".jpg")||p.endsWith(".jpeg"))return "image/jpeg";
    if(p.endsWith(".webp"))return "image/webp";
    if(p.endsWith(".txt"))return "text/plain";
    if(p.endsWith(".css"))return "text/css";
    return "application/octet-stream";
  }
  @Override protected void onCreate(Bundle b){super.onCreate(b);
    requestWindowFeature(Window.FEATURE_NO_TITLE);
    getWindow().setFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN,WindowManager.LayoutParams.FLAG_FULLSCREEN);
    getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    web=new WebView(this);
    WebSettings s=web.getSettings();
    s.setJavaScriptEnabled(true);s.setDomStorageEnabled(true);
    s.setAllowFileAccess(false);s.setMediaPlaybackRequiresUserGesture(false);
    s.setCacheMode(WebSettings.LOAD_NO_CACHE);
    web.setWebChromeClient(new WebChromeClient(){
      @Override public boolean onConsoleMessage(ConsoleMessage m){
        Log.d("KhormaksarJS",m.message()+" @"+m.sourceId()+":"+m.lineNumber());
        return true;
      }
    });
    // Serve bundled assets over a same-origin https URL. fetch()/XHR from
    // file:///android_asset is blocked by WebView (null origin), which left
    // v1.0 stuck on the loading screen forever.
    web.setWebViewClient(new WebViewClient(){
      @Override public boolean onRenderProcessGone(WebView v,RenderProcessGoneDetail d){
        Log.e("Khormaksar","render process gone crashed="+d.didCrash());
        try{if(web!=null){web.destroy();web=null;}}catch(Exception ignored){}
        rendererCrashes++;
        if(rendererCrashes<=2){recreate();}
        else{android.widget.TextView t=new android.widget.TextView(MainActivity.this);
          t.setText("تعذرت الرسوميات على هذا الهاتف. أغلق التطبيق وافتحه مجددًا، واختر الجودة الخفيفة.");
          t.setTextSize(18);t.setPadding(40,40,40,40);setContentView(t);}
        return true;
      }
      @Override public WebResourceResponse shouldInterceptRequest(WebView v,WebResourceRequest req){
        String host=req.getUrl().getHost();
        if(host==null||!host.equals(HOST))return null;
        String path=req.getUrl().getPath();
        if(path==null||path.equals("/"))path="/game/index.html";
        String asset=path.startsWith("/")?path.substring(1):path;
        try{
          InputStream in=getAssets().open(asset);
          Map<String,String> h=new HashMap<>();
          h.put("Access-Control-Allow-Origin","*");
          h.put("Cache-Control","no-store");
          return new WebResourceResponse(mime(asset),"UTF-8",200,"OK",h,in);
        }catch(IOException e){
          Log.e("Khormaksar","asset missing: "+asset,e);
          return new WebResourceResponse("text/plain","UTF-8",404,"Not Found",
            new HashMap<String,String>(),new ByteArrayInputStream(new byte[0]));
        }
      }
    });
    setContentView(web);
    web.loadUrl("https://"+HOST+"/game/index.html");
  }
  @Override public void onBackPressed(){if(web!=null&&web.canGoBack())web.goBack();else super.onBackPressed();}
}
