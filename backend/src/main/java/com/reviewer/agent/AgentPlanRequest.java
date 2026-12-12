package com.reviewer.agent;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import java.util.List;

public record AgentPlanRequest(
 @NotNull Long sessionId,
 @Min(5) @Max(50) Integer percent,
 Double budgetMinutes,
 Integer maxImages,
 Float secondsPerImage,
 String className,
 List<String> statuses,
 Boolean excludeReviewed,
 String sortBy
) {}
