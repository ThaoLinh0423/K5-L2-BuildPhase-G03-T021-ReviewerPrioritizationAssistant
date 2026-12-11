package com.reviewer.entity;
import jakarta.persistence.*;
@Entity @Table(name="review_task_images",uniqueConstraints={@UniqueConstraint(columnNames={"queue_version","image_id"}),@UniqueConstraint(columnNames={"task_id","image_id"})},indexes=@Index(columnList="task_id")) public class ReviewTaskImage {
 @Id @GeneratedValue(strategy=GenerationType.IDENTITY) public Long id;
 @Column(name="task_id",nullable=false) public Long taskId;
 @ManyToOne(fetch=FetchType.LAZY) @JoinColumn(name="task_id",insertable=false,updatable=false) private ReviewTask task;
 @Column(name="queue_version",nullable=false,length=100) public String queueVersion;
 @Column(name="image_id",nullable=false,length=150) public String imageId;
 public int assignedOrder;
}
