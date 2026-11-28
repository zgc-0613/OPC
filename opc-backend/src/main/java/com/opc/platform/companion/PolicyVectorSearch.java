package com.opc.platform.companion;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

import java.io.IOException;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.StringJoiner;

@Service
public class PolicyVectorSearch {
    private static final Logger LOG = LoggerFactory.getLogger(PolicyVectorSearch.class);
    private static final String MODEL = "BAAI/bge-small-zh-v1.5";
    private static final int DIMENSIONS = 512;
    private static final int RESULT_LIMIT = 3;
    private static final double MAX_COSINE_DISTANCE = 0.46;
    private static final String SEARCH = """
            SELECT policy_id, COALESCE(NULLIF(source_title, ''), title) AS reference_title,
                   content, source_url, page_no, embedding <=> CAST(? AS vector) AS distance,
                   CASE WHEN material_type = 'policy_full_text' AND source_type = 'reprint'
                        THEN 'policy_reprint' ELSE material_type END AS material_type
            FROM policy_search.policy_passage
            ORDER BY distance, passage_id
            LIMIT 30
            """;

    private final String jdbcUrl;
    private final Properties connectionProperties = new Properties();
    private final RestClient embeddingClient;
    private final ObjectMapper objectMapper;

    public PolicyVectorSearch(ObjectMapper objectMapper,
                              @Value("${opc.companion.policy-rag.jdbc-url:}") String jdbcUrl,
                              @Value("${opc.companion.policy-rag.username:}") String username,
                              @Value("${opc.companion.policy-rag.password:}") String password,
                              @Value("${opc.companion.policy-rag.embedding-url:http://127.0.0.1:55433}") String embeddingUrl) {
        this.jdbcUrl = jdbcUrl;
        this.objectMapper = objectMapper;
        connectionProperties.setProperty("user", username);
        connectionProperties.setProperty("password", password);
        connectionProperties.setProperty("connectTimeout", "2");
        connectionProperties.setProperty("socketTimeout", "3");
        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(Duration.ofMillis(700));
        factory.setReadTimeout(Duration.ofSeconds(3));
        embeddingClient = RestClient.builder().baseUrl(embeddingUrl).requestFactory(factory).build();
    }

    public List<Hit> search(String question) {
        if (jdbcUrl.isBlank() || question == null || question.isBlank()) {
            return List.of();
        }
        try {
            byte[] request = objectMapper.writeValueAsBytes(Map.of("text", question));
            byte[] response = embeddingClient.post().uri("/embed").contentType(MediaType.APPLICATION_JSON)
                    .contentLength(request.length).body(request).retrieve().body(byte[].class);
            if (response == null) {
                throw new IllegalArgumentException("Empty policy embedding response");
            }
            return query(vectorLiteral(objectMapper.readValue(response, Embedding.class)));
        } catch (RestClientException | SQLException | IOException | IllegalArgumentException exception) {
            LOG.warn("Policy vector search unavailable, using site search ({})", exception.getClass().getSimpleName());
            return List.of();
        }
    }

    private List<Hit> query(String vector) throws SQLException {
        Map<Long, Hit> hits = new LinkedHashMap<>();
        try (var connection = DriverManager.getConnection(jdbcUrl, connectionProperties)) {
            connection.setReadOnly(true);
            try (var statement = connection.prepareStatement(SEARCH)) {
                statement.setQueryTimeout(2);
                statement.setString(1, vector);
                try (var results = statement.executeQuery()) {
                    while (hits.size() < RESULT_LIMIT && results.next() && results.getDouble("distance") <= MAX_COSINE_DISTANCE) {
                        long policyId = results.getLong("policy_id");
                        hits.putIfAbsent(policyId, new Hit(policyId, new CompanionReference("policy",
                                results.getString("reference_title"), results.getString("source_url"),
                                results.getString("content"), results.getString("material_type"),
                                results.getObject("page_no", Integer.class))));
                    }
                }
            }
        }
        return List.copyOf(hits.values());
    }

    private String vectorLiteral(Embedding response) {
        if (response == null || !MODEL.equals(response.model())
                || response.vector() == null || response.vector().length != DIMENSIONS) {
            throw new IllegalArgumentException("Unexpected policy embedding model or dimensions");
        }
        var vector = new StringJoiner(",", "[", "]");
        for (double value : response.vector()) {
            if (!Double.isFinite(value)) {
                throw new IllegalArgumentException("Non-finite policy embedding");
            }
            vector.add(Double.toString(value));
        }
        return vector.toString();
    }

    public record Hit(long policyId, CompanionReference reference) { }
    public record Embedding(String model, double[] vector) { }
}
