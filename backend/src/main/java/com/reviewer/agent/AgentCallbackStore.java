package com.reviewer.agent;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.HashSet;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

@Component
public class AgentCallbackStore {
 public record Entry(
  String tool,
  String status,
  String code,
  Map<String, Object> result,
  List<Map<String, Object>> proposals,
  long latencyMs,
  Instant createdAt
 ) {}

 private static final int MAX_REQUESTS = 200;
 private static final int MAX_ENTRIES_PER_REQUEST = 20;
 private static final long TTL_SECONDS = 600;

 private final Map<String, List<Entry>> store = new ConcurrentHashMap<>();

 public void record(String requestId, Entry entry) {
  if (requestId == null || requestId.isBlank() || entry == null) return;
  purge();
  if (!store.containsKey(requestId) && store.size() >= MAX_REQUESTS) return;
  store.compute(requestId, (key, existing) -> {
   List<Entry> next = existing == null ? new ArrayList<>() : new ArrayList<>(existing);
   if (next.size() < MAX_ENTRIES_PER_REQUEST) next.add(entry);
   return next;
  });
 }

 public List<Entry> entries(String requestId) {
  if (requestId == null || requestId.isBlank()) return List.of();
  List<Entry> list = store.get(requestId);
  return list == null ? List.of() : List.copyOf(list);
 }

 public List<Map<String, Object>> proposals(String requestId) {
  List<Map<String, Object>> out = new ArrayList<>();
  Set<Object> seen = new HashSet<>();
  for (Entry entry : entries(requestId)) {
   if (entry.proposals() != null) {
    for (Map<String, Object> proposal : entry.proposals()) {
     Object id = proposal.get("id");
     if (id == null || seen.add(id.toString())) out.add(proposal);
    }
   }
  }
  return out;
 }

 public void clear(String requestId) {
  if (requestId != null) store.remove(requestId);
 }

 private void purge() {
  Instant cutoff = Instant.now().minusSeconds(TTL_SECONDS);
  store.entrySet().removeIf(e -> e.getValue().isEmpty() || e.getValue().get(e.getValue().size() - 1).createdAt().isBefore(cutoff));
 }
}
