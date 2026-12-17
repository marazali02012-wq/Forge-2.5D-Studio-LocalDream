package com.forgestudio.sdcpp;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
final class CpuPolicy {
    static final long TINY_BYTES=1_060_307_606L;
    static final String TINY_SHA="92e00b860c409f8cfc521a94f779009c6ebd28bf07670bf50e747682ab7b3b72";
    static final long MAX_MODEL_BYTES=2200L*1024*1024;
    static boolean validSize(int w,int h){return (w==384&&h==384)||(w==512&&(h==512||h==768));}
    static boolean isGguf(byte[] b){return b!=null&&b.length==4&&b[0]=='G'&&b[1]=='G'&&b[2]=='U'&&b[3]=='F';}
    static boolean knownTiny(long n,byte[] digest){
        if(n!=TINY_BYTES||digest==null||digest.length!=32)return false;
        StringBuilder hex=new StringBuilder(64);
        for(byte b:digest){hex.append(Character.forDigit((b>>>4)&15,16));hex.append(Character.forDigit(b&15,16));}
        return TINY_SHA.contentEquals(hex);
    }
    private static final Pattern PEAK_RSS=Pattern.compile("^VmHWM:[ \t]*(\\d{1,19})[ \t]+kB[ \t]*$");
    // Linux exposes the process lifetime high-water mark, not this generation's delta.
    static long readPeakRssKib(Reader procStatus) throws IOException {
        BufferedReader r=procStatus instanceof BufferedReader?(BufferedReader)procStatus:new BufferedReader(procStatus);
        for(String line;(line=r.readLine())!=null;){
            if(!line.startsWith("VmHWM:"))continue;
            Matcher m=PEAK_RSS.matcher(line);
            if(!m.matches())return -1;
            try {long n=Long.parseLong(m.group(1));return n>0?n:-1;}
            catch(NumberFormatException ignored){return -1;}
        }
        return -1;
    }
    static boolean validPrompt(String p){return p!=null&&!p.trim().isEmpty()&&p.indexOf(0)<0&&p.getBytes(StandardCharsets.UTF_8).length<=1600;}
    static long parseSeed(String s){
        if(s==null||!s.matches("[0-9]{1,10}"))throw new IllegalArgumentException("Geçersiz tohum.");
        long n=Long.parseLong(s);if(n>4294967295L)throw new IllegalArgumentException("Tohum aralık dışında.");return n;
    }
}
