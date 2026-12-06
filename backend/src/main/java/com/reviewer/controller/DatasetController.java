package com.reviewer.controller;
import com.reviewer.service.*;
import lombok.RequiredArgsConstructor;
import org.springframework.core.io.*;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;
import java.nio.file.Files;
import java.util.Map;
@RestController @RequiredArgsConstructor
public class DatasetController {
 private final DatasetService dataset;private final AnalyticsService analytics;
 @GetMapping("/health") public Object health(){return Map.of("status","UP");}
 @GetMapping("/api/v1/dashboard") public Object dashboard(){return analytics.dashboard();}
 @GetMapping("/api/v1/images/{id}") public ResponseEntity<Resource> image(@PathVariable String id)throws java.io.IOException{var p=dataset.path(id);String type=Files.probeContentType(p);return ResponseEntity.ok().contentType(MediaType.parseMediaType(type==null?"application/octet-stream":type)).cacheControl(CacheControl.maxAge(java.time.Duration.ofHours(1))).body(new FileSystemResource(p));}
}
