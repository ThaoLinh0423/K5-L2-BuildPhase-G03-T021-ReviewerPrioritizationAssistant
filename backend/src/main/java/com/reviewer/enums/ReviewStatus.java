package com.reviewer.enums;
import com.fasterxml.jackson.annotation.JsonValue;
public enum ReviewStatus { CONFIRMED, EDITED, SKIPPED; @com.fasterxml.jackson.annotation.JsonCreator public static ReviewStatus parse(String value){return valueOf(value.toUpperCase(java.util.Locale.ROOT));} @JsonValue public String json(){return name().toLowerCase(java.util.Locale.ROOT);} }
