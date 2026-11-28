package com.opc.platform.companion;

import lombok.RequiredArgsConstructor;
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.stereotype.Component;

import java.util.List;

@Component
@RequiredArgsConstructor
public class SiteSearchTool {
    private final SiteKnowledgeService knowledgeService;

    @Tool(description = "检索壹企经纬公开的政策、案例、高校 OPC 与平台资料。输入简短关键词，返回标题、摘要和可访问链接。")
    public List<CompanionReference> searchSite(String keyword, ToolContext context) {
        List<CompanionReference> found = knowledgeService.search(
                keyword == null ? "" : keyword.substring(0, Math.min(80, keyword.length())));
        Object holder = context.getContext().get("references");
        if (holder instanceof List<?> list) {
            @SuppressWarnings("unchecked") List<CompanionReference> references = (List<CompanionReference>) list;
            synchronized (references) {
                for (CompanionReference item : found) {
                    if (!references.contains(item) && references.size() < 10) references.add(item);
                }
            }
        }
        return found;
    }
}
