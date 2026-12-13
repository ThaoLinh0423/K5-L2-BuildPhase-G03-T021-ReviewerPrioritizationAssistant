package com.reviewer.agent;

import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "agent_proposals", indexes = @Index(columnList = "session_id"))
public class AgentProposal {
 @Id @GeneratedValue(strategy = GenerationType.IDENTITY) public Long id;
 @Column(name = "session_id", nullable = false) public Long sessionId;
 @Column(name = "user_id", nullable = false) public Long userId;
 @Column(name = "image_id", nullable = false, length = 150) public String imageId;
 @Column(name = "box_id", length = 80) public String boxId;
 @Column(nullable = false, length = 40) public String action;
 @Column(nullable = false, length = 20) public String status = "PENDING";
 @Column(nullable = false, length = 100) public String queueVersion;
 @Column(nullable = false, length = 64) public String baseHash;
 @Column(name = "snapshot_hash", length = 64) public String snapshotHash;
 @Column(columnDefinition = "LONGTEXT") public String proposedLabels;
 @Column(columnDefinition = "LONGTEXT") public String confirmedErrors;
 @Column(columnDefinition = "LONGTEXT") public String evidence;
 @Column(nullable = false) public Instant createdAt = Instant.now();
 public Instant decidedAt;
}
