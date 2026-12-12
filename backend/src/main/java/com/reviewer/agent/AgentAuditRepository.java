package com.reviewer.agent;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface AgentAuditRepository extends JpaRepository<AgentAudit, Long> {
 List<AgentAudit> findByRequestIdInAndSessionIdAndUserIdOrderByIdAsc(List<String> requestIds, Long sessionId, Long userId);
}
