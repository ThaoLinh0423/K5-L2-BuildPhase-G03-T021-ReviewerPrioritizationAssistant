package com.reviewer.dto.request;
import jakarta.validation.constraints.*;
import com.reviewer.enums.*;
import java.util.List;
import java.util.Map;
public record ResultRequest(@NotNull ReviewStatus status,@NotNull List<ErrorType> confirmedErrors,@NotNull List<Map<String,Object>> correctedLabels,@Min(0) long durationMs) {}
