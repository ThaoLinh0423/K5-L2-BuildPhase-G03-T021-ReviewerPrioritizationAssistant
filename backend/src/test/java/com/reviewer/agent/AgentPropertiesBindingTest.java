package com.reviewer.agent;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest(properties = {
 "app.agent.enabled=false",
 "app.agent.mode=hermes",
 "app.agent.adapter-base-url=http://127.0.0.1:9876",
 "app.agent.adapter-key=bound-adapter-key",
 "app.agent.internal-base-url=http://127.0.0.1:8089",
 "app.agent.internal-key=bound-internal-key",
 "app.agent.hermes-base-url=http://127.0.0.1:9999",
 "app.agent.hermes-api-key=bound-hermes-key",
 "app.agent.hermes-model=hermes-v1",
 "app.agent.hermes-toolset=t021-isolated",
 "app.agent.timeout-seconds=12",
 "app.agent.hermes-timeout-seconds=150",
 "app.agent.connect-timeout-seconds=5",
 "app.agent.max-concurrency=3",
 "app.agent.capability-ttl-seconds=45",
 "app.agent.max-message-length=2048",
 "app.agent.max-proposals=7",
 "app.agent.max-traces=15",
 "app.agent.max-history=30"
})
@ActiveProfiles("test")
class AgentPropertiesBindingTest {
 @Autowired
 private AgentProperties properties;

 @Test
 void bindsConfigurationProperties() {
  assertFalse(properties.isEnabled());
  assertEquals("hermes", properties.getMode());
  assertEquals("http://127.0.0.1:9876", properties.getAdapterBaseUrl());
  assertEquals("bound-adapter-key", properties.getAdapterKey());
  assertEquals("http://127.0.0.1:8089", properties.getInternalBaseUrl());
  assertEquals("bound-internal-key", properties.getInternalKey());
  assertEquals("http://127.0.0.1:9999", properties.getHermesBaseUrl());
  assertEquals("bound-hermes-key", properties.getHermesApiKey());
  assertEquals("hermes-v1", properties.getHermesModel());
  assertEquals("t021-isolated", properties.getHermesToolset());
  assertEquals(12, properties.getTimeoutSeconds());
  assertEquals(150, properties.getHermesTimeoutSeconds());
  assertEquals(5, properties.getConnectTimeoutSeconds());
  assertEquals(3, properties.getMaxConcurrency());
  assertEquals(45, properties.getCapabilityTtlSeconds());
  assertEquals(2048, properties.getMaxMessageLength());
  assertEquals(7, properties.getMaxProposals());
  assertEquals(15, properties.getMaxTraces());
  assertEquals(30, properties.getMaxHistory());
 }
}
