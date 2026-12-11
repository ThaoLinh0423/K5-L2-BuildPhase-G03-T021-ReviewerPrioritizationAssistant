package com.reviewer.dto;
import com.reviewer.entity.ReviewSession; import com.reviewer.enums.*; import java.time.Instant;
public record SessionResponse(Long id,Long taskId,String username,String datasetVersion,String queueVersion,ReviewMode mode,int budgetPercent,boolean blind,SessionStatus status,Instant createdAt,Instant completedAt,String traceability){public static SessionResponse from(ReviewSession s){return new SessionResponse(s.id,s.taskId,s.reviewerCode,s.datasetVersion,s.queueVersion,s.mode,s.budgetPercent,s.blind,s.status,s.createdAt,s.completedAt,s.traceability);}}
