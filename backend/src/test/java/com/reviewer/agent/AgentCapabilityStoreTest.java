package com.reviewer.agent;

import static org.junit.jupiter.api.Assertions.*;

import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.web.server.ResponseStatusException;

class AgentCapabilityStoreTest {
 @Test
 void issueAndRevoke() {
  AgentCapabilityStore store = new AgentCapabilityStore();
  AgentCapabilityStore.Grant grant = store.issue(1L, 2L, "v1", "img", "0", "req", Set.of("img"), "snap-1", "[]", 60);
  AgentCapabilityStore.Grant loaded = store.require(grant.token());
  assertEquals(1L, loaded.sessionId());
  assertEquals("snap-1", loaded.snapshotHash());
  assertEquals("[]", loaded.preExecutionLabelsJson());
  store.revoke(grant.token());
  assertThrows(ResponseStatusException.class, () -> store.require(grant.token()));
 }

 @Test
 void rejectsMissingAndMalformedTokens() {
  AgentCapabilityStore store = new AgentCapabilityStore();
  assertThrows(ResponseStatusException.class, () -> store.require(""));
  assertThrows(ResponseStatusException.class, () -> store.require("../bad-token"));
  assertThrows(ResponseStatusException.class, () -> store.require("short"));
 }

 @Test
 void boundsCapabilities() {
  AgentCapabilityStore store = new AgentCapabilityStore();
  for (int i = 0; i < 200; i++) {
   store.issue((long) i, 2L, "v1", null, null, "req-" + i, Set.of(), null, null, 60);
  }
  assertThrows(ResponseStatusException.class, () -> store.issue(999L, 2L, "v1", null, null, "req-over", Set.of(), null, null, 60));
 }
}
