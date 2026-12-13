package com.reviewer.agent;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import java.util.List;

public record AgentEvaluationChatRequest(
 @NotBlank @Size(max = 4000) String message,
 List<String> historyRequestIds
) {}
