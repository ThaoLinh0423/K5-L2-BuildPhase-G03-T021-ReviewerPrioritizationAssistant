package com.reviewer.entity;
import jakarta.persistence.*;
import lombok.*;
import java.time.Instant;
@Entity @Getter @NoArgsConstructor(access=AccessLevel.PROTECTED)
@Table(name="review_logs",indexes=@Index(name="idx_log_session",columnList="session_id"))
public class ReviewLog {
 @Id @GeneratedValue(strategy=GenerationType.IDENTITY) private Long id;
 @ManyToOne(fetch=FetchType.LAZY,optional=false) @JoinColumn(name="session_id") private ReviewSession session;
 private String imageId;
 @Column(nullable=false) private String action;
 @Column(columnDefinition="TEXT") private String eventData;
 private long durationMs;
 private Instant createdAt;
 public ReviewLog(ReviewSession s,String image,String action,String data,long duration){session=s;imageId=image;this.action=action;eventData=data;durationMs=duration;createdAt=Instant.now();}
}
