package com.reviewer.agent;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.reviewer.entity.ReviewSession;
import com.reviewer.entity.ReviewTask;
import com.reviewer.entity.ReviewTaskImage;
import com.reviewer.entity.User;
import com.reviewer.enums.ReviewMode;
import com.reviewer.enums.SessionStatus;
import com.reviewer.repository.ReviewSessionRepository;
import com.reviewer.repository.ReviewTaskImageRepository;
import com.reviewer.repository.ReviewTaskRepository;
import com.reviewer.repository.UserRepository;
import com.reviewer.service.QueueService;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Profile;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

@Component
@Profile("local-demo")
@ConditionalOnProperty(name = "app.local-demo.seed", havingValue = "true", matchIfMissing = true)
public class LocalDemoSeeder implements ApplicationRunner {
 private final UserRepository users;
 private final PasswordEncoder passwords;
 private final QueueService queue;
 private final ReviewTaskRepository tasks;
 private final ReviewTaskImageRepository taskImages;
 private final ReviewSessionRepository sessions;
 private final ObjectMapper mapper;
 private final String adminPassword;
 private final String reviewerPassword;

 public LocalDemoSeeder(
  UserRepository users,
  PasswordEncoder passwords,
  QueueService queue,
  ReviewTaskRepository tasks,
  ReviewTaskImageRepository taskImages,
  ReviewSessionRepository sessions,
  ObjectMapper mapper,
  @Value("${app.local-demo.admin-password:DemoAdmin123!}") String adminPassword,
  @Value("${app.local-demo.reviewer-password:DemoReviewer123!}") String reviewerPassword
 ) {
  this.users = users;
  this.passwords = passwords;
  this.queue = queue;
  this.tasks = tasks;
  this.taskImages = taskImages;
  this.sessions = sessions;
  this.mapper = mapper;
  this.adminPassword = adminPassword;
  this.reviewerPassword = reviewerPassword;
 }

 @Override
 @Transactional
 public void run(ApplicationArguments args) {
  User admin = ensureUser("demo_admin", adminPassword, "ADMIN");
  User reviewer = ensureUser("demo_reviewer", reviewerPassword, "USER");
  List<ReviewTask> existing = tasks.findByAssignedToOrderByIdDesc(reviewer.id).stream()
   .filter(task -> queue.version().equals(task.queueVersion))
   .toList();
  if (!existing.isEmpty()) return;
  List<JsonNode> ordered = queue.ordered(ReviewMode.SEQUENTIAL, true);
  if (ordered.isEmpty()) return;
  int standardEnd = Math.min(50, ordered.size());
  seedTaskAndSession("Local Demo Task (BDD100K 1-" + standardEnd + ")", reviewer, admin, ordered, 1, standardEnd, ReviewMode.STANDARD);
  if (ordered.size() > standardEnd) {
   int blindStart = standardEnd + 1;
   int blindEnd = Math.min(standardEnd + 10, ordered.size());
   seedTaskAndSession("Local Demo Blind Task (BDD100K " + blindStart + "-" + blindEnd + ")", reviewer, admin, ordered, blindStart, blindEnd, ReviewMode.SEQUENTIAL);
  }
 }

 private User ensureUser(String username, String rawPassword, String role) {
  return users.findByUsername(username).orElseGet(() -> {
   User user = new User();
   user.username = username;
   user.passwordHash = passwords.encode(rawPassword);
   user.role = role;
   return users.saveAndFlush(user);
  });
 }

 private void seedTaskAndSession(
  String name,
  User reviewer,
  User admin,
  List<JsonNode> ordered,
  int startIndex,
  int endIndex,
  ReviewMode mode
 ) {
  List<String> ids = new ArrayList<>();
  for (int i = startIndex; i <= endIndex; i++) {
   ids.add(ordered.get(i - 1).path("image_id").asText());
  }
  if (taskImages.existsByQueueVersionAndImageIdIn(queue.version(), ids)) return;
  ObjectNode trace = mapper.createObjectNode();
  trace.put("dataset", queue.datasetName());
  trace.put("split", queue.split());
  trace.put("dataset_version", queue.datasetVersion());
  trace.put("source_queue_version", queue.sourceVersion());
  trace.put("schema_version", queue.schema());
  trace.put("queue_sha256", queue.version());
  trace.put("seed_mode", "local_demo_only");
  ReviewTask task = new ReviewTask();
  task.name = name;
  task.assignedTo = reviewer.id;
  task.createdBy = admin.id;
  task.queueVersion = queue.version();
  task.datasetVersion = queue.datasetVersion();
  task.traceability = trace.toString();
  task.startIndex = startIndex;
  task.endIndex = endIndex;
  task.createdAt = Instant.now();
  task = tasks.saveAndFlush(task);
  List<ReviewTaskImage> rows = new ArrayList<>();
  for (int i = 0; i < ids.size(); i++) {
   ReviewTaskImage row = new ReviewTaskImage();
   row.taskId = task.id;
   row.queueVersion = task.queueVersion;
   row.imageId = ids.get(i);
   row.assignedOrder = startIndex + i;
   rows.add(row);
  }
  taskImages.saveAllAndFlush(rows);
  ReviewSession session = new ReviewSession();
  session.taskId = task.id;
  session.activeTaskId = task.id;
  session.traceability = task.traceability;
  session.userId = reviewer.id;
  session.reviewerCode = reviewer.username;
  session.mode = mode;
  session.blind = mode == ReviewMode.SEQUENTIAL;
  session.budgetPercent = 20;
  session.status = SessionStatus.ACTIVE;
  session.datasetVersion = task.datasetVersion;
  session.queueVersion = task.queueVersion;
  session.createdAt = Instant.now();
  sessions.saveAndFlush(session);
 }
}
