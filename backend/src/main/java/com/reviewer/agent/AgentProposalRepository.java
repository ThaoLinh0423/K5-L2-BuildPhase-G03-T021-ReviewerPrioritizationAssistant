package com.reviewer.agent;

import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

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
 @Modifying(flushAutomatically = true, clearAutomatically = true)
 @Query("update AgentProposal p set p.snapshotHash=:updatedHash where p.sessionId=:sessionId and p.userId=:userId and p.imageId=:imageId and p.queueVersion=:queueVersion and p.status='PENDING' and p.snapshotHash=:verifiedHash and p.boxId<>:acceptedBoxId")
 int updatePendingSiblingSnapshotHashes(
  @Param("sessionId") Long sessionId,
  @Param("userId") Long userId,
  @Param("imageId") String imageId,
  @Param("queueVersion") String queueVersion,
  @Param("verifiedHash") String verifiedHash,
  @Param("acceptedBoxId") String acceptedBoxId,
  @Param("updatedHash") String updatedHash
 );
 @Modifying(flushAutomatically = true, clearAutomatically = true)
 @Query("delete from AgentProposal r where r.sessionId in (select s.id from ReviewSession s where s.taskId=:taskId)")
 void deleteByTaskId(@Param("taskId") Long taskId);
}
