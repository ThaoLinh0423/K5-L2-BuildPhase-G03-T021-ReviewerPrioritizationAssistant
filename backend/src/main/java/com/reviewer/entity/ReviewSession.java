package com.reviewer.entity;
import jakarta.persistence.*;
import lombok.*;
import com.reviewer.enums.*;
import java.time.Instant;
@Entity @Getter @NoArgsConstructor(access=AccessLevel.PROTECTED)
@Table(name="review_sessions", indexes=@Index(name="idx_session_reviewer",columnList="reviewer_code"))
public class ReviewSession {
 @Id @GeneratedValue(strategy=GenerationType.IDENTITY) private Long id;
 @Column(nullable=false,length=100) private String reviewerCode;
 @Enumerated(EnumType.STRING) @Column(nullable=false) private ReviewMode mode;
 @Column(nullable=false) private int budgetPercent;
 @Enumerated(EnumType.STRING) @Column(nullable=false) private SessionStatus status;
 @Column(nullable=false) private Instant createdAt;
 private Instant completedAt;
 @Column(nullable=false) private boolean blind;
 @Column(nullable=false) private String datasetVersion;
 @Column(nullable=false) private String purpose;
 public ReviewSession(String code,ReviewMode mode,int budget,boolean blind,String version,String purpose){this.reviewerCode=code;this.mode=mode;this.budgetPercent=budget;this.blind=blind;this.datasetVersion=version;this.purpose=purpose;status=SessionStatus.ACTIVE;createdAt=Instant.now();}
 public void complete(){if(status==SessionStatus.ACTIVE){status=SessionStatus.COMPLETED;completedAt=Instant.now();}}
 public void configure(ReviewMode mode,int budget,boolean blind){this.mode=mode;this.budgetPercent=budget;this.blind=blind;}
}
