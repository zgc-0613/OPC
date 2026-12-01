package com.opc.platform.companion;

import com.opc.platform.ai.provider.AiRuntimeSettings;
import com.opc.platform.ai.provider.AiRuntimeSettingsProvider;
import com.opc.platform.common.enums.ErrorCode;
import com.opc.platform.common.exception.BusinessException;
import jakarta.validation.constraints.Size;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.openai.OpenAiChatModel;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.ai.openai.api.OpenAiApi;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.Resource;

import java.net.URI;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;

@Service
@RequiredArgsConstructor
@Slf4j
public class CompanionService {
    private static final Pattern FOLLOW_UP_SECTION = Pattern.compile("(?im)^\\h*<!--\\h*OPC_FOLLOW_UPS\\h*-->\\h*$");
    private static final Pattern LIST_PREFIX = Pattern.compile("^\\h*(?:[-*•]|\\d+[.、)])\\h*");
    private final SiteKnowledgeService siteKnowledgeService;
    private final SiteSearchTool siteSearchTool;
    private final WebSearchProvider webSearchProvider;
    private final AiRuntimeSettingsProvider runtimeSettingsProvider;

    @Value("${opc.companion.deepseek-api-key:}")
    private String deepseekApiKey;

    @Value("${opc.companion.deepseek-model:deepseek-flash}")
    private String deepseekModel;

    @Value("classpath:/prompts/site-companion-system.txt")
    private Resource systemPrompt;

    public Status status() {
        return new Status(modelSettings() != null, webSearchProvider.enabled(), 8);
    }

    public Reply chat(ChatRequest request) {
        String mode = request.mode() == null ? "auto" : request.mode();
        if (!List.of("auto", "site", "web").contains(mode)) {
            throw new BusinessException(ErrorCode.BAD_REQUEST, "无效的搜索模式");
        }
        if ("web".equals(mode) && !webSearchProvider.enabled()) {
            throw new BusinessException(ErrorCode.SERVICE_UNAVAILABLE, "联网搜索尚未配置");
        }
        String question = request.message().trim();
        List<CompanionReference> references = Collections.synchronizedList(new ArrayList<>("web".equals(mode)
                ? webSearchProvider.search(question) : siteKnowledgeService.search(question)));
        ModelSettings settings = modelSettings();
        if (settings == null) {
            String answer = references.isEmpty() ? "暂未找到相关资料。DeepSeek API 尚未配置，配置后即可进行智能对话。"
                    : "找到以下相关资料。DeepSeek API 尚未配置，当前先展示检索结果；配置后可继续追问并获得归纳回答。";
            return reply(answer, references, false, question);
        }
        try {
            OpenAiApi api = OpenAiApi.builder()
                    .baseUrl(settings.baseUrl())
                    .completionsPath("/chat/completions")
                    .apiKey(settings.apiKey())
                    .build();
            var options = OpenAiChatOptions.builder().model(settings.model()).temperature(0.2);
            if ("api.deepseek.com".equalsIgnoreCase(URI.create(settings.baseUrl()).getHost())) {
                options.extraBody(Map.of("thinking", Map.of("type", "disabled")));
            }
            OpenAiChatModel model = OpenAiChatModel.builder()
                    .openAiApi(api)
                    .defaultOptions(options.build())
                    .build();
            ChatClient client = ChatClient.create(model);
            Completion completion = generate(client, question, mode, request.history(), references, true);
            if (completion.incomplete() && !completion.filtered()) {
                completion = generate(client, question, mode, request.history(), references, false);
            }
            if (completion.incomplete()) {
                return reply(references.isEmpty() ? "暂时无法生成完整回答，可以重试。"
                        : "暂时无法生成完整回答，下方是已找到的资料。", references, false, question);
            }
            return reply(completion.text(), references, true, question);
        } catch (Exception exception) {
            log.warn("Companion response generation failed ({})", exception.getClass().getSimpleName());
            if (!references.isEmpty()) {
                return reply("DeepSeek 暂时无法生成回答，以下是找到的资料。", references, false, question);
            }
            throw new BusinessException(ErrorCode.UPSTREAM_ERROR, "DeepSeek 暂时无法回答，请稍后重试");
        }
    }

    private Completion generate(ChatClient client, String question, String mode, List<HistoryItem> history,
                                List<CompanionReference> references, boolean enableTools) {
        String prompt = buildPrompt(question, mode, history, references);
        if (!enableTools) {
            prompt += "\n根据上面的现有证据直接写完回答。优先写完整的比较和结论，再给追问。资料缺项时标注未核实。";
        }
        var request = client.prompt().system(systemPrompt, StandardCharsets.UTF_8).user(prompt);
        if (enableTools) {
            request.tools(siteSearchTool).toolContext(Map.of("references", references));
        }
        var response = request.call().chatResponse();
        var result = response == null ? null : response.getResult();
        if (result == null) {
            return new Completion("", "");
        }
        return new Completion(result.getOutput().getText(), result.getMetadata().getFinishReason());
    }

    private Reply reply(String rawAnswer, List<CompanionReference> references, boolean aiGenerated, String question) {
        String[] parts = FOLLOW_UP_SECTION.split(rawAnswer, 2);
        String answer = parts[0].strip();
        List<String> followUps = parts.length == 2 ? parts[1].lines()
                .map(line -> LIST_PREFIX.matcher(line).replaceFirst("").strip())
                .filter(line -> line.length() <= 100 && (line.endsWith("？") || line.endsWith("?")))
                .filter(line -> !withoutQuestionMark(line).equals(withoutQuestionMark(question)))
                .distinct().limit(3).toList() : List.of();
        if (followUps.isEmpty() && !references.isEmpty()) {
            followUps = suggestedFromReference(references.get(0)).stream()
                    .filter(line -> !withoutQuestionMark(line).equals(withoutQuestionMark(question))).toList();
        }
        return new Reply(answer.isEmpty() ? "暂时无法生成回答，请换一种问法。" : answer,
                List.copyOf(references), aiGenerated && !answer.isEmpty(), followUps);
    }

    private List<String> suggestedFromReference(CompanionReference reference) {
        String topic = reference.title();
        if (topic == null || topic.isBlank() || topic.length() > 72) {
            return List.of();
        }
        return switch (reference.type()) {
            case "policy" -> List.of(topic + "的适用对象和申请条件有哪些？", "怎么核实" + topic + "的申报时间和办理渠道？");
            case "case" -> List.of(topic + "采用了哪些工具或方法？", topic + "有哪些可以借鉴的做法？");
            case "university", "platform" -> List.of(topic + "提供哪些资源和服务？", "怎么申请或使用" + topic + "的服务？");
            default -> List.of("关于" + topic + "，还有哪些信息可以进一步核实？");
        };
    }

    private String withoutQuestionMark(String text) {
        return text.strip().replaceFirst("[？?]$", "");
    }

    private String buildPrompt(String question, String mode, List<HistoryItem> history,
                               List<CompanionReference> references) {
        String searchScope = switch (mode) {
            case "web" -> "联网";
            case "site" -> "站内";
            default -> "智能（优先使用站内资料）";
        };
        StringBuilder text = new StringBuilder("当前检索模式：").append(searchScope).append('\n');
        if (history != null) {
            history.stream().skip(Math.max(0, history.size() - 6)).forEach(item -> {
                if (item != null && item.content() != null) {
                    text.append("历史").append("assistant".equals(item.role()) ? "助手" : "用户")
                            .append("：").append(item.content(), 0, Math.min(item.content().length(), 500)).append('\n');
                }
            });
        }
        text.append("当前问题：").append(question).append("\n公开检索结果：\n");
        if (references.isEmpty()) text.append("无匹配资料\n");
        for (CompanionReference item : references) {
            String material = item.materialType() == null ? item.type() : switch (item.materialType()) {
                case "policy_full_text" -> "政策全文";
                case "policy_reprint" -> "政策转载全文";
                case "policy_summary" -> "政策摘要";
                case "case_summary" -> "已核验案例资料";
                case "university_verified" -> "已核验高校资料";
                case "platform_directory" -> "平台目录";
                case "platform_pending" -> "平台目录线索（待核验）";
                case "news_report" -> "新闻报道";
                case "press_conference" -> "发布会实录";
                default -> item.type();
            };
            text.append("- [").append(material).append("] ").append(item.title());
            if (item.page() != null) {
                text.append("（第 ").append(item.page()).append(" 页）");
            }
            text.append(" | ").append(item.snippet()).append(" | ").append(item.url()).append('\n');
        }
        return text.toString();
    }

    private ModelSettings modelSettings() {
        if (deepseekApiKey != null && !deepseekApiKey.isBlank()) {
            return new ModelSettings("https://api.deepseek.com", deepseekModel, deepseekApiKey);
        }
        try {
            AiRuntimeSettings current = runtimeSettingsProvider.current();
            if (current.enabled() && current.provider() != null
                    && current.provider().toLowerCase().contains("deepseek")
                    && "openai_compatible".equalsIgnoreCase(current.apiFormat())) {
                return new ModelSettings(current.apiBaseUrl(), current.model(), current.apiKey());
            }
        } catch (BusinessException ignored) {
            // The companion can still show public search results before a model is configured.
        }
        return null;
    }

    public record ChatRequest(String message, String mode, List<HistoryItem> history) { }
    public record HistoryItem(@jakarta.validation.constraints.Pattern(regexp = "user|assistant") String role,
                              @Size(max = 500) String content) { }
    public record Reply(String answer, List<CompanionReference> references, boolean aiGenerated,
                        List<String> followUpQuestions) { }
    public record Status(boolean modelReady, boolean webReady, int guestLimitPerTenMinutes) { }
    private record ModelSettings(String baseUrl, String model, String apiKey) { }

    private record Completion(String text, String finishReason) {
        boolean incomplete() {
            return filtered() || "length".equalsIgnoreCase(finishReason) || text == null
                    || FOLLOW_UP_SECTION.split(text, 2)[0].isBlank();
        }

        boolean filtered() {
            return "content_filter".equalsIgnoreCase(finishReason);
        }
    }
}
