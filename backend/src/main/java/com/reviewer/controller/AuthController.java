package com.reviewer.controller;
import com.reviewer.service.AuthService;
import com.reviewer.dto.AuthRequest;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.*;
import org.springframework.http.HttpStatus;
import java.util.Map;
@RestController @RequestMapping("/api/v1/auth")
public class AuthController {
 private final AuthService auth;
 public AuthController(AuthService auth){this.auth=auth;}
 @PostMapping("/register") @ResponseStatus(HttpStatus.CREATED) public Object register(@Valid @RequestBody AuthRequest req){return auth.register(req);}
 @PostMapping("/login") public Object login(@Valid @RequestBody AuthRequest req){return auth.login(req);}
 @GetMapping("/me") @io.swagger.v3.oas.annotations.security.SecurityRequirement(name="bearerAuth") public Object me(){var user=auth.current();return Map.of("id",user.id,"username",user.username,"role",user.role);}
}
