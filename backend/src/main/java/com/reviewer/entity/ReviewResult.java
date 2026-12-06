package com.reviewer.entity;
import jakarta.persistence.*;
import lombok.*;
import com.reviewer.enums.*;
import java.time.Instant;
@Entity @Getter @NoArgsConstructor(access=AccessLevel.PROTECTED)
@Table(name="review_results",uniqueConstraints=@UniqueConstraint(columnNames={"session_id","image_id"}))
public class ReviewResult {
 @Id @GeneratedValue(strategy=GenerationType.IDENTITY) private Long id;
 @ManyToOne(fetch=FetchType.LAZY,optional=false) @JoinColumn(name="session_id") private ReviewSession session;
 @Column(nullable=false) private String imageId;
 @Enumerated(EnumType.STRING) private ReviewMode reviewMode;
 private int imageRank;
 @Enumerated(EnumType.STRING) private ReviewStatus reviewStatus;
 @Column(columnDefinition="TEXT") private String confirmedErrors;
 @Column(columnDefinition="TEXT") private String originalLabels;
 @Column(columnDefinition="TEXT") private String correctedLabels;
 private long durationMs;
 private Instant reviewedAt;
 public ReviewResult(ReviewSession s,String image,int rank,ReviewStatus status,String errors,String original,String corrected,long duration){session=s;imageId=image;reviewMode=s.getMode();imageRank=rank;reviewStatus=status;confirmedErrors=errors;originalLabels=original;correctedLabels=corrected;durationMs=duration;reviewedAt=Instant.now();}
}
