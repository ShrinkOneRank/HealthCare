package com.healthcare.util;

import io.jsonwebtoken.*;
import io.jsonwebtoken.security.Keys;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import java.security.Key;
import java.util.Date;
import java.util.Map;

@Component
public class JwtUtil {
    private final Key key;
    private final long expirationMs;

    public JwtUtil(@Value("${jwt.secret:default_secret_please_change}") String secret,
                   @Value("${jwt.expirationMs:86400000}") long expirationMs) {
        byte[] raw = secret.getBytes();
        if (raw.length < 32) { // HS256 needs >=256 bits
            raw = java.util.Arrays.copyOf(raw, 32);
        }
        this.key = Keys.hmacShaKeyFor(raw);
        this.expirationMs = expirationMs;
    }

    public String generateToken(Long userId, String phone, Long householdId) {
        long now = System.currentTimeMillis();
        JwtBuilder builder = Jwts.builder()
                .setSubject(String.valueOf(userId))
                .setIssuedAt(new Date(now))
                .setExpiration(new Date(now + expirationMs))
                .claim("phone", phone);
        if (householdId != null) builder.claim("householdId", householdId);
        return builder.signWith(key).compact();
    }

    public Jws<Claims> validate(String token) {
        return Jwts.parserBuilder().setSigningKey(key).build().parseClaimsJws(token);
    }
}
