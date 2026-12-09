package com.reviewer.controller;
import com.reviewer.service.*; import com.reviewer.dto.*; import com.reviewer.enums.*; import org.springframework.web.bind.annotation.*; import org.springframework.http.*; import org.springframework.core.io.*; import jakarta.validation.Valid; import java.util.*; import java.nio.file.*;
@io.swagger.v3.oas.annotations.security.SecurityRequirement(name="bearerAuth")
@RestController public class ReviewController {
 private final ReviewService service;private final QueueService queue;
 public ReviewController(ReviewService s,QueueService q){service=s;queue=q;}
 @GetMapping("/health") public Map<String,String> health(){return Map.of("status","UP");}
 @GetMapping("/api/v1/dataset") public Map<String,Object> dataset(){return Map.of("version",queue.version(),"schema_version",queue.schema(),"dataset_version",queue.datasetVersion(),"demo",queue.demo(),"total_images",queue.ordered(ReviewMode.SEQUENTIAL,true).size());}
 @PostMapping("/api/v1/review-sessions") @ResponseStatus(HttpStatus.CREATED) public SessionResponse create(@Valid @RequestBody SessionRequest req){return service.create(req);}
 @GetMapping("/api/v1/review-sessions") public Object list(@RequestParam(defaultValue="0") int page,@RequestParam(defaultValue="20") int size){return service.list(page,size);}
 @GetMapping("/api/v1/review-sessions/{id}") public SessionResponse get(@PathVariable Long id){return SessionResponse.from(service.get(id));}
 @PatchMapping("/api/v1/review-sessions/{id}/complete") public SessionResponse complete(@PathVariable Long id){return service.complete(id);}
 public record Settings(ReviewMode mode,Integer budgetPercent){} public record Event(String imageId,String action,long durationMs){}
 @PatchMapping("/api/v1/review-sessions/{id}/settings") public Object settings(@PathVariable Long id,@RequestBody Settings req){return service.settings(id,req.mode(),req.budgetPercent());}
 @GetMapping("/api/v1/review-sessions/{id}/queue") public Object queue(@PathVariable Long id,@RequestParam(defaultValue="0") int page,@RequestParam(defaultValue="20") int size){return service.queue(id,page,size);}
 @GetMapping("/api/v1/review-sessions/{id}/images/{image}") public Object detail(@PathVariable Long id,@PathVariable String image){return service.detail(id,image);}
 @GetMapping("/api/v1/review-sessions/{id}/budget") public Object budget(@PathVariable Long id){return service.budget(id);}
 @GetMapping("/api/v1/review-sessions/{id}/progress") public Object progress(@PathVariable Long id){return service.progress(id);}
 @GetMapping("/api/v1/review-sessions/{id}/results/{image}") public Object imageResult(@PathVariable Long id,@PathVariable String image){return service.imageResult(id,image);}
 @GetMapping("/api/v1/review-sessions/{id}/images/{image}/file") public ResponseEntity<Resource> image(@PathVariable Long id,@PathVariable String image) throws Exception {Path p=service.imageFile(id,image);String type=Files.probeContentType(p);return ResponseEntity.ok().contentType(MediaType.parseMediaType(type==null?"application/octet-stream":type)).body(new FileSystemResource(p));}
 @PostMapping("/api/v1/review-sessions/{id}/results") public Object save(@PathVariable Long id,@Valid @RequestBody ResultRequest req){return service.save(id,req);}
 @GetMapping("/api/v1/review-sessions/{id}/results") public Object results(@PathVariable Long id){return service.results(id);}
 @DeleteMapping("/api/v1/review-sessions/{id}/results/{image}") @ResponseStatus(HttpStatus.NO_CONTENT) public void undo(@PathVariable Long id,@PathVariable String image){service.undo(id,image);}
 @PostMapping("/api/v1/review-sessions/{id}/logs") @ResponseStatus(HttpStatus.NO_CONTENT) public void event(@PathVariable Long id,@RequestBody Event req){service.event(id,req.imageId(),req.action(),req.durationMs());}
 @GetMapping("/api/v1/review-sessions/{id}/logs") public Object logs(@PathVariable Long id){return service.logs(id);}
 @GetMapping(value="/api/v1/review-sessions/{id}/export/logs",produces="text/csv") public String csv(@PathVariable Long id){StringBuilder b=new StringBuilder("session_id,image_id,action,duration_ms,created_at,event_data\n");for(var l:service.logs(id)){b.append(id);for(String k:List.of("image_id","action","duration_ms","created_at","event_data")){b.append(',').append('"').append(l.get(k).toString().replace("\"","\"\"")).append('"');}b.append('\n');}return b.toString();}
}
