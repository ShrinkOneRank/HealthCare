package com.healthcare.controller;

import com.healthcare.entity.Account;
import com.healthcare.entity.User;
import com.healthcare.repository.AccountRepository;
import com.healthcare.repository.UserRepository;
import com.healthcare.util.JwtUtil;
import jakarta.validation.Valid;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.ResponseEntity;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.web.bind.annotation.*;

import java.time.LocalDateTime;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

@RestController
@RequestMapping("/api/auth")
public class AuthController {
    private final AccountRepository accountRepository;
    private final UserRepository userRepository;
    private final PasswordEncoder passwordEncoder;
    private final JwtUtil jwtUtil;

    public AuthController(AccountRepository accountRepository, UserRepository userRepository, PasswordEncoder passwordEncoder, JwtUtil jwtUtil) {
        this.accountRepository = accountRepository;
        this.userRepository = userRepository;
        this.passwordEncoder = passwordEncoder;
        this.jwtUtil = jwtUtil;
    }

    public static class RegisterRequest {
        public String phone;
        public String password;
        public String name;
        public Boolean isOwner;
    }

    @PostMapping("/register")
    public ResponseEntity<?> register(@RequestBody @Valid RegisterRequest req) {
        if (req.phone == null || req.password == null) {
            return ResponseEntity.badRequest().body(Map.of("error", "phone and password required"));
        }
        Optional<Account> exists = accountRepository.findByPhone(req.phone);
        if (exists.isPresent()) {
            return ResponseEntity.badRequest().body(Map.of("error", "phone already registered"));
        }
        User user = new User();
        user.setName(req.name != null ? req.name : "");
        user.setPhone(req.phone);
        user.setIsOwner(req.isOwner != null ? req.isOwner : false);
        userRepository.save(user);

        Account acct = new Account();
        acct.setUser(user);
        acct.setPhone(req.phone);
        acct.setPasswordHash(passwordEncoder.encode(req.password));
        acct.setCreatedAt(LocalDateTime.now());
        accountRepository.save(acct);

        String token = jwtUtil.generateToken(user.getId(), req.phone, user.getHousehold() != null ? user.getHousehold().getId() : null);
        Map<String, Object> resp = buildProfileResponse(user, token);
        return ResponseEntity.ok(resp);
    }

    public static class LoginRequest {
        public String phone;
        public String password;
    }

    @PostMapping("/login")
    public ResponseEntity<?> login(@RequestBody LoginRequest req) {
        if (req.phone == null || req.password == null) {
            return ResponseEntity.badRequest().body(Map.of("error", "phone and password required"));
        }
        Optional<Account> acctOpt = accountRepository.findByPhone(req.phone);
        if (acctOpt.isEmpty()) {
            return ResponseEntity.status(401).body(Map.of("error", "invalid credentials"));
        }
        Account acct = acctOpt.get();
        if (!passwordEncoder.matches(req.password, acct.getPasswordHash())) {
            return ResponseEntity.status(401).body(Map.of("error", "invalid credentials"));
        }
        User user = acct.getUser();
        String token = jwtUtil.generateToken(user.getId(), acct.getPhone(), user.getHousehold() != null ? user.getHousehold().getId() : null);
        Map<String, Object> resp = buildProfileResponse(user, token);
        return ResponseEntity.ok(resp);
    }

    @GetMapping("/me")
    public ResponseEntity<?> me(HttpServletRequest request) {
        Object claims = request.getAttribute("jwtClaims");
        if (claims == null) {
            return ResponseEntity.status(401).body(Map.of("error", "unauthorized"));
        }
        try {
            Long userId = Long.valueOf(((io.jsonwebtoken.Claims) claims).getSubject());
            return userRepository.findById(userId)
                    .map(u -> ResponseEntity.ok(buildProfileResponse(u, null)))
                    .orElse(ResponseEntity.status(401).body(Map.of("error", "user not found")));
        } catch (Exception e) {
            return ResponseEntity.status(401).body(Map.of("error", "invalid token"));
        }
    }

    private Map<String, Object> buildProfileResponse(User user, String token) {
        Map<String, Object> resp = new HashMap<>();
        if (token != null) resp.put("token", token);
        resp.put("userId", user.getId());
        resp.put("user", user);
        boolean needProfile = user.getHousehold() == null;
        resp.put("needProfile", needProfile);
        if (!needProfile) {
            Long hid = user.getHousehold().getId();
            var members = userRepository.findByHouseholdId(hid);
            var owner = members.stream().filter(u -> Boolean.TRUE.equals(u.getIsOwner())).findFirst().orElse(members.isEmpty()? null: members.get(0));
            Map<String, Object> hh = new HashMap<>();
            hh.put("id", hid);
            hh.put("name", user.getHousehold().getName());
            hh.put("ownerUserId", user.getHousehold().getOwnerUserId());
            resp.put("household", hh);
            resp.put("owner", owner);
            resp.put("members", members);
        }
        return resp;
    }
}
