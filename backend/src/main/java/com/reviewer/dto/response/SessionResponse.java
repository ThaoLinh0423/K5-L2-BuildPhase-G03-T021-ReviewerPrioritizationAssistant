package com.reviewer.dto.response;
import com.reviewer.enums.*;
import java.time.Instant;
public record SessionResponse(Long id,String reviewerCode,ReviewMode mode,int budgetPercent,SessionStatus status,Instant createdAt,Instant completedAt,boolean blind,String datasetVersion,String purpose) {}
