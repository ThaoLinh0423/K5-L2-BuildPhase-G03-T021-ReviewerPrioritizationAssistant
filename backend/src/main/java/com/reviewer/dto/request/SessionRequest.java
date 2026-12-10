package com.reviewer.dto.request;
import jakarta.validation.constraints.*;
import com.reviewer.enums.ReviewMode;
public record SessionRequest(@NotBlank @Size(max=100) String reviewerCode,@NotNull ReviewMode mode,@NotNull @Min(5) @Max(50) Integer budgetPercent,boolean blind,String purpose) {}
