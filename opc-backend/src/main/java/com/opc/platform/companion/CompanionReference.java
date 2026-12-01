package com.opc.platform.companion;

public record CompanionReference(String type, String title, String url, String snippet,
                                 String materialType, Integer page) {
    public CompanionReference(String type, String title, String url, String snippet) {
        this(type, title, url, snippet, null, null);
    }

    static String platformMaterial(String verificationStatus) {
        return "verified".equals(verificationStatus) ? "platform_directory" : "platform_pending";
    }
}
