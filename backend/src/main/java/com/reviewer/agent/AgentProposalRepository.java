package com.reviewer.agent;

import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

public interface AgentProposalRepository extends JpaRepository<AgentProposal, Long> {
 Optional<AgentProposal> findByIdAndUserId(Long id, Long userId);
 Optional<AgentProposal> findFirstBySessionIdAndUserIdAndBaseHashAndSnapshotHashAndStatus(
  Long sessionId,
  Long userId,
  String baseHash,
  String snapshotHash,
  String status
 );
 List<AgentProposal> findTop20BySessionIdAndUserIdOrderByIdDesc(Long sessionId, Long userId);
}
