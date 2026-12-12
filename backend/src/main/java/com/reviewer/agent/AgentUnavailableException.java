package com.reviewer.agent;

public class AgentUnavailableException extends RuntimeException {
 public final String code;

 public AgentUnavailableException(String code) {
  super(code);
  this.code = code;
 }
}
