package com.reviewer.agent;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface AgentAuditRepository extends JpaRepository<AgentAudit, Long> {
 boolean existsByRequestIdAndSessionIdAndUserId(String requestId, Long sessionId, Long userId);
 List<AgentAudit> findByRequestIdInAndSessionIdAndUserIdOrderByIdAsc(List<String> requestIds, Long sessionId, Long userId);
 @Modifying(flushAutomatically = true, clearAutomatically = true)
 @Query("delete from AgentAudit r where r.sessionId in (select s.id from ReviewSession s where s.taskId=:taskId)")
 void deleteByTaskId(@Param("taskId") Long taskId);
}
