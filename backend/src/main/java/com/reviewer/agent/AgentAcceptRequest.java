package com.reviewer.agent;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;

public record AgentAcceptRequest(
 @NotNull Long sessionId,
 @Min(0) @Max(86_400_000) Long durationMs
) {}
