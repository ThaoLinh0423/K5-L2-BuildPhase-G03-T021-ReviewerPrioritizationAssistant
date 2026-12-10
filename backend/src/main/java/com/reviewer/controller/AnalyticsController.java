package com.reviewer.controller;
import com.reviewer.service.AnalyticsService;
import lombok.RequiredArgsConstructor;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;
@RestController @RequestMapping("/api/v1/review-sessions/{id}") @RequiredArgsConstructor
public class AnalyticsController {
 private final AnalyticsService service;
 @GetMapping("/summary") public Object summary(@PathVariable long id){return service.summary(id);}
 @GetMapping("/export.json") public ResponseEntity<Object> json(@PathVariable long id){return ResponseEntity.ok().header("Content-Disposition","attachment; filename=session-"+id+".json").body(service.export(id));}
 @GetMapping(value="/logs.csv",produces="text/csv;charset=UTF-8") public ResponseEntity<String> csv(@PathVariable long id){return ResponseEntity.ok().header("Content-Disposition","attachment; filename=session-"+id+"-logs.csv").body(service.csv(id));}
}
