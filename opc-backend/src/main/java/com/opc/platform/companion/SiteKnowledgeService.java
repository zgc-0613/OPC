package com.opc.platform.companion;

import com.opc.platform.caseitem.service.CaseItemService;
import com.opc.platform.platformsite.service.PlatformSiteService;
import com.opc.platform.policy.service.PolicyService;
import com.opc.platform.policy.vo.PolicyListVO;
import com.opc.platform.universityopc.mapper.UniversityOpcMapper;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.HashSet;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Pattern;
import java.util.stream.Collectors;

@Service
@RequiredArgsConstructor
public class SiteKnowledgeService {
    private static final Pattern PLACE_PAIR = Pattern.compile(
            "([\\p{IsHan}]{2,12}?)\\s*(?:以及|和|与|及|、|对比|比较|(?i:vs)\\.?)\\s*"
                    + "([\\p{IsHan}]{2,12}?)(?=\\s*(?:的|支持|补贴|创业|政策|各自|分别|有何|有哪些|有什么|哪个|怎么|相比|对比|比较|[，,。？?]|$))");
    private static final List<String> PLACE_SUFFIXES = List.of("市", "省", "自治区", "高新区", "工业园区", "区", "县");
    private static final int REFERENCES_PER_PLACE = 4;

    private final PolicyService policyService;
    private final CaseItemService caseItemService;
    private final UniversityOpcMapper universityOpcMapper;
    private final PlatformSiteService platformSiteService;
    private final PolicyVectorSearch policyVectorSearch;

    public List<CompanionReference> search(String question) {
        String query = question == null ? "" : question.trim().toLowerCase(Locale.ROOT);
        List<CompanionReference> all = new ArrayList<>();
        boolean mentionsCases = query.contains("案例") || query.contains("实例") || query.contains("创业项目");
        boolean mentionsUniversity = query.contains("高校") || query.contains("大学");
        boolean mentionsPlatform = query.contains("平台") || query.contains("网站");
        boolean mentionsOtherMaterial = mentionsCases || mentionsUniversity || mentionsPlatform;
        boolean specific = query.contains("政策") || mentionsOtherMaterial;
        boolean searchPolicies = !specific || query.contains("政策");
        boolean searchUniversities = !specific || mentionsUniversity;
        boolean searchPlatforms = !specific || mentionsPlatform;
        List<PolicyVectorSearch.Hit> policyHits = List.of();
        List<PolicyVectorSearch.CaseHit> caseHits = List.of();
        if (searchPolicies) {
            var publicPolicies = policyService.listPublicPolicies(null);
            if (!mentionsOtherMaterial) {
                List<CompanionReference> comparison = comparisonPolicies(query, publicPolicies);
                if (!comparison.isEmpty()) {
                    return comparison;
                }
            }
            var publicIds = publicPolicies.stream().map(item -> item.getId()).collect(Collectors.toSet());
            policyHits = policyVectorSearch.search(question).stream()
                    .filter(hit -> publicIds.contains(hit.policyId())).toList();
            publicPolicies.forEach(item -> all.add(new CompanionReference(
                    "policy", item.getTitle(), "/policies/" + item.getId(),
                    brief(item.getRegionName(), item.getSummary()))));
        }
        if (!specific || mentionsCases) {
            if (policyVectorSearch.isCaseSearchEnabled()) {
                caseHits = policyVectorSearch.searchCases(question, caseItemService.listEligibleVectorEvidenceStamps());
            }
            caseItemService.listPublicCaseItems(null).forEach(item -> all.add(new CompanionReference(
                    "case", item.getTitle(), "/cases/" + item.getId(),
                    brief(item.getRegionName(), item.getSummary()))));
        }
        if (searchUniversities) {
            for (Map<String, Object> item : universityOpcMapper.selectPublicRecords()) {
                all.add(new CompanionReference("university", str(item.get("name")), "/university-opc",
                        brief(str(item.get("institution")), str(item.get("summary")))));
            }
        }
        if (searchPlatforms) {
            platformSiteService.listPublishedSites().forEach(item -> all.add(new CompanionReference(
                    "platform", item.getName(), safeWebUrl(item.getUrl()),
                    brief(item.getCategory(), item.getSummary()),
                    CompanionReference.platformMaterial(item.getVerificationStatus()), null)));
        }
        List<Scored> ranked = all.stream()
                .map(item -> new Scored(item, score(query, item)))
                .sorted(Comparator.comparingInt(Scored::score).reversed())
                .toList();
        var directoryHits = searchUniversities || searchPlatforms
                ? policyVectorSearch.searchDirectories(question, searchUniversities, searchPlatforms) : List.<CompanionReference>of();
        if (!policyHits.isEmpty() || !caseHits.isEmpty() || !directoryHits.isEmpty()) {
            var matchedLinks = new HashSet<String>();
            policyHits.forEach(hit -> matchedLinks.add("/policies/" + hit.policyId()));
            caseHits.forEach(hit -> matchedLinks.add("/cases/" + hit.caseId()));
            List<CompanionReference> merged = new ArrayList<>(directoryHits);
            policyHits.stream().map(PolicyVectorSearch.Hit::reference).forEach(merged::add);
            caseHits.stream().map(PolicyVectorSearch.CaseHit::reference).forEach(merged::add);
            if (merged.size() >= 6) {
                return List.copyOf(merged.subList(0, 6));
            }
            ranked.stream().filter(item -> item.score() > 0)
                    .map(Scored::reference)
                    .filter(ref -> !matchedLinks.contains(ref.url()))
                    .filter(ref -> directoryHits.stream().noneMatch(hit -> hit.type().equals(ref.type()) && hit.title().equals(ref.title())))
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

    private List<CompanionReference> comparisonPolicies(String query, List<PolicyListVO> policies) {
        var matcher = PLACE_PAIR.matcher(query);
        while (matcher.find()) {
            String first = knownPlace(matcher.group(1), policies);
            String second = knownPlace(matcher.group(2), policies);
            if (first.isEmpty() || second.isEmpty() || first.equals(second)) {
                continue;
            }
            List<CompanionReference> results = new ArrayList<>(policiesForPlace(query, first, second, policies));
            results.addAll(policiesForPlace(query, second, first, policies));
            return results.stream().distinct().toList();
        }
        return List.of();
    }

    private String knownPlace(String candidate, List<PolicyListVO> policies) {
        for (int start = 0; start <= candidate.length() - 2; start++) {
            String place = candidate.substring(start);
            boolean known = policies.stream().anyMatch(policy -> {
                String label = policyLabel(policy);
                return place.equals(policy.getRegionName()) || PLACE_SUFFIXES.stream().anyMatch(suffix ->
                        (place + suffix).equals(policy.getRegionName()) || label.contains(place + suffix)
                                || (place.endsWith(suffix) && label.contains(place)));
            });
            if (known) {
                return place;
            }
        }
        return "";
    }

    private List<CompanionReference> policiesForPlace(String query, String place, String otherPlace,
                                                       List<PolicyListVO> policies) {
        var scoped = policies.stream()
                .filter(policy -> str(policy.getRegionName()).startsWith(place) || policyLabel(policy).contains(place))
                .toList();
        if (scoped.isEmpty()) {
            return List.of();
        }
        String localQuery = query.replace(otherPlace, "");
        var ids = scoped.stream().map(PolicyListVO::getId).collect(Collectors.toSet());
        Map<Long, CompanionReference> results = new LinkedHashMap<>();
        policyVectorSearch.search(localQuery, ids).stream().filter(hit -> ids.contains(hit.policyId())).limit(2)
                .forEach(hit -> results.put(hit.policyId(), hit.reference()));
        scoped.stream().sorted(Comparator.comparingInt((PolicyListVO policy) ->
                        score(localQuery, comparisonReference(policy))).reversed())
                .filter(policy -> !results.containsKey(policy.getId()))
                .limit(REFERENCES_PER_PLACE - results.size())
                .forEach(policy -> results.put(policy.getId(), comparisonReference(policy)));
        return List.copyOf(results.values());
    }

    private String policyLabel(PolicyListVO policy) {
        return str(policy.getTitle()) + " " + str(policy.getIssuingBody());
    }

    private CompanionReference comparisonReference(PolicyListVO policy) {
        String context = String.join(" · ", str(policy.getRegionName()), str(policy.getIssuingBody()),
                policy.getPublishDate() == null ? "" : policy.getPublishDate().toString());
        return new CompanionReference("policy", policy.getTitle(), "/policies/" + policy.getId(),
                brief(context, policy.getSummary()));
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
