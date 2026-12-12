package com.reviewer.service;

import com.reviewer.dto.AuthRequest;
import com.reviewer.entity.User;
import com.reviewer.repository.UserRepository;
import org.hibernate.Hibernate;
import org.springframework.stereotype.Service;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.dao.DataIntegrityViolationException;

import java.time.Instant;
import java.util.*;
import java.nio.charset.StandardCharsets;

@Service
public class AuthService {
    private final UserRepository users;
    private final PasswordEncoder passwords;
    private final JwtEncoder encoder;

    public AuthService(UserRepository users, PasswordEncoder passwords, JwtEncoder encoder) {
        this.users = users;
        this.passwords = passwords;
        this.encoder = encoder;
    }

    public Map<String, Object> register(AuthRequest req) {
        String name = req.username().toLowerCase(Locale.ROOT);
        if (req.password().getBytes(StandardCharsets.UTF_8).length > 72)
            throw new IllegalArgumentException("Password exceeds 72 UTF-8 bytes");
        if (users.findByUsername(name).isPresent())
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Tên người dùng đã tồn tại");
        User user = new User();
        user.username = name;
        user.passwordHash = passwords.encode(req.password());
        try {
            users.saveAndFlush(user);
        } catch (DataIntegrityViolationException e) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Tên người dùng đã tồn tại");
        }
        return Map.of("username", user.username);
    }

    public Map<String, Object> login(AuthRequest req) {
        User user = users.findByUsername(req.username().toLowerCase(Locale.ROOT)).orElseThrow(() -> invalid());
        if (req.password().getBytes(StandardCharsets.UTF_8).length > 72 || !passwords.matches(req.password(), user.passwordHash))
            throw invalid();
        Instant now = Instant.now();
        JwtClaimsSet claims = JwtClaimsSet.builder().issuer("reviewlab").subject(user.id.toString()).issuedAt(now).expiresAt(now.plusSeconds(28800)).claim("username", user.username).build();
        String token = encoder.encode(JwtEncoderParameters.from(JwsHeader.with(MacAlgorithm.HS256).build(), claims)).getTokenValue();
        return Map.of("access_token", token, "token_type", "Bearer", "expires_in", 28800, "username", user.username, "role", user.role);
    }

    private ResponseStatusException invalid() {
        return new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Sai tên người dùng hoặc mật khẩu");
    }

    public User current() {
        var auth = SecurityContextHolder
                .getContext()
                .getAuthentication();

        if (auth == null || !(auth.getPrincipal() instanceof Jwt jwt)) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }

        User user = users.findById(Long.valueOf(jwt.getSubject()))
                .orElseThrow(() ->
                        new ResponseStatusException(HttpStatus.UNAUTHORIZED)
                );

        return (User) Hibernate.unproxy(user);
    }
}
