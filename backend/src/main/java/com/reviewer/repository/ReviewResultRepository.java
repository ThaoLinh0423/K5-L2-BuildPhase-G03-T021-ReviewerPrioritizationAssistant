package com.reviewer.repository;
import com.reviewer.entity.ReviewResult;
import org.springframework.data.jpa.repository.JpaRepository;
public interface ReviewResultRepository extends JpaRepository<ReviewResult,Long> { java.util.List<ReviewResult> findBySessionIdOrderByIdAsc(Long id); java.util.Optional<ReviewResult> findBySessionIdAndImageId(Long id,String imageId); }
