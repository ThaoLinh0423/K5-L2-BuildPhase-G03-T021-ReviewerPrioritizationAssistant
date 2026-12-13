package com.reviewer.dto;
import jakarta.validation.constraints.*;
import com.reviewer.enums.*;
import com.fasterxml.jackson.databind.JsonNode;

public record ResultRequest(
  @NotBlank String imageId,
  @NotNull ReviewStatus reviewStatus,
  @Min(0) long durationMs,
  @NotNull JsonNode correctedLabels,
  @NotNull JsonNode confirmedErrors,
  JsonNode suggestionDecisions
) {
  public ResultRequest(
    String imageId,
    ReviewStatus reviewStatus,
    long durationMs,
    JsonNode correctedLabels,
    JsonNode confirmedErrors
  ) {
    this(imageId, reviewStatus, durationMs, correctedLabels, confirmedErrors, null);
  }
}
