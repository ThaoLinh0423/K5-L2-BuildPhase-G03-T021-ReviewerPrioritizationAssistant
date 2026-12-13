package com.reviewer.service;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.reviewer.dto.ResultRequest;
import com.reviewer.entity.ReviewResult;
import com.reviewer.entity.ReviewSession;
import com.reviewer.entity.User;
import com.reviewer.enums.ReviewMode;
import com.reviewer.enums.ReviewStatus;
import com.reviewer.enums.SessionStatus;
import com.reviewer.repository.ReviewLogRepository;
import com.reviewer.repository.ReviewResultRepository;
import com.reviewer.repository.ReviewSessionRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class ReviewServiceTest {

  private final ObjectMapper mapper = new ObjectMapper().findAndRegisterModules();
  private ReviewSessionRepository sessions;
  private ReviewResultRepository results;
  private ReviewLogRepository logs;
  private AuthService auth;
  private TaskService tasks;
  private ReviewService service;
  private ReviewSession activeSession;

  @TempDir
  Path tempDir;

  @BeforeEach
  void setUp() throws Exception {
    String queueJson = """
      {
        "schema_version": "2.1-real",
        "dataset": "BDD100K",
        "split": "test",
        "images": [
          {
            "image_id": "img-1",
            "image_path": "images/img-1.jpg",
            "width": 1280,
            "height": 720,
            "original_order": 1,
            "risk_score": 0.9,
            "safety_score": 0.8,
            "boxes": [
              {
                "box_id": "0",
                "status": "OK",
                "original": {"category": "car", "coordinates": [0.1, 0.1, 0.3, 0.3]}
              },
              {
                "box_id": "3",
                "status": "MISSING",
                "predicted": {"category": "car", "coordinates": [0.25, 0.37, 0.41, 0.49]}
              },
              {
                "box_id": "4",
                "status": "MISSING",
                "predicted": {"category": "traffic sign", "coordinates": [0.6, 0.3, 0.65, 0.35]}
              },
              {
                "box_id": "5",
                "status": "EXTRA",
                "original": {"category": "car", "coordinates": [0.5, 0.5, 0.55, 0.55]}
              }
            ]
          }
        ]
      }
      """;
    Files.writeString(tempDir.resolve("queue.json"), queueJson);
    QueueService queue = new QueueService(mapper, tempDir.toString());

    sessions = mock(ReviewSessionRepository.class);
    results = mock(ReviewResultRepository.class);
    logs = mock(ReviewLogRepository.class);
    auth = mock(AuthService.class);
    tasks = mock(TaskService.class);

    User user = new User();
    user.id = 2L;
    user.username = "reviewer01";
    user.role = "USER";
    when(auth.current()).thenReturn(user);

    activeSession = new ReviewSession();
    activeSession.id = 1L;
    activeSession.userId = 2L;
    activeSession.taskId = 10L;
    activeSession.mode = ReviewMode.STANDARD;
    activeSession.blind = false;
    activeSession.status = SessionStatus.ACTIVE;
    activeSession.queueVersion = queue.version();
    when(sessions.lockById(1L, 2L)).thenReturn(Optional.of(activeSession));
    when(sessions.findByIdAndUserId(1L, 2L)).thenReturn(Optional.of(activeSession));
    when(tasks.ids(10L)).thenReturn(new java.util.HashSet<>(List.of("img-1")));
    when(results.save(any())).thenAnswer(inv -> inv.getArgument(0));

    service = new ReviewService(sessions, results, logs, queue, mapper, auth, tasks);
  }

  @Test
  @SuppressWarnings("unchecked")
  void saveAndReturnSuggestionDecisionsIncludingAgentIdsAndDismissed() throws Exception {
    JsonNode labels = mapper.readTree("""
      [
        {"box_id": "0", "category": "car", "coordinates": [0.1, 0.1, 0.3, 0.3]},
        {"box_id": "agent-3", "category": "car", "coordinates": [0.2625, 0.375, 0.40625, 0.4875]}
      ]
      """);
    JsonNode errors = mapper.readTree("[]");
    JsonNode decisions = mapper.readTree("""
      [
        {"box_id": "3", "label_id": "agent-3", "decision": "modified", "source": "refine"},
        {"box_id": "4", "label_id": null, "decision": "dismissed", "source": "reviewer"},
        {"box_id": "5", "label_id": null, "decision": "accepted", "source": "prediction"}
      ]
      """);

    ResultRequest req = new ResultRequest("img-1", ReviewStatus.EDITED, 1200, labels, errors, decisions);
    Map<String, Object> saved = service.save(1L, req);

    assertTrue(saved.containsKey("suggestion_decisions"));
    List<Map<String, Object>> out = mapper.convertValue(saved.get("suggestion_decisions"), List.class);
    assertEquals(3, out.size());
    assertEquals("agent-3", out.get(0).get("label_id"));
    assertEquals("dismissed", out.get(1).get("decision"));
    assertNull(out.get(1).get("label_id"));
  }

  @Test
  void legacyRecordsOmitKeyAndOmittedSendPreservesExistingDecisions() throws Exception {
    ReviewResult existing = new ReviewResult();
    existing.sessionId = 1L;
    existing.imageId = "img-1";
    existing.reviewMode = ReviewMode.STANDARD;
    existing.reviewStatus = ReviewStatus.EDITED;
    existing.originalLabels = "[]";
    existing.correctedLabels = "[]";
    existing.confirmedErrors = "[]";
    existing.suggestionDecisions = null;

    when(results.findBySessionIdAndImageId(1L, "img-1")).thenReturn(Optional.of(existing));
    Map<String, Object> legacyRead = service.imageResult(1L, "img-1");
    assertFalse(legacyRead.containsKey("suggestion_decisions"));

    JsonNode labels = mapper.readTree("""
      [{"box_id": "0", "category": "car", "coordinates": [0.1, 0.1, 0.3, 0.3]}]
      """);
    existing.suggestionDecisions = """
      [{"box_id":"4","label_id":null,"decision":"dismissed","source":"reviewer"}]
      """.trim();

    ResultRequest oldClientReq = new ResultRequest("img-1", ReviewStatus.EDITED, 500, labels, mapper.readTree("[]"));
    Map<String, Object> preserved = service.save(1L, oldClientReq);
    assertTrue(preserved.containsKey("suggestion_decisions"));
    assertEquals(1, ((JsonNode) preserved.get("suggestion_decisions")).size());

    ResultRequest clearReq = new ResultRequest("img-1", ReviewStatus.CONFIRMED, 500, labels, mapper.readTree("[]"), mapper.readTree("[]"));
    Map<String, Object> cleared = service.save(1L, clearReq);
    assertTrue(cleared.containsKey("suggestion_decisions"));
    assertEquals(0, ((JsonNode) cleared.get("suggestion_decisions")).size());
  }

  @Test
  void rejectsLegacyLabelRemovalUntilTheLinkedDecisionIsUpdated() throws Exception {
    JsonNode labels = mapper.readTree("""
      [{"box_id":"agent-3","category":"car","coordinates":[0.25,0.37,0.41,0.49]}]
      """);
    JsonNode decisions = mapper.readTree("""
      [{"box_id":"3","label_id":"agent-3","decision":"modified","source":"refine"}]
      """);
    ReviewResult existing = new ReviewResult();
    existing.correctedLabels = labels.toString();
    existing.suggestionDecisions = decisions.toString();
    when(results.findBySessionIdAndImageId(1L, "img-1")).thenReturn(Optional.of(existing));

    JsonNode empty = mapper.createArrayNode();
    ResultRequest legacyRemoval = new ResultRequest("img-1", ReviewStatus.EDITED, 500, empty, empty);
    var conflict = assertThrows(org.springframework.web.server.ResponseStatusException.class,
        () -> service.save(1L, legacyRemoval));
    assertEquals(org.springframework.http.HttpStatus.CONFLICT, conflict.getStatusCode());
    assertEquals(labels.toString(), existing.correctedLabels);
    assertEquals(decisions.toString(), existing.suggestionDecisions);
    org.mockito.Mockito.verify(results, org.mockito.Mockito.never()).save(any());
    org.mockito.Mockito.verifyNoInteractions(logs);

    JsonNode dismissed = mapper.readTree("""
      [{"box_id":"3","label_id":null,"decision":"dismissed","source":"reviewer"}]
      """);
    ResultRequest linkedRemoval = new ResultRequest("img-1", ReviewStatus.EDITED, 500, empty, empty, dismissed);
    var result = service.save(1L, linkedRemoval);
    assertEquals(empty, result.get("corrected_labels"));
    assertEquals(dismissed, result.get("suggestion_decisions"));
  }

  @Test
  void rejectInvalidOkDuplicateMissingLabelOrBlindNonEmptyDecisions() throws Exception {
    JsonNode labels = mapper.readTree("""
      [{"box_id": "0", "category": "car", "coordinates": [0.1, 0.1, 0.3, 0.3]}]
      """);
    JsonNode empty = mapper.readTree("[]");

    // OK candidate
    assertThrows(IllegalArgumentException.class, () -> service.save(1L, new ResultRequest(
      "img-1", ReviewStatus.EDITED, 100, labels, empty,
      mapper.readTree("""
        [{"box_id": "0", "label_id": "0", "decision": "accepted", "source": "prediction"}]
        """)
    )));

    // Duplicate box_id
    assertThrows(IllegalArgumentException.class, () -> service.save(1L, new ResultRequest(
      "img-1", ReviewStatus.EDITED, 100, labels, empty,
      mapper.readTree("""
        [
          {"box_id": "4", "label_id": null, "decision": "dismissed", "source": "reviewer"},
          {"box_id": "4", "label_id": null, "decision": "dismissed", "source": "reviewer"}
        ]
        """)
    )));

    // Missing label_id for accepted MISSING candidate
    assertThrows(IllegalArgumentException.class, () -> service.save(1L, new ResultRequest(
      "img-1", ReviewStatus.EDITED, 100, labels, empty,
      mapper.readTree("""
        [{"box_id": "3", "label_id": null, "decision": "accepted", "source": "prediction"}]
        """)
    )));

    // Dangling label_id not in corrected_labels
    assertThrows(IllegalArgumentException.class, () -> service.save(1L, new ResultRequest(
      "img-1", ReviewStatus.EDITED, 100, labels, empty,
      mapper.readTree("""
        [{"box_id": "3", "label_id": "3", "decision": "accepted", "source": "prediction"}]
        """)
    )));

    // Blind session rejects non-empty suggestion_decisions
    activeSession.blind = true;
    activeSession.mode = ReviewMode.SEQUENTIAL;
    assertThrows(IllegalArgumentException.class, () -> service.save(1L, new ResultRequest(
      "img-1", ReviewStatus.EDITED, 100, labels, empty,
      mapper.readTree("""
        [{"box_id": "4", "label_id": null, "decision": "dismissed", "source": "reviewer"}]
        """)
    )));
  }

  @Test
  @SuppressWarnings("unchecked")
  void saveAndValidatePolygonsAndPreserveOrClearLegacyWrites() throws Exception {
    JsonNode withPoly = mapper.readTree("""
      [
        {
          "box_id": "3",
          "category": "car",
          "coordinates": [0.2625, 0.375, 0.40625, 0.4875],
          "polygon": [[0.2625, 0.425], [0.30, 0.375], [0.39, 0.375], [0.40625, 0.4875], [0.2625, 0.4875]]
        }
      ]
      """);
    Map<String, Object> saved = service.save(1L, new ResultRequest("img-1", ReviewStatus.EDITED, 500, withPoly, mapper.readTree("[]"), mapper.readTree("[]")));
    JsonNode savedLabels = (JsonNode) saved.get("corrected_labels");
    assertTrue(savedLabels.get(0).get("polygon").isArray());
    assertEquals(5, savedLabels.get(0).get("polygon").size());

    // Self-intersecting bowtie rejected
    JsonNode bowtie = mapper.readTree("""
      [
        {
          "box_id": "3",
          "category": "car",
          "coordinates": [0.2, 0.2, 0.4, 0.4],
          "polygon": [[0.2, 0.2], [0.4, 0.4], [0.4, 0.2], [0.2, 0.4]]
        }
      ]
      """);
    assertThrows(IllegalArgumentException.class, () -> service.save(1L, new ResultRequest("img-1", ReviewStatus.EDITED, 500, bowtie, mapper.readTree("[]"))));

    // Bbox deviating > 1px rejected
    JsonNode offBbox = mapper.readTree("""
      [
        {
          "box_id": "3",
          "category": "car",
          "coordinates": [0.2625, 0.375, 0.45, 0.4875],
          "polygon": [[0.2625, 0.425], [0.30, 0.375], [0.39, 0.375], [0.40625, 0.4875], [0.2625, 0.4875]]
        }
      ]
      """);
    assertThrows(IllegalArgumentException.class, () -> service.save(1L, new ResultRequest("img-1", ReviewStatus.EDITED, 500, offBbox, mapper.readTree("[]"))));

    // Simulate legacy client re-saving unchanged box without polygon -> preserves stored polygon
    ReviewResult existing = new ReviewResult();
    existing.sessionId = 1L;
    existing.imageId = "img-1";
    existing.correctedLabels = withPoly.toString();
    when(results.findBySessionIdAndImageId(1L, "img-1")).thenReturn(Optional.of(existing));

    JsonNode omittedPolySameBox = mapper.readTree("""
      [{"box_id": "3", "category": "truck", "coordinates": [0.2625, 0.375, 0.40625, 0.4875]}]
      """);
    Map<String, Object> kept = service.save(1L, new ResultRequest("img-1", ReviewStatus.EDITED, 500, omittedPolySameBox, mapper.readTree("[]")));
    JsonNode keptLabels = (JsonNode) kept.get("corrected_labels");
    assertEquals("truck", keptLabels.get(0).get("category").asText());
    assertTrue(keptLabels.get(0).get("polygon").isArray());

    // Legacy client modifying coordinates while omitting polygon -> 409 CONFLICT
    JsonNode omittedPolyChangedBox = mapper.readTree("""
      [{"box_id": "3", "category": "car", "coordinates": [0.2, 0.3, 0.4, 0.5]}]
      """);
    assertThrows(org.springframework.web.server.ResponseStatusException.class, () ->
      service.save(1L, new ResultRequest("img-1", ReviewStatus.EDITED, 500, omittedPolyChangedBox, mapper.readTree("[]")))
    );

    // Explicit clear with polygon: null -> removes polygon cleanly even when box changes
    JsonNode explicitClear = mapper.readTree("""
      [{"box_id": "3", "category": "car", "coordinates": [0.2, 0.3, 0.4, 0.5], "polygon": null}]
      """);
    Map<String, Object> cleared = service.save(1L, new ResultRequest("img-1", ReviewStatus.EDITED, 500, explicitClear, mapper.readTree("[]")));
    JsonNode clearedLabels = (JsonNode) cleared.get("corrected_labels");
    assertFalse(clearedLabels.get(0).has("polygon"));
  }
}
