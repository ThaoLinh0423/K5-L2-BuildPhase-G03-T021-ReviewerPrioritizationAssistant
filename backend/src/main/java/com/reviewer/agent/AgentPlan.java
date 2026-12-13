package com.reviewer.agent;

import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "agent_plans", indexes = @Index(columnList = "session_id"))
public class AgentPlan {
 @Id @GeneratedValue(strategy = GenerationType.IDENTITY) public Long id;
 @Column(name = "session_id", nullable = false) public Long sessionId;
 @Column(name = "user_id", nullable = false) public Long userId;
 @Column(nullable = false, length = 100) public String queueVersion;
 @Column(nullable = false, length = 20) public String status = "PENDING";
 @Column(nullable = false) public int percent;
 @Column(columnDefinition = "LONGTEXT") public String imageIds;
 @Column(columnDefinition = "LONGTEXT") public String evidence;
 @Column(nullable = false) public Instant createdAt = Instant.now();
 public Instant appliedAt;
}
