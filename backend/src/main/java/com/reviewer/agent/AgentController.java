package com.reviewer.agent;

import jakarta.validation.Valid;
import java.util.List;
import java.util.Map;
import org.springframework.web.bind.annotation.*;

@io.swagger.v3.oas.annotations.security.SecurityRequirement(name = "bearerAuth")
@RestController
public class AgentController {
 private final AgentService service;

 public AgentController(AgentService service) {
  this.service = service;
 }

 @GetMapping("/api/v1/agent/health")
 public Map<String, Object> health() {
  return service.health();
 }

 @PostMapping("/api/v1/agent/chat")
 public Map<String, Object> chat(@Valid @RequestBody AgentChatRequest request) {
  return service.chat(request);
 }

 @PostMapping("/api/v1/agent/evaluation/chat")
 public Map<String, Object> evaluationChat(@Valid @RequestBody AgentEvaluationChatRequest request) {
  return service.evaluationChat(request);
 }

 @GetMapping("/api/v1/agent/evaluation/overview")
 public Map<String, Object> evaluationOverview() {
  return service.evaluationOverview();
 }

 @GetMapping("/api/v1/agent/evaluation/report")
 public Map<String, Object> evaluationReport() {
  return service.evaluationReport();
 }

 @PostMapping("/api/v1/agent/feedback")
 public Map<String, Object> feedback(@Valid @RequestBody AgentFeedbackRequest request) {
  return service.feedback(request);
 }

 @GetMapping("/api/v1/agent/sessions/{sessionId}/proposals")
 public List<Map<String, Object>> proposals(@PathVariable Long sessionId) {
  return service.proposals(sessionId);
 }

 @PostMapping("/api/v1/agent/proposals/{id}/accept")
 public Map<String, Object> accept(@PathVariable Long id, @Valid @RequestBody AgentAcceptRequest request) {
  return service.acceptProposal(id, request.sessionId(), request.durationMs());
 }

 @PostMapping("/api/v1/agent/proposals/{id}/reject")
 public Map<String, Object> reject(@PathVariable Long id, @Valid @RequestBody AgentSessionRequest request) {
  return service.rejectProposal(id, request.sessionId());
 }

 @PostMapping("/api/v1/agent/sessions/{sessionId}/plan/preview")
 public Map<String, Object> preview(@PathVariable Long sessionId, @Valid @RequestBody AgentPlanRequest request) {
  if (!sessionId.equals(request.sessionId())) throw new IllegalArgumentException("session_id mismatch");
  return service.previewPlan(request);
 }

 @PostMapping("/api/v1/agent/plans/{id}/apply")
 public Map<String, Object> apply(@PathVariable Long id, @Valid @RequestBody AgentSessionRequest request) {
  return service.applyPlan(id, request.sessionId());
 }

 @PostMapping("/api/v1/agent/plans/{id}/cancel")
 public Map<String, Object> cancel(@PathVariable Long id, @Valid @RequestBody AgentSessionRequest request) {
  return service.cancelPlan(id, request.sessionId());
 }
}
