package com.reviewer.agent;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface AgentFeedbackRepository extends JpaRepository<AgentFeedback, Long> {
 @Modifying(flushAutomatically = true, clearAutomatically = true)
 @Query("delete from AgentFeedback r where r.sessionId in (select s.id from ReviewSession s where s.taskId=:taskId)")
 void deleteByTaskId(@Param("taskId") Long taskId);
}
