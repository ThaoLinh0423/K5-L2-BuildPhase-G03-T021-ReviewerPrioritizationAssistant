package com.reviewer.entity;
import jakarta.persistence.*; import java.time.Instant;
@Entity @Table(name="review_tasks") public class ReviewTask {
 @Id @GeneratedValue(strategy=GenerationType.IDENTITY) public Long id;
 @Column(nullable=false) public String name;
 @Column(name="assigned_to",nullable=false) public Long assignedTo;
 @ManyToOne(fetch=FetchType.LAZY) @JoinColumn(name="assigned_to",insertable=false,updatable=false) private User assignee;
 @Column(name="created_by",nullable=false) public Long createdBy;
 @ManyToOne(fetch=FetchType.LAZY) @JoinColumn(name="created_by",insertable=false,updatable=false) private User creator;
 @Column(nullable=false,length=100) public String queueVersion;
 @Column(nullable=false,length=100) public String datasetVersion;
 @Column(nullable=false,columnDefinition="LONGTEXT") public String traceability;
 public int startIndex; public int endIndex; public Instant createdAt;
}
