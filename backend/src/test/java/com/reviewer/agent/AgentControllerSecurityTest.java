package com.reviewer.agent;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.reviewer.dto.AuthRequest;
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
import com.reviewer.service.AuthService;
import com.reviewer.service.QueueService;
import com.sun.net.httpserver.HttpServer;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class AgentControllerSecurityTest {
 private static HttpServer adapterServer;

 @DynamicPropertySource
 static void registerAdapter(DynamicPropertyRegistry registry) {
  if (adapterServer == null) {
   try {
    adapterServer = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
   } catch (Exception e) {
    throw new IllegalStateException(e);
   }
   adapterServer.createContext("/health", exchange -> {
    String key = exchange.getRequestHeaders().getFirst("X-Adapter-Key");
    int code = "test-adapter-key".equals(key) ? 200 : 403;
    byte[] body = (code == 200 ? "{\"status\":\"ok\",\"queue_loaded\":true,\"mode\":\"fallback\"}" : "{\"status\":\"rejected\"}").getBytes(StandardCharsets.UTF_8);
    exchange.getResponseHeaders().add("Content-Type", "application/json");
    exchange.sendResponseHeaders(code, body.length);
    try (OutputStream out = exchange.getResponseBody()) {
     out.write(body);
    }
   });
   adapterServer.createContext("/execute", exchange -> {
    String key = exchange.getRequestHeaders().getFirst("X-Adapter-Key");
    if (!"test-adapter-key".equals(key)) {
     byte[] denied = "{\"status\":\"rejected\",\"code\":\"adapter_unauthorized\"}".getBytes(StandardCharsets.UTF_8);
     exchange.sendResponseHeaders(403, denied.length);
     try (OutputStream out = exchange.getResponseBody()) {
      out.write(denied);
     }
     return;
    }
    JsonNode req = new ObjectMapper().readTree(exchange.getRequestBody());
    String imageId = req.path("arguments").path("image_id").asText("06e4a00e-9ed56776");
    String responseJson = "{\"status\":\"ok\",\"mode\":\"fallback\",\"tool\":\"explain_risk\",\"result\":{\"status\":\"ok\",\"image_id\":\"" + imageId + "\",\"candidate_box_count\":5,\"limitations\":[\"H2 fallback integration smoke only\"]}}";
    byte[] body = responseJson.getBytes(StandardCharsets.UTF_8);
    exchange.getResponseHeaders().add("Content-Type", "application/json");
    exchange.sendResponseHeaders(200, body.length);
    try (OutputStream out = exchange.getResponseBody()) {
     out.write(body);
    }
   });
   adapterServer.start();
  }
  registry.add("app.agent.adapter-base-url", () -> "http://127.0.0.1:" + adapterServer.getAddress().getPort());
  registry.add("app.agent.adapter-key", () -> "test-adapter-key");
  registry.add("app.agent.internal-key", () -> "test-service-key");
 }

 @AfterAll
 static void stopServer() {
  if (adapterServer != null) {
   adapterServer.stop(0);
   adapterServer = null;
  }
 }

 @Autowired private MockMvc mvc;
 @Autowired private ObjectMapper mapper;
 @Autowired private UserRepository users;
 @Autowired private PasswordEncoder encoder;
 @Autowired private AuthService auth;
 @Autowired private QueueService queue;
 @Autowired private ReviewTaskRepository tasks;
 @Autowired private ReviewTaskImageRepository taskImages;
 @Autowired private ReviewSessionRepository sessions;

 private User ensureUser(String username, String role) {
  return users.findByUsername(username).orElseGet(() -> {
   User user = new User();
   user.username = username;
   user.passwordHash = encoder.encode("Password123!");
   user.role = role;
   return users.saveAndFlush(user);
  });
 }

 private String tokenFor(String username) {
  return String.valueOf(auth.login(new AuthRequest(username, "Password123!")).get("access_token"));
 }

 private ReviewSession createSession(User owner, User admin, ReviewMode mode, int startIndex, int endIndex) {
  List<JsonNode> ordered = queue.ordered(ReviewMode.SEQUENTIAL, true);
  ReviewTask task = new ReviewTask();
  task.name = "h2-smoke-" + owner.username + "-" + startIndex;
  task.assignedTo = owner.id;
  task.createdBy = admin.id;
  task.queueVersion = queue.version();
  task.datasetVersion = queue.datasetVersion();
  task.traceability = "{}";
  task.startIndex = startIndex;
  task.endIndex = endIndex;
  task.createdAt = Instant.now();
  task = tasks.saveAndFlush(task);
  for (int i = startIndex; i <= endIndex; i++) {
   ReviewTaskImage row = new ReviewTaskImage();
   row.taskId = task.id;
   row.queueVersion = task.queueVersion;
   row.imageId = ordered.get(i - 1).path("image_id").asText();
   row.assignedOrder = i;
   taskImages.saveAndFlush(row);
  }
  ReviewSession session = new ReviewSession();
  session.taskId = task.id;
  session.activeTaskId = task.id;
  session.userId = owner.id;
  session.reviewerCode = owner.username;
  session.datasetVersion = task.datasetVersion;
  session.queueVersion = task.queueVersion;
  session.mode = mode;
  session.blind = mode == ReviewMode.SEQUENTIAL;
  session.budgetPercent = 20;
  session.status = SessionStatus.ACTIVE;
  session.createdAt = Instant.now();
  return sessions.saveAndFlush(session);
 }

 @Test
 void enforcesJwtAndInternalServiceKeyBoundaries() throws Exception {
  mvc.perform(get("/api/v1/agent/health")).andExpect(status().isUnauthorized());
  mvc.perform(post("/api/v1/agent/chat")
    .contentType(MediaType.APPLICATION_JSON)
    .content("{\"session_id\":1,\"message\":\"hello\"}"))
   .andExpect(status().isUnauthorized());
  mvc.perform(get("/internal/agent/snapshot")).andExpect(status().isForbidden());
  mvc.perform(get("/internal/agent/snapshot").header("X-Agent-Service-Key", "wrong")).andExpect(status().isForbidden());
  mvc.perform(post("/internal/agent/trace")
    .header("X-Agent-Service-Key", "wrong")
    .contentType(MediaType.APPLICATION_JSON)
    .content("{}"))
   .andExpect(status().isForbidden());
 }

 @Test
 void evaluationEndpointsNeedAuthenticationAndAllowBothRoles() throws Exception {
  mvc.perform(post("/api/v1/agent/evaluation/chat").contentType(MediaType.APPLICATION_JSON).content("{\"message\":\"audit\"}")).andExpect(status().isUnauthorized());
  mvc.perform(get("/api/v1/agent/evaluation/overview")).andExpect(status().isUnauthorized());
  mvc.perform(get("/api/v1/agent/evaluation/report")).andExpect(status().isUnauthorized());
  for (String role : List.of("USER", "ADMIN")) {
   String name = "evaluation_" + role.toLowerCase();
   ensureUser(name, role);
   String token = tokenFor(name);
   mvc.perform(post("/api/v1/agent/evaluation/chat").header("Authorization", "Bearer " + token).contentType(MediaType.APPLICATION_JSON).content("{\"message\":\"audit\"}"))
    .andExpect(status().isOk()).andExpect(jsonPath("$.tool").value("audit_progress"));
   mvc.perform(get("/api/v1/agent/evaluation/overview").header("Authorization", "Bearer " + token)).andExpect(status().isOk()).andExpect(jsonPath("$.audit.status").value("ok"));
   mvc.perform(get("/api/v1/agent/evaluation/report").header("Authorization", "Bearer " + token)).andExpect(status().isOk());
  }
 }

 @Test
 void authenticatedH2FallbackSmokeAndRoleBlindOwnershipChecks() throws Exception {
  User admin = ensureUser("h2_admin", "ADMIN");
  User reviewerA = ensureUser("h2_rev_a", "USER");
  User reviewerB = ensureUser("h2_rev_b", "USER");
  String adminJwt = tokenFor("h2_admin");
  String jwtA = tokenFor("h2_rev_a");
  String jwtB = tokenFor("h2_rev_b");

  ReviewSession activeSession = createSession(reviewerA, admin, ReviewMode.STANDARD, 1, 3);
  ReviewSession blindSession = createSession(reviewerB, admin, ReviewMode.SEQUENTIAL, 4, 5);
  String firstRealImageId = queue.ordered(ReviewMode.SEQUENTIAL, true).get(0).path("image_id").asText();

  mvc.perform(get("/api/v1/agent/health").header("Authorization", "Bearer " + jwtA))
   .andExpect(status().isOk())
   .andExpect(jsonPath("$.status").value("ok"))
   .andExpect(jsonPath("$.mode").value("fallback"))
   .andExpect(jsonPath("$.adapter_healthy").value(true))
   .andExpect(jsonPath("$.hermes_healthy").value(false));

  mvc.perform(post("/api/v1/agent/chat")
    .header("Authorization", "Bearer " + jwtA)
    .contentType(MediaType.APPLICATION_JSON)
    .content(mapper.writeValueAsString(Map.of(
     "session_id", activeSession.id,
     "message", "Giải thích rủi ro ảnh này",
     "image_id", firstRealImageId
    ))))
   .andExpect(status().isOk())
   .andExpect(jsonPath("$.status").value("ok"))
   .andExpect(jsonPath("$.mode").value("fallback"))
   .andExpect(jsonPath("$.tool").value("explain_risk"))
   .andExpect(jsonPath("$.result.image_id").value(firstRealImageId));

  mvc.perform(post("/api/v1/agent/chat")
    .header("Authorization", "Bearer " + adminJwt)
    .contentType(MediaType.APPLICATION_JSON)
    .content(mapper.writeValueAsString(Map.of("session_id", activeSession.id, "message", "hello"))))
   .andExpect(status().isForbidden());

  mvc.perform(post("/api/v1/agent/chat")
    .header("Authorization", "Bearer " + jwtB)
    .contentType(MediaType.APPLICATION_JSON)
    .content(mapper.writeValueAsString(Map.of("session_id", blindSession.id, "message", "hello"))))
   .andExpect(status().isForbidden());

  mvc.perform(post("/api/v1/agent/chat")
    .header("Authorization", "Bearer " + jwtB)
    .contentType(MediaType.APPLICATION_JSON)
    .content(mapper.writeValueAsString(Map.of("session_id", activeSession.id, "message", "hello"))))
   .andExpect(status().isNotFound());
 }
}
