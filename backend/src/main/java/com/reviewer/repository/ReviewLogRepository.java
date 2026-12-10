package com.reviewer.repository;
import com.reviewer.entity.ReviewLog;
import org.springframework.data.jpa.repository.JpaRepository;
public interface ReviewLogRepository extends JpaRepository<ReviewLog,Long> { java.util.List<ReviewLog> findBySessionIdOrderByIdAsc(Long id); }
