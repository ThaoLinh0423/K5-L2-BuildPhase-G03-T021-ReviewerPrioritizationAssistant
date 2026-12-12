package com.reviewer.agent;

import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;

@Component
public class AgentCapabilityStore {
 public record Grant(
  String token,
  Long sessionId,
  Long userId,
  String queueVersion,
  String imageId,
  String boxId,
  String requestId,
  Set<String> allowedImageIds,
  String snapshotHash,
  String preExecutionLabelsJson,
  Instant expiresAt
 ) {}

 private final SecureRandom random = new SecureRandom();
 private final Map<String, Grant> grants = new ConcurrentHashMap<>();
 private final int maxGrants = 200;

 public Grant issue(
  Long sessionId,
  Long userId,
  String queueVersion,
  String imageId,
  String boxId,
  String requestId,
  Set<String> allowedImageIds,
  String snapshotHash,
  String preExecutionLabelsJson,
  int ttlSeconds
 ) {
  purge();
  if (grants.size() >= maxGrants) throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS, "Agent capability limit reached");
  byte[] bytes = new byte[32];
  random.nextBytes(bytes);
  String token = Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
  Grant grant = new Grant(
   token,
   sessionId,
   userId,
   queueVersion,
   imageId,
   boxId,
   requestId,
   Set.copyOf(allowedImageIds),
   snapshotHash,
   preExecutionLabelsJson,
   Instant.now().plusSeconds(Math.max(5, Math.min(ttlSeconds, 600)))
  );
  grants.put(token, grant);
  return grant;
 }

 public Grant require(String token) {
  if (token == null || token.isBlank() || !token.matches("[A-Za-z0-9_-]{24,128}")) {
   throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Agent context missing");
  }
  Grant grant = grants.get(token);
  if (grant == null || grant.expiresAt().isBefore(Instant.now())) {
   grants.remove(token);
   throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Agent context expired");
  }
  return grant;
 }

 public void revoke(String token) {
  if (token != null) grants.remove(token);
 }

 private void purge() {
  Instant now = Instant.now();
  grants.entrySet().removeIf(entry -> entry.getValue().expiresAt().isBefore(now));
 }
}
