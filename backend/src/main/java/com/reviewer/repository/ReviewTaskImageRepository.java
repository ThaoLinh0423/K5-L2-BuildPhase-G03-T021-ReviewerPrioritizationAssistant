package com.reviewer.repository;
import com.reviewer.entity.ReviewTaskImage; import org.springframework.data.jpa.repository.JpaRepository; import java.util.*;
public interface ReviewTaskImageRepository extends JpaRepository<ReviewTaskImage,Long> {
 @org.springframework.data.jpa.repository.Query("select i.imageId from ReviewTaskImage i where i.taskId=:id") List<String> imageIds(@org.springframework.data.repository.query.Param("id") Long id);
 boolean existsByTaskIdAndImageId(Long taskId,String imageId);
 boolean existsByQueueVersionAndImageIdIn(String version,Collection<String> ids);
 @org.springframework.data.jpa.repository.Modifying(flushAutomatically=true,clearAutomatically=true) @org.springframework.data.jpa.repository.Query("delete from ReviewTaskImage i where i.taskId=:taskId") void deleteByTaskId(@org.springframework.data.repository.query.Param("taskId") Long taskId);
}
