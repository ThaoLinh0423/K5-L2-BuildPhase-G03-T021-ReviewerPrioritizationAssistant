package com.reviewer.dto.request;
import jakarta.validation.constraints.*;
import com.reviewer.enums.ReviewMode;
public record SettingsRequest(@NotNull ReviewMode mode,@NotNull @Min(5) @Max(50) Integer budgetPercent,boolean blind) {}
