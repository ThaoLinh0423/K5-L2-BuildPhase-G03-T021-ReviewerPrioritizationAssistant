package com.reviewer.entity;
import jakarta.persistence.*; import java.time.Instant; import com.reviewer.enums.*;
@Entity @Table(name="review_sessions") public class ReviewSession {
 @Id @GeneratedValue(strategy=GenerationType.IDENTITY) public Long id;
 @Column(name="user_id") public Long userId;
 @Column(name="task_id") public Long taskId;
 @ManyToOne(fetch=FetchType.LAZY) @JoinColumn(name="task_id",insertable=false,updatable=false) private ReviewTask task;
 @Column(name="active_task_id",unique=true) public Long activeTaskId;
 @Column(columnDefinition="LONGTEXT") public String traceability; // null for legacy sessions
 @Column(columnDefinition="LONGTEXT") public String agentPlan;
 @Column(name="active_plan_id") public Long activePlanId;
 @Column(nullable=false,length=100) public String reviewerCode;
 @Column(nullable=false,length=100) public String datasetVersion;
 @Column(length=100) public String queueVersion;
 @Enumerated(EnumType.STRING) @Column(nullable=false) public ReviewMode mode;
 @Enumerated(EnumType.STRING) @Column(nullable=false) public SessionStatus status;
 @Column(nullable=false) public int budgetPercent;
 @Column(nullable=false) public boolean blind;
 @Column(nullable=false) public Instant createdAt;
 public Instant completedAt;
}
