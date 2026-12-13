package com.reviewer.agent;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record AgentFeedbackRequest(
 @NotNull Long sessionId,
 @NotBlank String requestId,
 boolean helpful,
 @Size(max = 1000) String comment
) {}
