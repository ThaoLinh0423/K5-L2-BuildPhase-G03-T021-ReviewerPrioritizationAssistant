package com.reviewer.entity;
import jakarta.persistence.*; import java.time.Instant;
@Entity @Table(name="review_logs",indexes=@Index(columnList="session_id")) public class ReviewLog {
 @Id @GeneratedValue(strategy=GenerationType.IDENTITY) public Long id;
 @Column(name="session_id",nullable=false) public Long sessionId;
 @ManyToOne(fetch=FetchType.LAZY) @JoinColumn(name="session_id",insertable=false,updatable=false) private ReviewSession session;
 public String imageId; public String action; public long durationMs; public Instant createdAt;
 @Column(columnDefinition="LONGTEXT") public String eventData;
}
