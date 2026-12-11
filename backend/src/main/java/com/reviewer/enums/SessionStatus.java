package com.reviewer.enums;
import com.fasterxml.jackson.annotation.JsonValue;
public enum SessionStatus { ACTIVE, COMPLETED; @com.fasterxml.jackson.annotation.JsonCreator public static SessionStatus parse(String value){return valueOf(value.toUpperCase(java.util.Locale.ROOT));} @JsonValue public String json(){return name().toLowerCase(java.util.Locale.ROOT);} }
