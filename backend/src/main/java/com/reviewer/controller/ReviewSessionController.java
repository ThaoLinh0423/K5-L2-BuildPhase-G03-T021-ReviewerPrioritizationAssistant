package com.reviewer.controller;
import com.reviewer.dto.request.*;
import com.reviewer.service.*;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;
@RestController @RequestMapping("/api/v1/review-sessions") @RequiredArgsConstructor
public class ReviewSessionController {
 private final ReviewSessionService service;
 @PostMapping @ResponseStatus(HttpStatus.CREATED) public Object create(@Valid @RequestBody SessionRequest r){return service.create(r);}
 @GetMapping public Object list(@RequestParam(defaultValue="0") int page,@RequestParam(defaultValue="10") int size){return service.list(page,size);}
 @GetMapping("/{id}") public Object detail(@PathVariable long id){return service.detail(id);}
 @PatchMapping("/{id}/complete") public Object complete(@PathVariable long id){return service.complete(id);}
 @PatchMapping("/{id}/settings") public Object settings(@PathVariable long id,@Valid @RequestBody SettingsRequest r){return service.settings(id,r);}
}
