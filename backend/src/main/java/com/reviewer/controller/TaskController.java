package com.reviewer.controller;
import com.reviewer.service.TaskService; import org.springframework.web.bind.annotation.*; import org.springframework.http.HttpStatus;
@RestController @RequestMapping("/api/v1") public class TaskController {
 private final TaskService tasks; public TaskController(TaskService tasks){this.tasks=tasks;}
 @GetMapping("/tasks") public Object tasks(){return tasks.list();}
 @PostMapping("/admin/tasks") @ResponseStatus(HttpStatus.CREATED) public Object create(@RequestBody TaskService.Create req){return tasks.create(req);}
 @GetMapping("/admin/users") public Object users(){return tasks.users();}
}
