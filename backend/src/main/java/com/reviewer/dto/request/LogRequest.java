package com.reviewer.dto.request;
import jakarta.validation.constraints.*;
public record LogRequest(String imageId,@NotBlank String action,@Min(0) long durationMs) {}
