package com.opc.platform.companion;

import com.opc.platform.common.enums.ErrorCode;
import com.opc.platform.common.exception.BusinessException;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.util.concurrent.ConcurrentHashMap;

@Component
public class CompanionGuestLimiter {
    private static final long WINDOW = Duration.ofMinutes(10).toMillis();
    private final ConcurrentHashMap<String, Bucket> buckets = new ConcurrentHashMap<>();

    public void acquire(HttpServletRequest request) {
        long now = System.currentTimeMillis();
        if (buckets.size() > 10_000) {
            buckets.entrySet().removeIf(entry -> now - entry.getValue().startedAt() >= WINDOW);
        }
        String ip = request.getRemoteAddr();
        if ("127.0.0.1".equals(ip) || "0:0:0:0:0:0:0:1".equals(ip)) {
            String forwarded = request.getHeader("X-Real-IP");
            if (forwarded != null && forwarded.matches("[0-9a-fA-F:.]{3,45}")) ip = forwarded;
        }
        Bucket next = buckets.compute(ip, (key, old) -> old == null || now - old.startedAt() >= WINDOW
                ? new Bucket(now, 1) : new Bucket(old.startedAt(), old.count() + 1));
        if (next.count() > 8) {
            throw new BusinessException(ErrorCode.TOO_MANY_REQUESTS, "提问太频繁，请稍后再试（每 10 分钟最多 8 次）");
        }
    }

    private record Bucket(long startedAt, int count) { }
}
