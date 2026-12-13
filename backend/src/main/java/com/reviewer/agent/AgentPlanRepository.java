package com.reviewer.agent;

import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface AgentPlanRepository extends JpaRepository<AgentPlan, Long> {
 Optional<AgentPlan> findByIdAndUserId(Long id, Long userId);
 List<AgentPlan> findBySessionIdAndUserIdAndStatus(Long sessionId, Long userId, String status);
 List<AgentPlan> findTop10BySessionIdAndUserIdOrderByIdDesc(Long sessionId, Long userId);
 @Modifying(flushAutomatically = true, clearAutomatically = true)
 @Query("delete from AgentPlan r where r.sessionId in (select s.id from ReviewSession s where s.taskId=:taskId)")
 void deleteByTaskId(@Param("taskId") Long taskId);
}
