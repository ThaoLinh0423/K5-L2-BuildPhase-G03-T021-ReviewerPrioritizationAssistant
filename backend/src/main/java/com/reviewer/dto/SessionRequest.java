package com.reviewer.dto;
import jakarta.validation.constraints.*; import com.reviewer.enums.ReviewMode;
public record SessionRequest(@NotNull Long taskId,@NotNull ReviewMode mode,@NotNull @Min(5) @Max(50) Integer budgetPercent) {}
