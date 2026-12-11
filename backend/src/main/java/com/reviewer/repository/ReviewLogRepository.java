package com.reviewer.repository;
import com.reviewer.entity.ReviewLog; import org.springframework.data.jpa.repository.JpaRepository; import java.util.*;
public interface ReviewLogRepository extends JpaRepository<ReviewLog,Long> { List<ReviewLog> findBySessionIdOrderById(Long id); }
