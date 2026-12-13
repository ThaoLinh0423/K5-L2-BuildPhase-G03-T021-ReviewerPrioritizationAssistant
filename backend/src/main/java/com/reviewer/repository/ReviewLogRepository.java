package com.reviewer.repository;
import com.reviewer.entity.ReviewLog; import org.springframework.data.jpa.repository.JpaRepository; import java.util.*;
public interface ReviewLogRepository extends JpaRepository<ReviewLog,Long> { List<ReviewLog> findBySessionIdOrderById(Long id);
 @org.springframework.data.jpa.repository.Modifying(flushAutomatically=true,clearAutomatically=true) @org.springframework.data.jpa.repository.Query("delete from ReviewLog r where r.sessionId in (select s.id from ReviewSession s where s.taskId=:taskId)") void deleteByTaskId(@org.springframework.data.repository.query.Param("taskId") Long taskId);
}
