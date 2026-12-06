package com.reviewer.repository;
import com.reviewer.entity.ReviewSession;
import org.springframework.data.jpa.repository.JpaRepository;
public interface ReviewSessionRepository extends JpaRepository<ReviewSession,Long> {  }
