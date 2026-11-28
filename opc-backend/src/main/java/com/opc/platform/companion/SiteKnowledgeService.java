package com.opc.platform.companion;

import com.opc.platform.caseitem.service.CaseItemService;
import com.opc.platform.platformsite.service.PlatformSiteService;
import com.opc.platform.policy.service.PolicyService;
import com.opc.platform.universityopc.mapper.UniversityOpcMapper;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.stream.Collectors;

@Service
@RequiredArgsConstructor
public class SiteKnowledgeService {
    private final PolicyService policyService;
    private final CaseItemService caseItemService;
    private final UniversityOpcMapper universityOpcMapper;
    private final PlatformSiteService platformSiteService;
    private final PolicyVectorSearch policyVectorSearch;

    public List<CompanionReference> search(String question) {
        String query = question == null ? "" : question.trim().toLowerCase(Locale.ROOT);
        List<CompanionReference> all = new ArrayList<>();
        boolean specific = query.contains("政策") || query.contains("案例") || query.contains("高校")
                || query.contains("大学") || query.contains("平台") || query.contains("网站");
        boolean searchPolicies = !specific || query.contains("政策");
        List<PolicyVectorSearch.Hit> policyHits = List.of();
        if (searchPolicies) {
            var publicPolicies = policyService.listPublicPolicies(null);
            var publicIds = publicPolicies.stream().map(item -> item.getId()).collect(Collectors.toSet());
            policyHits = policyVectorSearch.search(question).stream()
                    .filter(hit -> publicIds.contains(hit.policyId())).toList();
            publicPolicies.forEach(item -> all.add(new CompanionReference(
                    "policy", item.getTitle(), "/policies/" + item.getId(),
                    brief(item.getRegionName(), item.getSummary()))));
        }
        if (!specific || query.contains("案例")) {
            caseItemService.listPublicCaseItems(null).forEach(item -> all.add(new CompanionReference(
                    "case", item.getTitle(), "/cases/" + item.getId(),
                    brief(item.getRegionName(), item.getSummary()))));
        }
        if (!specific || query.contains("高校") || query.contains("大学")) {
            for (Map<String, Object> item : universityOpcMapper.selectPublicRecords()) {
                all.add(new CompanionReference("university", str(item.get("name")), "/university-opc",
                        brief(str(item.get("institution")), str(item.get("summary")))));
            }
        }
        if (!specific || query.contains("平台") || query.contains("网站")) {
            platformSiteService.listPublishedSites().forEach(item -> all.add(new CompanionReference(
                    "platform", item.getName(), safeWebUrl(item.getUrl()),
                    brief(item.getCategory(), item.getSummary()))));
        }
        List<Scored> ranked = all.stream()
                .map(item -> new Scored(item, score(query, item)))
                .sorted(Comparator.comparingInt(Scored::score).reversed())
                .toList();
        if (!policyHits.isEmpty()) {
            var matchedPolicyLinks = policyHits.stream()
                    .map(hit -> "/policies/" + hit.policyId()).collect(Collectors.toSet());
            List<CompanionReference> merged = new ArrayList<>(policyHits.stream().map(PolicyVectorSearch.Hit::reference).toList());
            ranked.stream().filter(item -> item.score() > 0)
                    .map(Scored::reference)
                    .filter(ref -> !matchedPolicyLinks.contains(ref.url()))
                    .limit(6 - merged.size())
                    .forEach(merged::add);
            return List.copyOf(merged);
        }
        if (ranked.isEmpty()) return List.of();
        if (ranked.get(0).score() == 0) {
            String remainder = query.replaceAll("政策|案例|高校|大学|平台|网站|opc|有哪些|有什么|什么|推荐|查找|查询|给我|相关|资料|的|[？?\\s]", "");
            return specific && remainder.isBlank() ? all.stream().limit(6).toList() : List.of();
        }
        return ranked.stream()
                .filter(item -> item.score() > 0)
                .limit(6)
                .map(Scored::reference)
                .toList();
    }

    private int score(String query, CompanionReference item) {
        String title = str(item.title()).toLowerCase(Locale.ROOT);
        String body = str(item.snippet()).toLowerCase(Locale.ROOT);
        int score = 0;
        for (int index = 0; index + 1 < query.length(); index++) {
            String pair = query.substring(index, index + 2);
            if (pair.isBlank() || pair.matches(".*[\\s，。？！、].*")) continue;
            if (title.contains(pair)) score += 4;
            else if (body.contains(pair)) score++;
        }
        return score;
    }

    private String brief(String prefix, String summary) {
        String value = (str(prefix) + " · " + str(summary)).replaceAll("\\s+", " ").trim();
        return value.length() > 220 ? value.substring(0, 220) + "…" : value;
    }

    private String str(Object value) { return value == null ? "" : String.valueOf(value); }

    private String safeWebUrl(String value) {
        if (value == null) return "/platforms";
        try {
            java.net.URI uri = java.net.URI.create(value);
            return ("https".equalsIgnoreCase(uri.getScheme()) || "http".equalsIgnoreCase(uri.getScheme()))
                    && uri.getHost() != null ? uri.toString() : "/platforms";
        } catch (IllegalArgumentException exception) {
            return "/platforms";
        }
    }

    private record Scored(CompanionReference reference, int score) { }
}
