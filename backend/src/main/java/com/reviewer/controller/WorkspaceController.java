package com.reviewer.controller;
import com.reviewer.dto.request.*;
import com.reviewer.service.*;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;
@RestController @RequestMapping("/api/v1/review-sessions/{id}") @RequiredArgsConstructor
public class WorkspaceController {
 private final ReviewWorkspaceService service;
 @GetMapping("/queue") public Object queue(@PathVariable long id){return service.queue(id);}
 @GetMapping("/images/{image}") public Object image(@PathVariable long id,@PathVariable String image){return service.detail(id,image);}
 @PostMapping("/images/{image}/result") public Object save(@PathVariable long id,@PathVariable String image,@Valid @RequestBody ResultRequest r){return service.save(id,image,r);}
 @PostMapping("/images/{image}/undo") @ResponseStatus(HttpStatus.NO_CONTENT) public void undo(@PathVariable long id,@PathVariable String image){service.undo(id,image);}
 @PostMapping("/logs") @ResponseStatus(HttpStatus.NO_CONTENT) public void log(@PathVariable long id,@Valid @RequestBody LogRequest r){service.log(id,r);}
 @GetMapping("/results") public Object results(@PathVariable long id){return service.history(id);}
 @GetMapping("/budget") public Object budget(@PathVariable long id){return service.budget(id);}
}
