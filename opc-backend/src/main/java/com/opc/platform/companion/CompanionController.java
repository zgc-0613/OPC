package com.opc.platform.companion;

import com.opc.platform.common.result.Result;
import com.opc.platform.companion.CompanionService.HistoryItem;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import jakarta.validation.constraints.Pattern;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

@RestController
@RequiredArgsConstructor
@RequestMapping("/api/public/companion")
public class CompanionController {
    private final CompanionService companionService;
    private final CompanionGuestLimiter guestLimiter;

    @GetMapping("/status")
    public Result<CompanionService.Status> status() {
        return Result.success(companionService.status());
    }

    @PostMapping("/chat")
    public Result<CompanionService.Reply> chat(@Valid @RequestBody ChatInput input, HttpServletRequest request) {
        guestLimiter.acquire(request);
        return Result.success(companionService.chat(new CompanionService.ChatRequest(
                input.message(), input.mode(), input.history())));
    }

    public record ChatInput(@NotBlank @Size(max = 500) String message,
                            @Pattern(regexp = "auto|site|web") String mode,
                            @Size(max = 6) List<@Valid HistoryItem> history) { }
}
