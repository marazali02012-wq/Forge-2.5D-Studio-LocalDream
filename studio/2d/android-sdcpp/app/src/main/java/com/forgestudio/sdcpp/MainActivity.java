package com.forgestudio.sdcpp;
import android.app.Activity;
import android.content.Intent;
import android.graphics.Bitmap;
import android.net.Uri;
import android.os.Bundle;
import android.os.SystemClock;
import android.text.InputType;
import android.view.ViewGroup;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutorService;

public final class MainActivity extends Activity {
    private static final int PICK=90, SAVE=91;
    private static final int[][] SIZES={{384,384},{512,512},{512,768}};
    private static final ExecutorService WORK=Executors.newSingleThreadExecutor();
    private static boolean nativeLoaded;
    static {
        // Missing native engine must disable all generation, never pretend to render.
        try {System.loadLibrary("forge_sdcpp");nativeLoaded=true;} catch(UnsatisfiedLinkError ignored){nativeLoaded=false;}
    }
    private static native byte[] generateRgb(byte[] modelPath,byte[] text,int w,int h,long seed);
    private File model;
    private EditText prompt, seed;
    private Spinner size;
    private TextView status;
    private Button choose,render,save;
    private ImageView image;
    private boolean busy;
    private Bitmap output;
    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        File gguf=new File(getFilesDir(),"sd15.gguf"), tiny=new File(getFilesDir(),"tiny-sd.safetensors");
        model=tiny.isFile()&&(!gguf.isFile()||tiny.lastModified()>gguf.lastModified())?tiny:gguf;
        ScrollView scroll=new ScrollView(this);
        LinearLayout body=new LinearLayout(this);body.setOrientation(LinearLayout.VERTICAL);
        int pad=(int)(16*getResources().getDisplayMetrics().density);
        body.setPadding(pad,pad,pad,pad);scroll.addView(body);setContentView(scroll);
        addLabel(body,"FORGE STUDIO · Çevrimdışı CPU denemesi",23);
        addLabel(body,"Uygulama model indirmez ve ağa bağlanmaz. Güvendiğin tek dosyalı SD 1.5 GGUF veya doğrulanmış Tiny-SD deneme dosyasını bir kez içe aktar. Üretim süre ve bellek sınırları telefonda henüz ölçülmedi.",15);
        choose=button(body,"Model dosyasını seç",v->picker());
        prompt=new EditText(this);prompt.setMinLines(3);prompt.setHint("Üretim komutu");body.addView(prompt);
        button(body,"İngilizce kart örneğini doldur",v->{if(prompt.getText().toString().trim().isEmpty())prompt.setText("Original fantasy river guardian, turquoise cloak, bronze shield, clear face, simple background, card art, no text.");else status.setText("Mevcut komut korundu; örneği koymadan önce alanı temizle.");});
        addLabel(body,"Tohum ve çözünürlük",17);
        seed=new EditText(this);seed.setInputType(InputType.TYPE_CLASS_NUMBER);seed.setText("83511");body.addView(seed);
        size=new Spinner(this);size.setAdapter(new ArrayAdapter<>(this,android.R.layout.simple_spinner_dropdown_item,new String[]{"384 × 384 · hafif", "512 × 512", "512 × 768 · ağır"}));body.addView(size);
        render=button(body,"Çevrimdışı görsel üret",v->render());
        status=addLabel(body,nativeLoaded?(model.isFile()?"Model cihazda kayıtlı.":"Henüz model içe aktarılmadı."):"Yerel CPU motoru yüklenemedi. Üretim kapalı.",15);
        image=new ImageView(this);image.setAdjustViewBounds(true);image.setContentDescription("Yerel CPU çıktısı");body.addView(image,new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,ViewGroup.LayoutParams.WRAP_CONTENT));
        save=button(body,"PNG olarak kaydet",v->outPicker());sync();
    }
    private TextView addLabel(LinearLayout parent,String text,int sp){TextView t=new TextView(this);t.setText(text);t.setTextSize(sp);t.setPadding(0,8,0,8);parent.addView(t);return t;}
    private Button button(LinearLayout parent,String text,android.view.View.OnClickListener cb){Button b=new Button(this);b.setText(text);b.setOnClickListener(cb);parent.addView(b);return b;}
    private void sync(){choose.setEnabled(!busy&&nativeLoaded);render.setEnabled(!busy&&nativeLoaded&&model.isFile());save.setEnabled(!busy&&output!=null);}
    private void picker(){
        Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
        try {startActivityForResult(i,PICK);} catch(Exception e){status.setText("Dosya seçici bulunamadı.");}
    }
    private void outPicker(){
        Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("image/png").putExtra(Intent.EXTRA_TITLE,"Forge-2D-CPU.png");
        try {startActivityForResult(i,SAVE);} catch(Exception e){status.setText("Dosya seçici bulunamadı.");}
    }
    @Override protected void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);
        if(result!=RESULT_OK||data==null||data.getData()==null||busy)return;
        Uri uri=data.getData();
        if(request==PICK)copyModel(uri);
        if(request==SAVE&&output!=null)saveImage(uri);
    }
    private void copyModel(Uri uri){
        busy=true;sync();status.setText("Model uygulamanın özel alanına kopyalanıyor…");
        WORK.execute(()->{
            String outcome;File imported=null;
            File partial=new File(getFilesDir(),"sd15.import");
            try(InputStream in=getContentResolver().openInputStream(uri)){
                if(in==null)throw new IOException("empty");
                byte[] hdr=new byte[4];int got=0;
                while(got<4){int n=in.read(hdr,got,4-got);if(n<0)break;got+=n;}
                if(got!=4)throw new IllegalArgumentException("Model başlığı eksik.");
                boolean gguf=CpuPolicy.isGguf(hdr);
                MessageDigest digest=gguf?null:MessageDigest.getInstance("SHA-256");
                if(digest!=null)digest.update(hdr);
                long total=4, limit=gguf?CpuPolicy.MAX_MODEL_BYTES:CpuPolicy.TINY_BYTES;
                try(FileOutputStream out=new FileOutputStream(partial)){
                    out.write(hdr);
                    byte[] buf=new byte[256*1024];for(int n;(n=in.read(buf))!=-1;){
                        total+=n;if(total>limit)throw new IllegalArgumentException("Model dosya boyutu sınırını aşıyor.");
                        if(digest!=null)digest.update(buf,0,n);
                        out.write(buf,0,n);
                    }
                    out.getFD().sync();
                }
                if(total<1024L*1024)throw new IllegalArgumentException("Model dosyası eksik görünüyor.");
                if(!gguf&&!CpuPolicy.knownTiny(total,digest.digest()))throw new IllegalArgumentException("GGUF dışında yalnız doğrulanmış Tiny-SD dosyası kabul edilir.");
                File destination=new File(getFilesDir(),gguf?"sd15.gguf":"tiny-sd.safetensors");
                android.system.Os.rename(partial.getPath(),destination.getPath());
                imported=destination;
                outcome=gguf?"GGUF kaydedildi. Uyumluluk ilk gerçek üretimde denetlenir.":"Doğrulanmış Tiny-SD kuruldu. Bu deneysel taslak motorudur.";
            }catch(IllegalArgumentException e){outcome=e.getMessage();}
            catch(Exception e){outcome="Model kopyalanamadı. Boş alanı ve dosyayı kontrol et; önceki model korunur.";}
            finally{partial.delete();}
            String msg=outcome;File accepted=imported;runOnUiThread(()->{if(!isDestroyed()){if(accepted!=null&&accepted.isFile())model=accepted;busy=false;status.setText(msg);sync();}});
        });
    }
    private String peakRssText(){
        try(Reader statusFile=new InputStreamReader(new FileInputStream("/proc/self/status"),StandardCharsets.US_ASCII)){
            long kib=CpuPolicy.readPeakRssKib(statusFile);
            if(kib>0)return String.format(java.util.Locale.US,"%.1f MiB",kib/1024.0);
        }catch(IOException | SecurityException ignored){}
        return "ölçülemedi";
    }
    private void render(){
        if(!nativeLoaded||busy||!model.isFile())return;
        String text=prompt.getText().toString().trim();String value=seed.getText().toString();
        if(!CpuPolicy.validPrompt(text)){status.setText("Komut 1–1600 UTF-8 bayt olmalı.");return;}
        final long key;
        try{key=CpuPolicy.parseSeed(value);}catch(IllegalArgumentException e){status.setText(e.getMessage());return;}
        int[] wh=SIZES[size.getSelectedItemPosition()];
        busy=true;output=null;image.setImageBitmap(null);sync();status.setText("CPU çiziyor. Telefon ısınabilir; uygulamayı açık tut.");
        WORK.execute(()->{
            long now=SystemClock.elapsedRealtime();
            try {
                int w=wh[0],h=wh[1];
                byte[] rgb=generateRgb(model.getCanonicalPath().getBytes(StandardCharsets.UTF_8),text.getBytes(StandardCharsets.UTF_8),w,h,key);
                if(rgb==null||rgb.length!=w*h*3)throw new IllegalStateException("image length");
                int[] rgb32=new int[w*h];
                for(int j=0,i=0;j<rgb32.length;j++,i+=3)rgb32[j]=0xff000000|((rgb[i]&255)<<16)|((rgb[i+1]&255)<<8)|(rgb[i+2]&255);
                Bitmap result=Bitmap.createBitmap(rgb32,w,h,Bitmap.Config.ARGB_8888);
                double sec=(SystemClock.elapsedRealtime()-now)/1000.0;
                String peak=peakRssText();
                runOnUiThread(()->{if(!isDestroyed()){busy=false;output=result;image.setImageBitmap(result);
                    status.setText(w+" × "+h+" px · Tohum "+key+" · "+String.format(java.util.Locale.US,"%.1f",sec)+" sn · Yerel CPU\nSüreç açıldığından beri tepe RSS: "+peak);sync();}});
            }catch(Exception | OutOfMemoryError e){
                runOnUiThread(()->{if(!isDestroyed()){busy=false;status.setText("Görsel çıkmadı. Model uyumunu ve bellek durumunu kontrol et; gerekirse 384×384 dene.");sync();}});
            }
        });
    }
    private void saveImage(Uri uri){
        Bitmap toSave=output;
        busy=true;sync();WORK.execute(()->{
            boolean ok=false;
            try(OutputStream out=getContentResolver().openOutputStream(uri)){if(out!=null)ok=toSave.compress(Bitmap.CompressFormat.PNG,100,out);}catch(IOException ignored){}
            final boolean success=ok;runOnUiThread(()->{if(!isDestroyed()){busy=false;status.setText(success?"PNG kaydedildi.":"PNG kaydedilemedi.");sync();}});
        });
    }
}
