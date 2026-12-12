package com.reviewer.agent;

import java.util.Map;
import org.springframework.web.bind.annotation.*;

@RestController
public class AgentInternalController {
 private final AgentService service;

 public AgentInternalController(AgentService service) {
  this.service = service;
 }

 @PostMapping("/internal/agent/trace")
 public Map<String, Object> trace(@RequestHeader(value = "X-Agent-Service-Key", required = false) String serviceKey, @RequestBody Map<String, Object> body) {
  return service.trace(serviceKey, body);
 }

 @GetMapping("/internal/agent/snapshot")
 public Map<String, Object> snapshot(@RequestHeader(value = "X-Agent-Service-Key", required = false) String serviceKey, @RequestHeader(value = "X-Agent-Context-Token", required = false) String token) {
  return service.snapshot(serviceKey, token);
 }
}
