package com.reviewer.dto;
import jakarta.validation.constraints.*;
public record AuthRequest(@NotBlank @Pattern(regexp="[a-zA-Z0-9_.-]{3,50}") String username,
 @NotBlank @Size(min=8,max=64) String password) {}
