package com.reviewer.mapper;
import com.reviewer.entity.ReviewSession;
import com.reviewer.dto.response.SessionResponse;
import org.springframework.stereotype.Component;
@Component public class SessionMapper { public SessionResponse map(ReviewSession s){return new SessionResponse(s.getId(),s.getReviewerCode(),s.getMode(),s.getBudgetPercent(),s.getStatus(),s.getCreatedAt(),s.getCompletedAt(),s.isBlind(),s.getDatasetVersion(),s.getPurpose());} }
