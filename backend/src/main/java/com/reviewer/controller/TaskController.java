package com.reviewer.controller;
import com.reviewer.service.TaskService; import org.springframework.web.bind.annotation.*; import org.springframework.http.HttpStatus;
@RestController @RequestMapping("/api/v1") public class TaskController {
 private final TaskService tasks; public TaskController(TaskService tasks){this.tasks=tasks;}
 @GetMapping("/tasks") public Object tasks(){return tasks.list();}
 @PostMapping("/admin/tasks") @ResponseStatus(HttpStatus.CREATED) public Object create(@RequestBody TaskService.Create req){return tasks.create(req);}
 @DeleteMapping("/admin/tasks/{id}") @ResponseStatus(HttpStatus.NO_CONTENT) public void delete(@PathVariable Long id,@RequestParam(name="confirm_name",required=false) String confirmName){tasks.delete(id,confirmName);}
 @GetMapping("/admin/users") public Object users(){return tasks.users();}
}
