package com.reviewer.agent;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.stereotype.Component;

@Component
@ConfigurationProperties(prefix = "app.agent")
public class AgentProperties {
 private boolean enabled = true;
 private String mode = "fallback";
 private String adapterBaseUrl = "http://127.0.0.1:8765";
 private String adapterKey = "";
 private String internalBaseUrl = "http://127.0.0.1:8080";
 private String internalKey = "";
 private String hermesBaseUrl = "http://127.0.0.1:8642";
 private String hermesApiKey = "";
 private String hermesModel = "hermes";
 private String hermesToolset = "t021-quality";
 private int timeoutSeconds = 20;
 private int hermesTimeoutSeconds = 180;
 private int connectTimeoutSeconds = 3;
 private int maxConcurrency = 4;
 private int capabilityTtlSeconds = 240;
 private int maxMessageLength = 4000;
 private int maxProposals = 5;
 private int maxTraces = 20;
 private int maxHistory = 50;

 public boolean isEnabled() {
  return enabled;
 }

 public void setEnabled(boolean enabled) {
  this.enabled = enabled;
 }

 public String getMode() {
  return mode;
 }

 public void setMode(String mode) {
  this.mode = mode;
 }

 public String getAdapterBaseUrl() {
  return adapterBaseUrl;
 }

 public void setAdapterBaseUrl(String adapterBaseUrl) {
  this.adapterBaseUrl = adapterBaseUrl;
 }

 public String getAdapterKey() {
  return adapterKey;
 }

 public void setAdapterKey(String adapterKey) {
  this.adapterKey = adapterKey;
 }

 public String getInternalBaseUrl() {
  return internalBaseUrl;
 }

 public void setInternalBaseUrl(String internalBaseUrl) {
  this.internalBaseUrl = internalBaseUrl;
 }

 public String getInternalKey() {
  return internalKey;
 }

 public void setInternalKey(String internalKey) {
  this.internalKey = internalKey;
 }

 public String getHermesBaseUrl() {
  return hermesBaseUrl;
 }

 public void setHermesBaseUrl(String hermesBaseUrl) {
  this.hermesBaseUrl = hermesBaseUrl;
 }

 public String getHermesApiKey() {
  return hermesApiKey;
 }

 public void setHermesApiKey(String hermesApiKey) {
  this.hermesApiKey = hermesApiKey;
 }

 public String getHermesModel() {
  return hermesModel;
 }

 public void setHermesModel(String hermesModel) {
  this.hermesModel = hermesModel;
 }

 public String getHermesToolset() {
  return hermesToolset;
 }

 public void setHermesToolset(String hermesToolset) {
  this.hermesToolset = hermesToolset;
 }

 public int getTimeoutSeconds() {
  return Math.max(1, Math.min(timeoutSeconds, 180));
 }

 public void setTimeoutSeconds(int timeoutSeconds) {
  this.timeoutSeconds = timeoutSeconds;
 }

 public int getHermesTimeoutSeconds() {
  return Math.max(5, Math.min(hermesTimeoutSeconds, 180));
 }

 public void setHermesTimeoutSeconds(int hermesTimeoutSeconds) {
  this.hermesTimeoutSeconds = hermesTimeoutSeconds;
 }

 public int getConnectTimeoutSeconds() {
  return Math.max(1, Math.min(connectTimeoutSeconds, 15));
 }

 public void setConnectTimeoutSeconds(int connectTimeoutSeconds) {
  this.connectTimeoutSeconds = connectTimeoutSeconds;
 }

 public int getMaxConcurrency() {
  return Math.max(1, Math.min(maxConcurrency, 32));
 }

 public void setMaxConcurrency(int maxConcurrency) {
  this.maxConcurrency = maxConcurrency;
 }

 public int getCapabilityTtlSeconds() {
  return Math.max(5, Math.min(capabilityTtlSeconds, 600));
 }

 public void setCapabilityTtlSeconds(int capabilityTtlSeconds) {
  this.capabilityTtlSeconds = capabilityTtlSeconds;
 }

 public int getMaxMessageLength() {
  return Math.max(100, Math.min(maxMessageLength, 10000));
 }

 public void setMaxMessageLength(int maxMessageLength) {
  this.maxMessageLength = maxMessageLength;
 }

 public int getMaxProposals() {
  return Math.max(1, Math.min(maxProposals, 50));
 }

 public void setMaxProposals(int maxProposals) {
  this.maxProposals = maxProposals;
 }

 public int getMaxTraces() {
  return Math.max(1, Math.min(maxTraces, 100));
 }

 public void setMaxTraces(int maxTraces) {
  this.maxTraces = maxTraces;
 }

 public int getMaxHistory() {
  return Math.max(1, Math.min(maxHistory, 200));
 }

 public void setMaxHistory(int maxHistory) {
  this.maxHistory = maxHistory;
 }
}
