package com.reviewer.agent;

import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "agent_feedback")
public class AgentFeedback {
 @Id @GeneratedValue(strategy = GenerationType.IDENTITY) public Long id;
 @Column(name = "session_id", nullable = false) public Long sessionId;
 @Column(name = "user_id", nullable = false) public Long userId;
 @Column(name = "request_id", nullable = false, length = 64) public String requestId;
 @Column(nullable = false) public boolean helpful;
 @Column(length = 1000) public String comment;
 @Column(nullable = false) public Instant createdAt = Instant.now();
}
