package com.reviewer.enums;
import com.fasterxml.jackson.annotation.JsonValue;
public enum ReviewMode { SEQUENTIAL, STANDARD, SAFETY; @com.fasterxml.jackson.annotation.JsonCreator public static ReviewMode parse(String value){return valueOf(value.toUpperCase(java.util.Locale.ROOT));} @JsonValue public String json(){return name().toLowerCase(java.util.Locale.ROOT);} }
