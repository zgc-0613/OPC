package com.opc.platform.companion;

import java.util.List;

public interface WebSearchProvider {
    boolean enabled();
    List<CompanionReference> search(String query);
}
