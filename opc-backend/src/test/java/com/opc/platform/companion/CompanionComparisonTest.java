package com.opc.platform.companion;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.opc.platform.ai.provider.AiRuntimeSettings;
import com.opc.platform.ai.provider.AiRuntimeSettingsProvider;
import com.opc.platform.caseitem.service.CaseItemService;
import com.opc.platform.platformsite.service.PlatformSiteService;
import com.opc.platform.policy.service.PolicyService;
import com.opc.platform.policy.vo.PolicyListVO;
import com.opc.platform.universityopc.mapper.UniversityOpcMapper;
import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.test.util.ReflectionTestUtils;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Set;
import java.util.concurrent.CopyOnWriteArrayList;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class CompanionComparisonTest {
    @Test
    void retrievesPoliciesForBothNamedCitiesEvenWhenRegionFieldContainsOnlyProvince() {
        var policies = mock(PolicyService.class);
        var vectors = mock(PolicyVectorSearch.class);
        var knowledge = new SiteKnowledgeService(policies, mock(CaseItemService.class),
                mock(UniversityOpcMapper.class), mock(PlatformSiteService.class), vectors);
        when(policies.listPublicPolicies(null)).thenReturn(List.of(
                policy(1, "杭州市 OPC 支持措施", "浙江省"),
                policy(2, "杭州高新区创业护航十条", "浙江省"),
                policy(3, "苏州市 OPC 培育发展计划", "江苏省"),
                policy(4, "邯郸市 OPC 支持措施", "河北省")));
        var hangzhou = new CompanionReference("policy", "杭州政策原文", "https://example.com/hz", "算力补助");
        when(vectors.search(anyString(), eq(Set.of(1L, 2L))))
                .thenReturn(List.of(new PolicyVectorSearch.Hit(1L, hangzhou)));

        var result = knowledge.search("对比一下杭州与苏州的支持政策");

        assertThat(result).extracting(CompanionReference::url)
                .containsExactly("https://example.com/hz", "/policies/2", "/policies/3");
        verify(vectors).search(anyString(), eq(Set.of(3L)));
    }

    @Test
    void retriesTruncatedCompletionAndUsesTheProvidersDefaultOutputBudget() throws Exception {
        var json = new ObjectMapper();
        List<JsonNode> requests = new CopyOnWriteArrayList<>();
        var server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/chat/completions", exchange -> {
            requests.add(json.readTree(exchange.getRequestBody()));
            boolean first = requests.size() == 1;
            String content = first ? "杭州的主要支持是" : "杭州和苏州的完整政策比较。\n<!-- OPC_FOLLOW_UPS -->\n苏州怎样申报？";
            var response = json.createObjectNode().put("id", "mock").put("model", "deepseek-flash");
            response.putArray("choices").addObject().put("index", 0)
                    .put("finish_reason", first ? "length" : "stop")
                    .putObject("message").put("role", "assistant").put("content", content);
            byte[] bytes = json.writeValueAsBytes(response);
            exchange.getResponseHeaders().set("Content-Type", "application/json");
            exchange.sendResponseHeaders(200, bytes.length);
            try (var output = exchange.getResponseBody()) {
                output.write(bytes);
            }
        });
        server.start();
        try {
            var knowledge = mock(SiteKnowledgeService.class);
            when(knowledge.search(anyString())).thenReturn(List.of());
            var settings = mock(AiRuntimeSettingsProvider.class);
            var runtime = mock(AiRuntimeSettings.class);
            when(settings.current()).thenReturn(runtime);
            when(runtime.enabled()).thenReturn(true);
            when(runtime.provider()).thenReturn("deepseek");
            when(runtime.apiFormat()).thenReturn("openai_compatible");
            when(runtime.apiBaseUrl()).thenReturn("http://127.0.0.1:" + server.getAddress().getPort());
            when(runtime.model()).thenReturn("deepseek-flash");
            when(runtime.apiKey()).thenReturn("test-key");
            var service = new CompanionService(knowledge, new SiteSearchTool(knowledge), mock(WebSearchProvider.class), settings);
            ReflectionTestUtils.setField(service, "systemPrompt", new ByteArrayResource("Compare policies".getBytes(StandardCharsets.UTF_8)));

            var result = service.chat(new CompanionService.ChatRequest("对比杭州和苏州政策", "site", List.of()));

            assertThat(result.aiGenerated()).isTrue();
            assertThat(result.answer()).isEqualTo("杭州和苏州的完整政策比较。");
            assertThat(result.followUpQuestions()).containsExactly("苏州怎样申报？");
            assertThat(requests).hasSize(2).allSatisfy(node -> {
                assertThat(node.hasNonNull("max_tokens")).isFalse();
                assertThat(node.hasNonNull("max_completion_tokens")).isFalse();
            });
            assertThat(requests.get(1).path("tools").isEmpty()).isTrue();
        } finally {
            server.stop(0);
        }
    }

    private PolicyListVO policy(long id, String title, String province) {
        var policy = new PolicyListVO();
        policy.setId(id);
        policy.setTitle(title);
        policy.setRegionName(province);
        return policy;
    }
}
