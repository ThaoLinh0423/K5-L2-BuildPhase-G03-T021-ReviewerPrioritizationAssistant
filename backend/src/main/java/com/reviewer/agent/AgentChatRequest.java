package com.reviewer.agent;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.util.List;

public record AgentChatRequest(
 @NotNull Long sessionId,
 @NotBlank @Size(max = 4000) String message,
 String imageId,
 String boxId,
 List<String> historyRequestIds
) {}
