package com.opc.platform.companion;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.opc.platform.common.enums.ErrorCode;
import com.opc.platform.common.exception.BusinessException;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

import java.net.URI;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

@Service
public class TavilyWebSearchProvider implements WebSearchProvider {
    private final String apiKey;
    private final ObjectMapper objectMapper;

    public TavilyWebSearchProvider(@Value("${opc.companion.web-search-api-key:}") String apiKey,
                                   ObjectMapper objectMapper) {
        this.apiKey = apiKey;
        this.objectMapper = objectMapper;
    }

    @Override
    public boolean enabled() { return apiKey != null && !apiKey.isBlank(); }

    @Override
    public List<CompanionReference> search(String query) {
        if (!enabled()) throw new BusinessException(ErrorCode.SERVICE_UNAVAILABLE, "联网搜索尚未配置");
        try {
            RestClient client = RestClient.builder().baseUrl("https://api.tavily.com")
                    .requestFactory(new org.springframework.http.client.JdkClientHttpRequestFactory(
                            java.net.http.HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build()))
                    .build();
            String response = client.post().uri("/search")
                    .contentType(MediaType.APPLICATION_JSON)
                    .header("Authorization", "Bearer " + apiKey)
                    .body(Map.of("query", query, "max_results", 5, "search_depth", "basic"))
                    .retrieve().body(String.class);
            JsonNode results = objectMapper.readTree(response).path("results");
            List<CompanionReference> references = new ArrayList<>();
            for (JsonNode result : results) {
                String url = result.path("url").asText();
                URI uri = URI.create(url);
                if (!("http".equalsIgnoreCase(uri.getScheme()) || "https".equalsIgnoreCase(uri.getScheme()))
                        || uri.getHost() == null) continue;
                String snippet = result.path("content").asText();
                references.add(new CompanionReference("web", result.path("title").asText(), url,
                        snippet.length() > 220 ? snippet.substring(0, 220) + "…" : snippet));
            }
            return references;
        } catch (Exception exception) {
            throw new BusinessException(ErrorCode.UPSTREAM_ERROR, "联网搜索暂时不可用，请稍后重试");
        }
    }
}
