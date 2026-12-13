package com.reviewer.agent;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.transaction.annotation.Transactional;

@SpringBootTest
@ActiveProfiles("test")
class AgentContextTest {
 @Autowired
 private AgentService service;

 @Autowired
 private AgentProposalRepository proposals;

 @Test
 void contextLoadsAndHealthReflectsActualAdapterReadinessWithoutSecrets() {
  Map<String, Object> health = service.health();
  assertEquals(true, health.get("enabled"));
  assertEquals("fallback", health.get("mode"));
  assertEquals(false, health.get("adapter_healthy"));
  assertEquals("unavailable", health.get("status"));
  assertEquals(false, health.get("hermes_healthy"));
  assertFalse(health.containsKey("hermes_api_key"));
  assertFalse(health.containsKey("internal_key"));
  assertFalse(health.containsKey("adapter_key"));
 }

 @Test
 @Transactional
 void siblingSnapshotUpdateExcludesSameBoxOlderSnapshotsAndOtherScopes() {
  AgentProposal eligible = pendingProposal("1", "verified");
  AgentProposal sameBox = pendingProposal("0", "verified");
  AgentProposal olderSnapshot = pendingProposal("2", "older");
  AgentProposal otherImage = pendingProposal("1", "verified");
  otherImage.imageId = "bbbbbbbb-22222222";
  AgentProposal otherSession = pendingProposal("1", "verified");
  otherSession.sessionId = 6L;
  AgentProposal otherUser = pendingProposal("1", "verified");
  otherUser.userId = 8L;
  AgentProposal otherQueue = pendingProposal("1", "verified");
  otherQueue.queueVersion = "v2";
  AgentProposal decided = pendingProposal("1", "verified");
  decided.status = "ACCEPTED";
  List<AgentProposal> rows = List.of(eligible, sameBox, olderSnapshot, otherImage, otherSession, otherUser, otherQueue, decided);
  proposals.saveAll(rows);

  assertEquals(1, proposals.updatePendingSiblingSnapshotHashes(5L, 7L, "aaaaaaaa-11111111", "v1", "verified", "0", "updated"));
  for (AgentProposal row : rows) {
   AgentProposal stored = proposals.findById(row.id).orElseThrow();
   assertEquals(row == eligible ? "updated" : row.snapshotHash, stored.snapshotHash);
  }
 }

 private AgentProposal pendingProposal(String boxId, String snapshotHash) {
  AgentProposal proposal = new AgentProposal();
  proposal.sessionId = 5L;
  proposal.userId = 7L;
  proposal.imageId = "aaaaaaaa-11111111";
  proposal.boxId = boxId;
  proposal.action = "REMOVE_BOX";
  proposal.queueVersion = "v1";
  proposal.baseHash = "base";
  proposal.snapshotHash = snapshotHash;
  return proposal;
 }
}
