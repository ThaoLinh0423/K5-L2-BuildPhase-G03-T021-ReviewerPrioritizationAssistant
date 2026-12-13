package com.reviewer.agent;

import jakarta.validation.constraints.NotNull;

public record AgentSessionRequest(@NotNull Long sessionId) {}
