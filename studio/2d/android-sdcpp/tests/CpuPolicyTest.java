package com.forgestudio.sdcpp;
public final class CpuPolicyTest {
  public static void main(String[] args) throws java.io.IOException {
    check(CpuPolicy.validSize(384,384)&&CpuPolicy.validSize(512,768)&&!CpuPolicy.validSize(768,768));
    check(CpuPolicy.isGguf(new byte[]{'G','G','U','F'})&&!CpuPolicy.isGguf(new byte[]{'P','K',3,4}));
    String hash=CpuPolicy.TINY_SHA;byte[] exact=new byte[32];
    for(int i=0;i<exact.length;i++)exact[i]=(byte)Integer.parseInt(hash.substring(i*2,i*2+2),16);
    check(CpuPolicy.knownTiny(1_060_307_606L,exact)&&!CpuPolicy.knownTiny(1_060_307_605L,exact));
    exact[0]^=1;check(!CpuPolicy.knownTiny(1_060_307_606L,exact));
    check(CpuPolicy.validPrompt("Türkçe")&&!CpuPolicy.validPrompt("")&&!CpuPolicy.validPrompt("ş".repeat(801)));
    check(CpuPolicy.parseSeed("83511")==83511&&CpuPolicy.parseSeed("4294967295")==4294967295L);
    check(CpuPolicy.readPeakRssKib(new java.io.StringReader("Name:\ttest\nVmRSS:\t 999 kB\nVmHWM:\t 6145 kB\n"))==6145L);
    check(CpuPolicy.readPeakRssKib(new java.io.StringReader("VmRSS: 1024 kB\n"))==-1L);
    check(CpuPolicy.readPeakRssKib(new java.io.StringReader("VmHWM: 0 kB\n"))==-1L);
    check(CpuPolicy.readPeakRssKib(new java.io.StringReader("VmHWM: -42 kB\n"))==-1L);
    check(CpuPolicy.readPeakRssKib(new java.io.StringReader("VmHWM: 1337 MB\n"))==-1L);
    check(CpuPolicy.readPeakRssKib(new java.io.StringReader("VmHWM: 9999999999999999999999 kB\n"))==-1L);
    check(CpuPolicy.readPeakRssKib(new java.io.StringReader("OtherVmHWM: 2 kB\n"))==-1L);
    try {CpuPolicy.parseSeed("4294967296");throw new AssertionError();}catch(IllegalArgumentException expected){}
  }
  private static void check(boolean condition){if(!condition)throw new AssertionError();}
}
