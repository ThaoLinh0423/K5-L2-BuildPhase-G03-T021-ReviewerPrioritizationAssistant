package com.reviewer.agent;

import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

public interface AgentPlanRepository extends JpaRepository<AgentPlan, Long> {
 Optional<AgentPlan> findByIdAndUserId(Long id, Long userId);
 List<AgentPlan> findBySessionIdAndUserIdAndStatus(Long sessionId, Long userId, String status);
 List<AgentPlan> findTop10BySessionIdAndUserIdOrderByIdDesc(Long sessionId, Long userId);
}
