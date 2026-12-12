package com.reviewer.agent;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

@Component
public class AgentTraceStore {
 public record Trace(String tool, String status, String code, long latencyMs, Instant createdAt) {}

 private final Map<String, List<Trace>> traces = new ConcurrentHashMap<>();
 private final int maxTraces = 20;

 public void add(String requestId, Trace trace) {
  if (requestId == null || requestId.isBlank()) return;
  traces.compute(requestId, (key, existing) -> {
   List<Trace> next = existing == null ? new ArrayList<>() : new ArrayList<>(existing);
   if (next.size() < maxTraces) next.add(trace);
   return next;
  });
 }

 public List<Trace> get(String requestId) {
  List<Trace> value = traces.get(requestId);
  return value == null ? List.of() : List.copyOf(value);
 }

 public void clear(String requestId) {
  if (requestId != null) traces.remove(requestId);
 }
}
