package com.opc.platform.companion;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.Resource;
import org.springframework.dao.DataAccessException;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.time.Duration;
import java.util.Collection;
import java.util.ArrayList;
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
            %s
            ORDER BY distance, passage_id
            LIMIT 30
            """;
    private static final String CASE_SEARCH = """
            SELECT case_id, title, content, source_url, embedding <=> CAST(? AS vector) AS distance
            FROM case_search.case_passage
            WHERE evidence_stamp = ANY (?)
            ORDER BY distance, passage_id
            LIMIT 30
            """;
    private static final String DIRECTORY_SEARCH = """
            SELECT kind, title, content, source_url, verification_status
            FROM (
                SELECT DISTINCT ON (resource_key) resource_key, kind, title, content, source_url,
                       verification_status, embedding <=> CAST(? AS vector) AS distance
                FROM directory_search.resource_passage
                WHERE evidence_stamp = ANY (?)
                ORDER BY resource_key, distance, passage_id
            ) AS closest
            WHERE distance <= ?
            ORDER BY distance, resource_key
            LIMIT ?
            """;

    private final String jdbcUrl;
    private final Properties connectionProperties = new Properties();
    private final RestClient embeddingClient;
    private final ObjectMapper objectMapper;
    private final JdbcTemplate businessDatabase;
    private final String directoryEvidenceQuery;

    @Value("${OPC_COMPANION_CASE_RAG_ENABLED:false}")
    private boolean caseSearchEnabled;

    @Value("${OPC_COMPANION_DIRECTORY_RAG_ENABLED:false}")
    private boolean directorySearchEnabled;

    public PolicyVectorSearch(ObjectMapper objectMapper, JdbcTemplate businessDatabase,
                              @Value("classpath:db/directory_vector_sources.sql") Resource directorySources,
                              @Value("${opc.companion.policy-rag.jdbc-url:}") String jdbcUrl,
                              @Value("${opc.companion.policy-rag.username:}") String username,
                              @Value("${opc.companion.policy-rag.password:}") String password,
                              @Value("${opc.companion.policy-rag.embedding-url:http://127.0.0.1:55433}") String embeddingUrl) throws IOException {
        this.jdbcUrl = jdbcUrl;
        this.objectMapper = objectMapper;
        this.businessDatabase = businessDatabase;
        this.directoryEvidenceQuery = "SELECT evidence_stamp FROM ("
                + directorySources.getContentAsString(StandardCharsets.UTF_8) + ") AS sources WHERE kind IN (?, ?)";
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
        return search(question, List.of());
    }

    public List<Hit> search(String question, Collection<Long> policyIds) {
        if (jdbcUrl.isBlank() || question == null || question.isBlank()) {
            return List.of();
        }
        try {
            return query(embedQuestion(question), policyIds);
        } catch (RestClientException | SQLException | IOException | IllegalArgumentException exception) {
            LOG.warn("Policy vector search unavailable, using site search ({})", exception.getClass().getSimpleName());
            return List.of();
        }
    }

    public boolean isCaseSearchEnabled() {
        return caseSearchEnabled && !jdbcUrl.isBlank();
    }

    public List<CompanionReference> searchDirectories(String question, boolean university, boolean platform) {
        if (!directorySearchEnabled || jdbcUrl.isBlank() || (!university && !platform)
                || question == null || question.isBlank()) {
            return List.of();
        }
        try {
            List<String> stamps = businessDatabase.queryForList(directoryEvidenceQuery, String.class,
                    university ? "university" : "", platform ? "platform" : "");
            if (stamps.isEmpty()) {
                return List.of();
            }
            String vector = embedQuestion(question);
            List<CompanionReference> hits = new ArrayList<>();
            try (var connection = DriverManager.getConnection(jdbcUrl, connectionProperties)) {
                connection.setReadOnly(true);
                try (var statement = connection.prepareStatement(DIRECTORY_SEARCH)) {
                    statement.setQueryTimeout(2);
                    statement.setString(1, vector);
                    statement.setArray(2, connection.createArrayOf("text", stamps.toArray(String[]::new)));
                    statement.setDouble(3, MAX_COSINE_DISTANCE);
                    statement.setInt(4, RESULT_LIMIT);
                    try (var rows = statement.executeQuery()) {
                        while (rows.next()) {
                            String kind = rows.getString("kind");
                            String material = "university".equals(kind) ? "university_verified"
                                    : CompanionReference.platformMaterial(rows.getString("verification_status"));
                            hits.add(new CompanionReference(kind, rows.getString("title"), rows.getString("source_url"),
                                    rows.getString("content"), material, null));
                        }
                    }
                }
            }
            return List.copyOf(hits);
        } catch (RestClientException | DataAccessException | SQLException | IOException | IllegalArgumentException exception) {
            LOG.warn("Directory vector search unavailable, using site search ({})", exception.getClass().getSimpleName());
            return List.of();
        }
    }

    public List<CaseHit> searchCases(String question, Collection<String> evidenceStamps) {
        if (!isCaseSearchEnabled() || question == null || question.isBlank() || evidenceStamps.isEmpty()) {
            return List.of();
        }
        Map<Long, CaseHit> hits = new LinkedHashMap<>();
        try {
            String vector = embedQuestion(question);
            try (var connection = DriverManager.getConnection(jdbcUrl, connectionProperties)) {
                connection.setReadOnly(true);
                try (var statement = connection.prepareStatement(CASE_SEARCH)) {
                    statement.setQueryTimeout(2);
                    statement.setString(1, vector);
                    statement.setArray(2, connection.createArrayOf("text", evidenceStamps.toArray(String[]::new)));
                    try (var results = statement.executeQuery()) {
                        while (hits.size() < RESULT_LIMIT && results.next() && results.getDouble("distance") <= MAX_COSINE_DISTANCE) {
                            long id = results.getLong("case_id");
                            hits.putIfAbsent(id, new CaseHit(id, new CompanionReference("case", results.getString("title"),
                                    results.getString("source_url"), results.getString("content"), "case_summary", null)));
                        }
                    }
                }
            }
        } catch (RestClientException | SQLException | IOException | IllegalArgumentException exception) {
            LOG.warn("Case vector search unavailable, using site search ({})", exception.getClass().getSimpleName());
            return List.of();
        }
        return List.copyOf(hits.values());
    }

    private String embedQuestion(String question) throws IOException {
        byte[] request = objectMapper.writeValueAsBytes(Map.of("text", question));
        byte[] response = embeddingClient.post().uri("/embed").contentType(MediaType.APPLICATION_JSON)
                .contentLength(request.length).body(request).retrieve().body(byte[].class);
        if (response == null) {
            throw new IllegalArgumentException("Empty embedding response");
        }
        return vectorLiteral(objectMapper.readValue(response, Embedding.class));
    }

    private List<Hit> query(String vector, Collection<Long> policyIds) throws SQLException {
        Map<Long, Hit> hits = new LinkedHashMap<>();
        String sql = SEARCH.formatted(policyIds.isEmpty() ? "" : "WHERE policy_id = ANY (?)");
        try (var connection = DriverManager.getConnection(jdbcUrl, connectionProperties)) {
            connection.setReadOnly(true);
            try (var statement = connection.prepareStatement(sql)) {
                statement.setQueryTimeout(2);
                statement.setString(1, vector);
                if (!policyIds.isEmpty()) {
                    statement.setArray(2, connection.createArrayOf("int8", policyIds.toArray(Long[]::new)));
                }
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
    public record CaseHit(long caseId, CompanionReference reference) { }
    public record Embedding(String model, double[] vector) { }
}
