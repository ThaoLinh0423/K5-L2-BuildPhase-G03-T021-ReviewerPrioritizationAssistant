package com.reviewer.entity;
import jakarta.persistence.*; import java.time.Instant; import com.reviewer.enums.*;
@Entity @Table(name="review_results",uniqueConstraints={@UniqueConstraint(columnNames={"session_id","image_id"}),@UniqueConstraint(columnNames={"final_task_id","image_id"})}) public class ReviewResult {
 @Id @GeneratedValue(strategy=GenerationType.IDENTITY) public Long id;
 @Column(name="session_id",nullable=false) public Long sessionId;
 @Column(name="final_task_id") public Long finalTaskId; // non-null only for confirmed/edited results
 @ManyToOne(fetch=FetchType.LAZY) @JoinColumn(name="session_id",insertable=false,updatable=false) private ReviewSession session;
 @Column(name="image_id",nullable=false,length=150) public String imageId;
 @Enumerated(EnumType.STRING) public ReviewMode reviewMode;
 @Enumerated(EnumType.STRING) public ReviewStatus reviewStatus;
 public int imageRank; public long durationMs; public Instant reviewedAt;
 @Column(columnDefinition="LONGTEXT") public String originalLabels;
 @Column(columnDefinition="LONGTEXT") public String correctedLabels;
 @Column(columnDefinition="LONGTEXT") public String confirmedErrors;
 @Column(columnDefinition="LONGTEXT") public String suggestionDecisions;
}
