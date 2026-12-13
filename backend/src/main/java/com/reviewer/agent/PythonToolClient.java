package com.reviewer.agent;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;
import org.springframework.stereotype.Component;

@Component
public class PythonToolClient {
 private static final Set<String> LOOPBACK_HOSTS = Set.of("127.0.0.1", "localhost", "::1");
 private static final Set<String> ALLOWED_STATUSES = Set.of("ok", "unavailable", "rejected", "insufficient_evidence");

 private final AgentProperties properties;
 private final ObjectMapper mapper;
 private final HttpClient client;

 public PythonToolClient(AgentProperties properties, ObjectMapper mapper) {
  this.properties = properties;
  this.mapper = mapper;
  this.client = HttpClient.newBuilder()
   .connectTimeout(Duration.ofSeconds(properties.getConnectTimeoutSeconds()))
   .build();
 }

 public boolean configured() {
  String url = properties.getAdapterBaseUrl();
  String key = properties.getAdapterKey();
  return isLoopbackBaseUrl(url) && key != null && !key.isBlank();
 }

 public boolean healthy() {
  if (!configured()) return false;
  try {
   HttpRequest request = HttpRequest.newBuilder(URI.create(trim(properties.getAdapterBaseUrl()) + "/health"))
    .timeout(Duration.ofSeconds(Math.min(3, properties.getTimeoutSeconds())))
    .header("X-Adapter-Key", properties.getAdapterKey())
    .GET()
    .build();
   HttpResponse<String> response = client.send(request, HttpResponse.BodyHandlers.ofString());
   if (response.statusCode() != 200) return false;
   JsonNode body = mapper.readTree(response.body());
   return "ok".equals(body.path("status").asText()) && body.path("queue_loaded").asBoolean(false);
  } catch (Exception ignored) {
   return false;
  }
 }

 public Map<String, Object> call(
  String tool,
  Map<String, Object> arguments,
  String contextToken,
  String requestId,
  Map<String, Object> snapshot
 ) {
  if (!configured()) throw new AgentUnavailableException("agent_runtime_not_configured");
  try {
   Map<String, Object> payload = new LinkedHashMap<>();
   payload.put("tool", tool);
   payload.put("arguments", arguments == null ? Map.of() : arguments);
   payload.put("context_token", contextToken);
   payload.put("request_id", requestId);
   if (snapshot != null) payload.put("snapshot", snapshot);
   HttpRequest request = HttpRequest.newBuilder(URI.create(trim(properties.getAdapterBaseUrl()) + "/execute"))
    .timeout(Duration.ofSeconds(properties.getTimeoutSeconds()))
    .header("Content-Type", "application/json")
    .header("X-Adapter-Key", properties.getAdapterKey())
    .POST(HttpRequest.BodyPublishers.ofString(mapper.writeValueAsString(payload)))
    .build();
   HttpResponse<String> response = client.send(request, HttpResponse.BodyHandlers.ofString());
   int code = response.statusCode();
   if (code == 429) throw new AgentUnavailableException("agent_busy");
   if (code == 403) {
    Map<String, Object> parsed = tryParse(response.body());
    if (parsed != null && "rejected".equals(parsed.get("status"))) return parsed;
    throw new AgentUnavailableException("agent_adapter_unauthorized");
   }
   if (code >= 500) throw new AgentUnavailableException("agent_unavailable");
   Map<String, Object> parsed = tryParse(response.body());
   if (parsed == null) throw new AgentUnavailableException("agent_invalid_response");
   Object status = parsed.get("status");
   if (status == null || !ALLOWED_STATUSES.contains(String.valueOf(status))) {
    throw new AgentUnavailableException("agent_invalid_response");
   }
   if (code >= 400 && !"rejected".equals(status) && !"insufficient_evidence".equals(status)) {
    throw new AgentUnavailableException("agent_unavailable");
   }
   return parsed;
  } catch (AgentUnavailableException e) {
   throw e;
  } catch (HttpTimeoutException e) {
   throw new AgentUnavailableException("agent_timeout");
  } catch (InterruptedException e) {
   Thread.currentThread().interrupt();
   throw new AgentUnavailableException("agent_timeout");
  } catch (Exception e) {
   throw new AgentUnavailableException("agent_unavailable");
  }
 }

 private Map<String, Object> tryParse(String body) {
  if (body == null || body.isBlank()) return null;
  try {
   return mapper.readValue(body, new TypeReference<Map<String, Object>>() {});
  } catch (Exception ignored) {
   return null;
  }
 }

 static boolean isLoopbackBaseUrl(String raw) {
  if (raw == null || raw.isBlank()) return false;
  try {
   URI uri = URI.create(raw.trim());
   String scheme = uri.getScheme();
   String host = uri.getHost();
   if (scheme == null || host == null) return false;
   if (!"http".equalsIgnoreCase(scheme) && !"https".equalsIgnoreCase(scheme)) return false;
   String cleanHost = host.startsWith("[") && host.endsWith("]") ? host.substring(1, host.length() - 1) : host;
   return LOOPBACK_HOSTS.contains(cleanHost.toLowerCase()) && (uri.getPath() == null || uri.getPath().isEmpty() || "/".equals(uri.getPath()));
  } catch (Exception ignored) {
   return false;
  }
 }

 private String trim(String value) {
  String clean = value.trim();
  return clean.endsWith("/") ? clean.substring(0, clean.length() - 1) : clean;
 }
}
