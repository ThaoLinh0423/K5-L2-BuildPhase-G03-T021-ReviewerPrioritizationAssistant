package com.reviewer.agent;

import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "agent_audit", indexes = @Index(columnList = "session_id"))
public class AgentAudit {
 @Id @GeneratedValue(strategy = GenerationType.IDENTITY) public Long id;
 @Column(name = "request_id", nullable = false, length = 64) public String requestId;
 @Column(name = "session_id", nullable = false) public Long sessionId;
 @Column(name = "user_id", nullable = false) public Long userId;
 @Column(nullable = false, length = 20) public String mode;
 @Column(nullable = false, length = 40) public String status;
 @Column(nullable = false) public long latencyMs;
 @Column(columnDefinition = "LONGTEXT") public String message;
 @Column(columnDefinition = "LONGTEXT") public String response;
 @Column(columnDefinition = "LONGTEXT") public String traces;
 @Column(nullable = false) public Instant createdAt = Instant.now();
}
