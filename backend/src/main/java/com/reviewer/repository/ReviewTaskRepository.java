package com.reviewer.repository;
import com.reviewer.entity.ReviewTask; import org.springframework.data.jpa.repository.*; import org.springframework.data.repository.query.Param; import java.util.*;
public interface ReviewTaskRepository extends JpaRepository<ReviewTask,Long> {
 List<ReviewTask> findByAssignedToOrderByIdDesc(Long id);
 @Lock(jakarta.persistence.LockModeType.PESSIMISTIC_WRITE) @Query("select t from ReviewTask t where t.id=:id") Optional<ReviewTask> lock(@Param("id") Long id);
 @Modifying(flushAutomatically=true,clearAutomatically=true) @Query("delete from ReviewTask t where t.id=:id") void deleteTaskById(@Param("id") Long id);
}
