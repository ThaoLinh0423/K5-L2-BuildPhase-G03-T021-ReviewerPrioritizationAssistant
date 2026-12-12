package com.reviewer.agent;

import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("test")
class AgentContextTest {
 @Autowired
 private AgentService service;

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
}
