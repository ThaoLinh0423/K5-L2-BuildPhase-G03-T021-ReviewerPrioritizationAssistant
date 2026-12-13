package com.reviewer.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.reviewer.agent.AgentAudit;
import com.reviewer.agent.AgentAuditRepository;
import com.reviewer.agent.AgentFeedback;
import com.reviewer.agent.AgentFeedbackRepository;
import com.reviewer.agent.AgentPlan;
import com.reviewer.agent.AgentPlanRepository;
import com.reviewer.agent.AgentProposal;
import com.reviewer.agent.AgentProposalRepository;
import com.reviewer.dto.AuthRequest;
import com.reviewer.entity.ReviewLog;
import com.reviewer.entity.ReviewResult;
import com.reviewer.entity.ReviewSession;
import com.reviewer.entity.ReviewTask;
import com.reviewer.entity.ReviewTaskImage;
import com.reviewer.entity.User;
import com.reviewer.enums.ReviewMode;
import com.reviewer.enums.ReviewStatus;
import com.reviewer.enums.SessionStatus;
import com.reviewer.repository.ReviewLogRepository;
import com.reviewer.repository.ReviewResultRepository;
import com.reviewer.repository.ReviewSessionRepository;
import com.reviewer.repository.ReviewTaskImageRepository;
import com.reviewer.repository.ReviewTaskRepository;
import com.reviewer.repository.UserRepository;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class TaskDeletionTest {
 @Autowired private MockMvc mvc;
 @Autowired private ObjectMapper mapper;
 @Autowired private UserRepository users;
 @Autowired private PasswordEncoder encoder;
 @Autowired private AuthService auth;
 @Autowired private QueueService queue;
 @Autowired private ReviewTaskRepository tasks;
 @Autowired private ReviewTaskImageRepository images;
 @Autowired private ReviewSessionRepository sessions;
 @Autowired private ReviewResultRepository results;
 @Autowired private ReviewLogRepository logs;
 @Autowired private AgentAuditRepository audits;
 @Autowired private AgentFeedbackRepository feedback;
 @Autowired private AgentPlanRepository plans;
 @Autowired private AgentProposalRepository proposals;

 private User admin;
 private User owner;
 private String adminToken;

 private record SessionRows(Long session, Long result, Long log, Long audit, Long feedback, Long plan, Long proposal) {}
 private record TaskRows(ReviewTask task, List<Long> images, List<SessionRows> sessions) {}

 @BeforeEach
 void setUp() {
  admin = createUser("ADMIN");
  owner = createUser("USER");
  adminToken = tokenFor(admin);
 }

 private User createUser(String role) {
  User user = new User();
  user.username = "delete_" + UUID.randomUUID();
  user.passwordHash = encoder.encode("Password123!");
  user.role = role;
  return users.saveAndFlush(user);
 }

 private String tokenFor(User user) {
  return String.valueOf(auth.login(new AuthRequest(user.username, "Password123!")).get("access_token"));
 }

 private TaskRows createTask(boolean current, boolean withSessions) {
  ReviewTask task = new ReviewTask();
  task.name = "delete-task-" + UUID.randomUUID();
  task.assignedTo = owner.id;
  task.createdBy = admin.id;
  task.queueVersion = current ? queue.version() : "old-" + UUID.randomUUID();
  task.datasetVersion = queue.datasetVersion();
  task.traceability = "{}";
  task.startIndex = 1;
  task.endIndex = 2;
  task.createdAt = Instant.now();
  task = tasks.saveAndFlush(task);
  List<Long> imageIds = new ArrayList<>();
  List<SessionRows> sessionRows = new ArrayList<>();
  for (int i = 1; i <= 2; i++) {
   ReviewTaskImage image = new ReviewTaskImage();
   image.taskId = task.id;
   image.queueVersion = task.queueVersion;
   image.imageId = "delete-image-" + task.id + "-" + i;
   image.assignedOrder = i;
   imageIds.add(images.saveAndFlush(image).id);
   if (withSessions) sessionRows.add(createSession(task, image.imageId, i == 1));
  }
  return new TaskRows(task, imageIds, sessionRows);
 }

 private SessionRows createSession(ReviewTask task, String imageId, boolean active) {
  ReviewSession session = new ReviewSession();
  session.taskId = task.id;
  session.activeTaskId = active ? task.id : null;
  session.userId = owner.id;
  session.reviewerCode = owner.username;
  session.datasetVersion = task.datasetVersion;
  session.queueVersion = task.queueVersion;
  session.mode = ReviewMode.STANDARD;
  session.budgetPercent = 20;
  session.status = active ? SessionStatus.ACTIVE : SessionStatus.COMPLETED;
  session.createdAt = Instant.now();
  session.completedAt = active ? null : Instant.now();
  session = sessions.saveAndFlush(session);

  ReviewResult result = new ReviewResult();
  result.sessionId = session.id;
  result.finalTaskId = active ? null : task.id;
  result.imageId = imageId;
  result.reviewMode = session.mode;
  result.reviewStatus = active ? ReviewStatus.SKIPPED : ReviewStatus.CONFIRMED;
  result.reviewedAt = Instant.now();
  result.originalLabels = "[]";
  result.correctedLabels = "[]";
  result.confirmedErrors = "[]";
  result = results.saveAndFlush(result);

  ReviewLog log = new ReviewLog();
  log.sessionId = session.id;
  log.imageId = imageId;
  log.action = "REVIEW";
  log.createdAt = Instant.now();
  log = logs.saveAndFlush(log);

  AgentAudit audit = new AgentAudit();
  audit.sessionId = session.id;
  audit.userId = owner.id;
  audit.requestId = UUID.randomUUID().toString();
  audit.mode = "fallback";
  audit.status = "ok";
  audit = audits.saveAndFlush(audit);

  AgentFeedback item = new AgentFeedback();
  item.sessionId = session.id;
  item.userId = owner.id;
  item.requestId = audit.requestId;
  item.helpful = true;
  item = feedback.saveAndFlush(item);

  AgentPlan plan = new AgentPlan();
  plan.sessionId = session.id;
  plan.userId = owner.id;
  plan.queueVersion = task.queueVersion;
  plan.percent = 20;
  plan.imageIds = "[]";
  plan = plans.saveAndFlush(plan);
  session.activePlanId = plan.id;
  sessions.saveAndFlush(session);

  AgentProposal proposal = new AgentProposal();
  proposal.sessionId = session.id;
  proposal.userId = owner.id;
  proposal.imageId = imageId;
  proposal.queueVersion = task.queueVersion;
  proposal.action = "EDIT";
  proposal.baseHash = "test-base-hash";
  proposal = proposals.saveAndFlush(proposal);
  return new SessionRows(session.id, result.id, log.id, audit.id, item.id, plan.id, proposal.id);
 }

 private void assertStored(TaskRows rows, boolean present) {
  assertEquals(present, tasks.existsById(rows.task.id), "task");
  for (Long id : rows.images) assertEquals(present, images.existsById(id), "task image");
  for (SessionRows row : rows.sessions) {
   assertEquals(present, sessions.existsById(row.session), "session");
   assertEquals(present, results.existsById(row.result), "result");
   assertEquals(present, logs.existsById(row.log), "log");
   assertEquals(present, audits.existsById(row.audit), "audit");
   assertEquals(present, feedback.existsById(row.feedback), "feedback");
   assertEquals(present, plans.existsById(row.plan), "plan");
   assertEquals(present, proposals.existsById(row.proposal), "proposal");
  }
 }

 @Test
 void deletesOldTaskAndAllSessionChildrenWithoutTouchingAnotherTask() throws Exception {
  TaskRows removed = createTask(false, true);
  TaskRows survivor = createTask(false, true);

  mvc.perform(delete("/api/v1/admin/tasks/{id}", removed.task.id)
    .header("Authorization", "Bearer " + adminToken))
   .andExpect(status().isNoContent())
   .andExpect(content().string(""));

  assertStored(removed, false);
  assertStored(survivor, true);
 }

 @Test
 void deletesOldTaskWithNoSessions() throws Exception {
  TaskRows task = createTask(false, false);

  mvc.perform(delete("/api/v1/admin/tasks/{id}", task.task.id)
    .header("Authorization", "Bearer " + adminToken))
   .andExpect(status().isNoContent());

  assertStored(task, false);
 }

 @Test
 void deletesCurrentQueueTaskWithoutSessionsAndAllowsReassigningItsRange() throws Exception {
  TaskRows task = createTask(true, false);
  var ordered = queue.ordered(ReviewMode.SEQUENTIAL, true);
  List<String> imageIds = new ArrayList<>();
  for (int i = 0; i < task.images.size(); i++) {
   var image = images.findById(task.images.get(i)).orElseThrow();
   image.imageId = ordered.get(i).path("image_id").asText();
   imageIds.add(image.imageId);
   images.saveAndFlush(image);
  }
  String request = mapper.writeValueAsString(new TaskService.Create("Reassigned task", owner.id, 1, 2, null, null, null));

  mvc.perform(post("/api/v1/admin/tasks")
    .header("Authorization", "Bearer " + adminToken)
    .contentType(MediaType.APPLICATION_JSON).content(request))
   .andExpect(status().isConflict());

  mvc.perform(delete("/api/v1/admin/tasks/{id}", task.task.id)
    .header("Authorization", "Bearer " + adminToken))
   .andExpect(status().isNoContent());
  assertStored(task, false);

  var response = mvc.perform(post("/api/v1/admin/tasks")
    .header("Authorization", "Bearer " + adminToken)
    .contentType(MediaType.APPLICATION_JSON).content(request))
   .andExpect(status().isCreated())
   .andExpect(jsonPath("$.current_queue").value(true))
   .andExpect(jsonPath("$.start_index").value(1))
   .andExpect(jsonPath("$.end_index").value(2))
   .andReturn();
  Long reassignedId = mapper.readTree(response.getResponse().getContentAsString()).path("id").asLong();
  assertEquals(new java.util.HashSet<>(imageIds), new java.util.HashSet<>(images.imageIds(reassignedId)));
  mvc.perform(delete("/api/v1/admin/tasks/{id}", reassignedId)
    .header("Authorization", "Bearer " + adminToken))
   .andExpect(status().isNoContent());
 }

 @ParameterizedTest
 @ValueSource(booleans = {true, false})
 void requiresMatchingNameForCurrentQueueSessionsAndPreservesAnotherTask(boolean activeSession) throws Exception {
  TaskRows task = createTask(true, true);
  TaskRows survivor = createTask(true, true);
  if (!activeSession) {
   var session = sessions.findById(task.sessions.get(0).session).orElseThrow();
   session.status = SessionStatus.COMPLETED;
   session.activeTaskId = null;
   session.completedAt = Instant.now();
   sessions.saveAndFlush(session);
  }

  mvc.perform(delete("/api/v1/admin/tasks/{id}", task.task.id)
    .header("Authorization", "Bearer " + adminToken))
   .andExpect(status().isConflict())
   .andExpect(jsonPath("$.message").value("Nhiệm vụ đã có phiên kiểm duyệt. Vui lòng tải lại trang và nhập đúng tên nhiệm vụ để xóa."));
  assertStored(task, true);
  assertStored(survivor, true);

  for (String name : List.of("wrong name", "", "   ", task.task.name.toUpperCase())) {
   mvc.perform(delete("/api/v1/admin/tasks/{id}", task.task.id)
     .param("confirm_name", name)
     .header("Authorization", "Bearer " + adminToken))
    .andExpect(status().isConflict())
    .andExpect(jsonPath("$.message").value("Nhiệm vụ đã có phiên kiểm duyệt. Vui lòng tải lại trang và nhập đúng tên nhiệm vụ để xóa."));
   assertStored(task, true);
   assertStored(survivor, true);
  }

  mvc.perform(delete("/api/v1/admin/tasks/{id}", task.task.id)
    .param("confirm_name", "  " + task.task.name + "  ")
    .header("Authorization", "Bearer " + adminToken))
   .andExpect(status().isNoContent())
   .andExpect(content().string(""));
  assertStored(task, false);
  assertStored(survivor, true);

  String ownerToken = tokenFor(owner);
  for (SessionRows session : task.sessions) {
   mvc.perform(get("/api/v1/review-sessions/{id}", session.session)
     .header("Authorization", "Bearer " + ownerToken))
    .andExpect(status().isNotFound())
    .andExpect(jsonPath("$.message").value("Session not found"));
   mvc.perform(post("/api/v1/review-sessions/{id}/results", session.session)
     .header("Authorization", "Bearer " + ownerToken)
     .contentType(MediaType.APPLICATION_JSON)
     .content("{\"image_id\":\"deleted-image\",\"review_status\":\"confirmed\",\"duration_ms\":0,\"corrected_labels\":[],\"confirmed_errors\":[]}"))
    .andExpect(status().isNotFound())
    .andExpect(jsonPath("$.message").value("Session not found"));
  }
  assertStored(task, false);
  assertStored(survivor, true);
 }

 @Test
 void acceptsVietnameseTaskName() throws Exception {
  TaskRows task = createTask(true, true);
  task.task.name = "Nhiệm vụ kiểm duyệt ảnh đường phố";
  tasks.saveAndFlush(task.task);

  mvc.perform(delete("/api/v1/admin/tasks/{id}", task.task.id)
    .param("confirm_name", "Nhiem vu kiem duyet anh duong pho")
    .header("Authorization", "Bearer " + adminToken))
   .andExpect(status().isConflict());
  assertStored(task, true);

  mvc.perform(delete("/api/v1/admin/tasks/{id}", task.task.id)
    .param("confirm_name", "  " + task.task.name + "  ")
    .header("Authorization", "Bearer " + adminToken))
   .andExpect(status().isNoContent());
  assertStored(task, false);
 }

 @Test
 void rejectsNonAdminBeforeLookingUpTaskWithoutDeletingAnything() throws Exception {
  TaskRows task = createTask(true, true);
  String token = tokenFor(owner);

  mvc.perform(delete("/api/v1/admin/tasks/{id}", task.task.id)
    .param("confirm_name", task.task.name)
    .header("Authorization", "Bearer " + token))
   .andExpect(status().isForbidden());
  mvc.perform(delete("/api/v1/admin/tasks/{id}", Long.MAX_VALUE)
    .param("confirm_name", task.task.name)
    .header("Authorization", "Bearer " + token))
   .andExpect(status().isForbidden());

  assertStored(task, true);
 }

 @Test
 void rejectsMissingTokenWithoutDeletingAnything() throws Exception {
  TaskRows task = createTask(false, true);

  mvc.perform(delete("/api/v1/admin/tasks/{id}", task.task.id))
   .andExpect(status().isUnauthorized());

  assertStored(task, true);
 }

 @Test
 void reportsUnknownTask() throws Exception {
  mvc.perform(delete("/api/v1/admin/tasks/{id}", Long.MAX_VALUE)
    .header("Authorization", "Bearer " + adminToken))
   .andExpect(status().isNotFound())
   .andExpect(jsonPath("$.message").value("Task not found"));
 }
}
