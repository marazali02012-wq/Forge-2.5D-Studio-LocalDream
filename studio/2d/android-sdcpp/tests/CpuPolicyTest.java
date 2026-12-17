package com.forgestudio.sdcpp;
public final class CpuPolicyTest {
  public static void main(String[] args) {
    check(CpuPolicy.validSize(384,384)&&CpuPolicy.validSize(512,768)&&!CpuPolicy.validSize(768,768));
    check(CpuPolicy.isGguf(new byte[]{'G','G','U','F'})&&!CpuPolicy.isGguf(new byte[]{'P','K',3,4}));
    String hash=CpuPolicy.TINY_SHA;byte[] exact=new byte[32];
    for(int i=0;i<exact.length;i++)exact[i]=(byte)Integer.parseInt(hash.substring(i*2,i*2+2),16);
    check(CpuPolicy.knownTiny(1_060_307_606L,exact)&&!CpuPolicy.knownTiny(1_060_307_605L,exact));
    exact[0]^=1;check(!CpuPolicy.knownTiny(1_060_307_606L,exact));
    check(CpuPolicy.validPrompt("Türkçe")&&!CpuPolicy.validPrompt("")&&!CpuPolicy.validPrompt("ş".repeat(801)));
    check(CpuPolicy.parseSeed("83511")==83511&&CpuPolicy.parseSeed("4294967295")==4294967295L);
    try {CpuPolicy.parseSeed("4294967296");throw new AssertionError();}catch(IllegalArgumentException expected){}
  }
  private static void check(boolean condition){if(!condition)throw new AssertionError();}
}
